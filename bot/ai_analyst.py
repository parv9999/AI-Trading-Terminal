import logging
import requests
from langchain_ollama import ChatOllama
from langchain_core.tools import Tool

logger = logging.getLogger("ai_analyst")

def get_market_sentiment(query: str = "") -> str:
    """Fetches the latest BERT sentiment score and crypto headlines."""
    try:
        r = requests.get("http://127.0.0.1:8000/api/news", timeout=5)
        data = r.json()
        if not data.get("headlines"):
            return "No news data available at the moment."
        avg = data.get("average_score", 0)
        sentiment = "BULLISH" if avg >= 0 else "BEARISH"
        headlines = [h['text'] for h in data['headlines']]
        return f"Market Sentiment is {sentiment} (Score: {avg:.2f}). Recent headlines: " + "; ".join(headlines)
    except Exception as e:
        return f"Error fetching sentiment: {e}"

def get_ml_predictions(query: str = "") -> str:
    """Fetches the exact price predictions from XGBoost and Random Forest."""
    try:
        r = requests.get("http://127.0.0.1:8000/api/autotrader/status", timeout=5)
        data = r.json()
        pred = data.get("last_prediction")
        if not pred:
            return "ML predictions are not available yet. Please make sure the AutoTrader is running."
        
        return (f"Current Price: {pred.get('current_price')}\n"
                f"XGBoost Prediction: {pred.get('xgb_prediction')}\n"
                f"Random Forest Prediction: {pred.get('rf_prediction')}\n"
                f"Aggregated Prediction: {pred.get('predicted_price')}\n"
                f"Model Confidence: {pred.get('confidence')}%\n"
                f"Action Signal: {pred.get('signal')}")
    except Exception as e:
        return f"Error fetching ML predictions: {e}"

def get_orderbook(query: str = "") -> str:
    """Grabs the live Binance Level 2 orderbook for BTCUSDT analysis."""
    try:
        r = requests.get("http://127.0.0.1:8000/api/orderbook?symbol=BTCUSDT", timeout=5)
        data = r.json()
        if not data.get("asks") or not data.get("bids"):
            return "Orderbook empty."
        # Take top 5 asks and bids
        asks = data['asks'][:5]
        bids = data['bids'][:5]
        ask_str = ", ".join([f"{p} ({q} BTC)" for p, q in asks])
        bid_str = ", ".join([f"{p} ({q} BTC)" for p, q in bids])
        return f"Top 5 Asks (Sellers): {ask_str}\nTop 5 Bids (Buyers): {bid_str}"
    except Exception as e:
        return f"Error fetching orderbook: {e}"

class AIAnalyst:
    def __init__(self, model_name="llama3.1"):
        # We use temperature 0.2 so it remains relatively analytical
        self.llm = ChatOllama(model=model_name, temperature=0.2)
        
        self.tools = [
            Tool(
                name="GetMarketSentiment",
                func=get_market_sentiment,
                description="Use this to get the latest NLP BERT sentiment analysis of crypto news. Returns if market is BULLISH or BEARISH."
            ),
            Tool(
                name="GetMLPredictions",
                func=get_ml_predictions,
                description="Use this to get the latest XGBoost and Random Forest AI price predictions and current signals."
            ),
            Tool(
                name="GetOrderbook",
                func=get_orderbook,
                description="Use this to get the current Top 5 Bids and Asks from the live Binance orderbook."
            )
        ]
        
        # Use LangGraph's prebuilt ReAct agent instead of the deprecated initialize_agent
        from langgraph.prebuilt import create_react_agent
        self.agent = create_react_agent(self.llm, tools=self.tools)
        self.chat_history = []
        
    def ask(self, user_input: str) -> str:
        try:
            from langchain_core.messages import HumanMessage
            self.chat_history.append(HumanMessage(content=user_input))
            result = self.agent.invoke({"messages": self.chat_history})
            # result["messages"] contains the full conversation trace
            final_msg = result["messages"][-1]
            self.chat_history = result["messages"] # Update state with the agent's responses
            return final_msg.content
        except Exception as e:
            logger.error(f"Error running agent: {e}")
            return "Sorry, I ran into an internal error while processing that."
