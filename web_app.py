"""
web_app.py - FastAPI web server for the PrimeTrade Bot UI.

Run with: python web_app.py
Then open: http://localhost:8000
"""

import os
import sys
from typing import Optional

# Force UTF-8 encoding for standard output/error on Windows to prevent UnicodeEncodeError
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from bot.client import BinanceClient, BinanceAPIError, NetworkError
from bot.orders import place_order
from bot.orders import place_market_order, place_limit_order, place_stop_order
from bot.validators import ValidationError
from bot.logging_config import setup_logger
from bot.autotrader import AutoTrader
from bot.nlp_sentiment import SentimentAnalyzer

load_dotenv()
logger = setup_logger("web_app")

_client: Optional[BinanceClient] = None

sentiment_analyzer = None

def get_client() -> BinanceClient:
    global _client
    if _client is None:
        api_key = os.getenv("BINANCE_API_KEY", "")
        api_secret = os.getenv("BINANCE_API_SECRET", "")
        if not api_key or not api_secret:
            raise HTTPException(
                status_code=503,
                detail="API credentials not set. Add BINANCE_API_KEY and BINANCE_API_SECRET to your .env file.",
            )
        _client = BinanceClient(api_key=api_key, api_secret=api_secret)
    return _client

_autotrader: Optional[AutoTrader] = None

def get_autotrader() -> AutoTrader:
    global _autotrader
    if _autotrader is None:
        client = get_client()
        _autotrader = AutoTrader(client=client, symbol="BTCUSDT", quantity=0.005, interval_seconds=60)
    return _autotrader


class OrderRequest(BaseModel):
    symbol: str = Field(..., example="BTCUSDT")
    side: str = Field(..., example="BUY")
    order_type: str = Field(..., alias="type", example="MARKET")
    quantity: float = Field(..., gt=0, example=0.01)
    price: Optional[float] = Field(None)
    stop_price: Optional[float] = Field(None)
    reduce_only: bool = Field(False)
    dry_run: bool = Field(False)

    model_config = {"populate_by_name": True}


app = FastAPI(title="PrimeTrade Bot", version="1.0.0")
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all: ensures FastAPI always returns JSON even for unexpected 500 errors."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {type(exc).__name__}: {str(exc)}"},
    )


@app.get("/", include_in_schema=False)
async def root():
    return FileResponse("static/index.html")


