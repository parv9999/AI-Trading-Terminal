import threading
import time
from bot.predictor import MarketPredictor
from bot.orders import place_market_order
from bot.logging_config import setup_logger

logger = setup_logger("autotrader")

class AutoTrader:
    def __init__(self, client, symbol="BTCUSDT", quantity=0.005, interval_seconds=60):
        self.client = client
        self.symbol = symbol
        self.quantity = quantity
        self.interval_seconds = interval_seconds
        
        self.predictor = MarketPredictor(symbol=symbol, interval="1m")
        self.running = False
        self.thread = None
        
        self.last_prediction = None
        self.signal_history = []
        self.pnl_history = []

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._trade_loop, daemon=True)
        self.thread.start()
        logger.info("AutoTrader started.")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        logger.info("AutoTrader stopped.")

    def get_status(self):
        return {
            "running": self.running,
            "last_prediction": self.last_prediction,
            "signal_history": self.signal_history,
            "pnl_history": self.pnl_history
        }

    def _trade_loop(self):
        while self.running:
            try:
                # 0. Fetch Wallet Balance for P&L chart
                try:
                    acc = self.client.get_account_info()
                    bal = float(acc.get('totalWalletBalance', 0))
                    self.pnl_history.append({"time": int(time.time()), "value": bal})
                    if len(self.pnl_history) > 100:
                        self.pnl_history.pop(0)
                except Exception as e:
                    logger.error(f"Failed to fetch PnL: {e}")

                # 1. Run prediction
                prediction = self.predictor.predict_next_candle()
                self.last_prediction = prediction
                signal = prediction["signal"]
                
                # 1.5 Record Signal
                if signal in ["BUY", "SELL"]:
                    self.signal_history.append({
                        "time": int(time.time()),
                        "position": "belowBar" if signal == "BUY" else "aboveBar",
                        "color": "#3fb950" if signal == "BUY" else "#f85149",
                        "shape": "arrowUp" if signal == "BUY" else "arrowDown",
                        "text": signal
                    })
                    if len(self.signal_history) > 100:
                        self.signal_history.pop(0)
                
                # 2. Check current positions
                positions = self.client.get_positions(symbol=self.symbol)
                # Ensure we have active positions matching the symbol
                position_amt = 0.0
                for p in positions:
                    if p["symbol"] == self.symbol:
                        position_amt = float(p.get("positionAmt", 0))
                
                logger.info(f"Signal: {signal} | Current Position: {position_amt}")
                
                # 3. Execute Trade
                if signal == "BUY":
                    if position_amt <= 0:
                        # Close short and open long
                        qty_to_buy = self.quantity + abs(position_amt) if position_amt < 0 else self.quantity
                        logger.info(f"Executing BUY for {qty_to_buy} {self.symbol}")
                        place_market_order(self.client, self.symbol, "BUY", qty_to_buy)
                    else:
                        logger.info("Already LONG. Ignoring BUY signal.")
                        
                elif signal == "SELL":
                    if position_amt >= 0:
                        qty_to_sell = self.quantity + abs(position_amt) if position_amt > 0 else self.quantity
                        logger.info(f"Executing SELL for {qty_to_sell} {self.symbol}")
                        place_market_order(self.client, self.symbol, "SELL", qty_to_sell)
                    else:
                        logger.info("Already SHORT. Ignoring SELL signal.")
                
            except Exception as e:
                logger.error(f"Error in trading loop: {e}")
                
            # Sleep until next check
            for _ in range(self.interval_seconds):
                if not self.running:
                    break
                time.sleep(1)
