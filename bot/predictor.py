import logging
import requests
import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.ensemble import RandomForestRegressor
from bot.logging_config import setup_logger

logger = setup_logger("predictor")

class MarketPredictor:
    def __init__(self, symbol: str = "BTCUSDT", interval: str = "1m"):
        self.symbol = symbol
        self.interval = interval
        self.model = xgb.XGBRegressor(n_estimators=100, learning_rate=0.1)
        self.rf_model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.base_url = "https://testnet.binancefuture.com/fapi/v1"

    def fetch_data(self) -> pd.DataFrame:
        """Fetch historical k-line data from Binance Futures Testnet."""
        url = f"{self.base_url}/klines"
        params = {
            "symbol": self.symbol,
            "interval": self.interval,
            "limit": 1000
        }
        logger.info(f"Fetching {self.interval} historical data for {self.symbol}...")
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        # Binance kline format:
        # [0: open_time, 1: open, 2: high, 3: low, 4: close, 5: volume, ...]
        df = pd.DataFrame(data, columns=[
            "open_time", "Open", "High", "Low", "Close", "Volume", 
            "close_time", "quote_asset_volume", "number_of_trades", 
            "taker_buy_base_asset_volume", "taker_buy_quote_asset_volume", "ignore"
        ])
        
        # Convert to floats
        for col in ["Open", "High", "Low", "Close", "Volume"]:
            df[col] = df[col].astype(float)
            
        return df

    def _compute_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add rolling statistics and momentum indicators."""
        # Simple Moving Average (14 period)
        df['SMA_14'] = df['Close'].rolling(window=14).mean()
        
        # Volatility (14 period std dev)
        df['Volatility_14'] = df['Close'].rolling(window=14).std()
        
        # RSI (14 period)
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        
        # Avoid division by zero
        loss = loss.replace(0, np.nan)
        rs = gain / loss
        df['RSI_14'] = 100 - (100 / (1 + rs))
        df['RSI_14'] = df['RSI_14'].fillna(100) # If loss is 0, RSI is 100
        
        # Fill NaN values for initial rolling windows
        df.bfill(inplace=True)
        return df

    def predict_next_candle(self) -> dict:
        """Trains an Ensemble model (XGBoost + RF) on recent data with features."""
        try:
            df = self.fetch_data()
            if df.empty:
                return {"signal": "HOLD", "current_price": 0, "predicted_price": 0}
            
            df = self._compute_features(df)
            
            # Feature engineering (predict next close)
            df['Future_Close'] = df['Close'].shift(-1)
            
            feature_cols = ['Open', 'High', 'Low', 'Close', 'Volume', 'SMA_14', 'Volatility_14', 'RSI_14']
            
            # The last row has no future close, so we use it for our actual prediction
            predict_row = df.iloc[[-1]][feature_cols].copy()
            
            # Drop the last row because it doesn't have a future close to train on
            df.dropna(subset=['Future_Close'], inplace=True)
            
            X = df[feature_cols]
            y = df['Future_Close']
            
            # Train the models
            logger.info("Training XGBoost and Random Forest ensemble models...")
            self.model.fit(X, y)
            self.rf_model.fit(X, y)
            
            # Predict the next close price
            xgb_pred = self.model.predict(predict_row)[0]
            rf_pred = self.rf_model.predict(predict_row)[0]
            pred = (xgb_pred + rf_pred) / 2
            
            current_price = predict_row['Close'].values[0]
            
            # Calculate Confidence based on model agreement
            spread = abs(xgb_pred - rf_pred)
            spread_pct = spread / current_price
            confidence = max(40.0, 99.9 - (spread_pct * 100000))
            
            logger.info(f"Prediction complete. Current: {current_price}, Predicted: {pred}, Confidence: {confidence:.2f}%")
            
            # Generate Signal
            # Threshold to avoid acting on noise
            diff = pred - current_price
            percent_change = diff / current_price
            
            signal = "HOLD"
            if percent_change > 0.0005:  # 0.05% expected up
                signal = "BUY"
            elif percent_change < -0.0005: # 0.05% expected down
                signal = "SELL"
                
            return {
                "signal": signal,
                "current_price": float(current_price),
                "predicted_price": float(pred),
                "xgb_prediction": float(xgb_pred),
                "rf_prediction": float(rf_pred),
                "percent_change": float(percent_change),
                "confidence": float(confidence)
            }
            
        except Exception as e:
            logger.error(f"Error in prediction: {e}")
            return {"signal": "HOLD", "current_price": 0, "predicted_price": 0, "confidence": 0}