@app.get("/api/ping")
async def ping():
    try:
        client = get_client()
        server_time = client.get_server_time()
        from datetime import datetime
        ts = datetime.fromtimestamp(server_time / 1000).strftime("%Y-%m-%d %H:%M:%S UTC")
        return {"status": "ok", "server_time": ts}
    except (BinanceAPIError, NetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/account")
async def get_account():
    try:
        client = get_client()
        info = client.get_account_info()
        assets = [a for a in info.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        return {
            "totalWalletBalance": info.get("totalWalletBalance", "0"),
            "totalUnrealizedProfit": info.get("totalUnrealizedProfit", "0"),
            "availableBalance": info.get("availableBalance", "0"),
            "assets": assets,
        }
    except HTTPException:
        raise
    except (BinanceAPIError, NetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/orders")
async def get_open_orders(symbol: Optional[str] = Query(None)):
    try:
        client = get_client()
        orders = client.get_open_orders(symbol=symbol)
        return {"orders": orders, "count": len(orders)}
    except HTTPException:
        raise
    except (BinanceAPIError, NetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/positions")
async def get_positions():
    """
    Retrieve all active open positions with live P&L data.

    Returns entry price, mark price, unrealized PnL, PnL%, leverage,
    and liquidation price for every non-zero position.
    """
    try:
        client = get_client()
        raw = client.get_positions()
        positions = []
        for p in raw:
            entry  = float(p.get("entryPrice", 0))
            mark   = float(p.get("markPrice",  0))
            amt    = float(p.get("positionAmt", 0))
            pnl    = float(p.get("unRealizedProfit", 0))
            liq    = float(p.get("liquidationPrice", 0))
            lev    = p.get("leverage", "1")
            side   = "LONG" if amt > 0 else "SHORT"
            pnl_pct = ((mark - entry) / entry * 100) if entry > 0 else 0
            if side == "SHORT":
                pnl_pct = -pnl_pct
            positions.append({
                "symbol":            p.get("symbol"),
                "side":              side,
                "size":              abs(amt),
                "entryPrice":        entry,
                "markPrice":         mark,
                "unrealizedPnl":     pnl,
                "pnlPct":            round(pnl_pct, 3),
                "liquidationPrice":  liq,
                "leverage":          lev,
            })
        return {"positions": positions, "count": len(positions)}
    except HTTPException:
        raise
    except (BinanceAPIError, NetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception as exc:
        logger.exception("Unexpected error in get_positions")
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {str(exc)}")



@app.post("/api/order")
async def create_order(req: OrderRequest):
    try:
        client = get_client()
        result = place_order(
            client=client,
            symbol=req.symbol,
            side=req.side,
            order_type=req.order_type,
            quantity=req.quantity,
            price=req.price,
            stop_price=req.stop_price,
            reduce_only=req.reduce_only,
            dry_run=req.dry_run,
        )
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["error"] or "Order failed")
        return {"success": True, "params": result["params"], "response": result["response"]}
    except HTTPException:
        raise
    except (BinanceAPIError, NetworkError, ValidationError) as exc:
        logger.error("Order API error: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception as exc:
        # Catch unexpected errors and return JSON (not plain text 500)
        logger.exception("Unexpected error in create_order")
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {str(exc)}")


@app.post("/api/autotrader/start")
async def start_autotrader():
    try:
        trader = get_autotrader()
        trader.start()
        return {"success": True, "message": "AutoTrader started."}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/api/ai/stop")
def stop_ai():
    global _autotrader
    if _autotrader:
        _autotrader.stop()
    return {"status": "stopped"}

@app.get("/api/news")
def api_news():
    global sentiment_analyzer
    if sentiment_analyzer is None:
        try:
            from bot.nlp_sentiment import SentimentAnalyzer
            sentiment_analyzer = SentimentAnalyzer()
        except Exception as e:
            return {"headlines": [], "average_score": 0.0, "error": str(e)}
    return sentiment_analyzer.get_market_sentiment()

@app.get("/api/orderbook")
def api_orderbook(symbol: str = "BTCUSDT", limit: int = 20):
    try:
        client = get_client()
        data = client._get("/depth", params={"symbol": symbol, "limit": limit}, signed=False)
        return {"bids": data.get("bids", []), "asks": data.get("asks", [])}
    except Exception as e:
        logger.error(f"Error fetching orderbook: {e}")
        return {"bids": [], "asks": []}

@app.get("/api/autotrader/status")
async def autotrader_status():
    try:
        if _autotrader is None:
            return {"running": False, "last_prediction": None, "signal_history": [], "pnl_history": []}
        return _autotrader.get_status()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

class ChatRequest(BaseModel):
    message: str

_analyst = None

@app.post("/api/chat")
async def chat_with_analyst(req: ChatRequest):
    global _analyst
    if _analyst is None:
        try:
            from bot.ai_analyst import AIAnalyst
            _analyst = AIAnalyst(model_name="llama3.1")
        except Exception as e:
            return {"response": f"Error starting AI Analyst (is Ollama running?): {e}"}
    
    response = _analyst.ask(req.message)
    return {"response": response}



if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    host = "0.0.0.0"
    print(f"\n  PrimeTrade Bot — Web Dashboard")
    print(f"  Dashboard : http://localhost:{port}")
    print(f"  API Docs  : http://localhost:{port}/docs\n")
    uvicorn.run("web_app:app", host=host, port=port, reload=False)

