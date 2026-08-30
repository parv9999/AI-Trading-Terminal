# AI Quantitative Trading Terminal 🧠📈

A state-of-the-art, autonomous algorithmic trading dashboard powered by ensemble Machine Learning (XGBoost & Random Forest), Natural Language Processing (DistilBERT), and a local Conversational AI Analyst (LangGraph + Ollama). 

This terminal is designed to ingest live market data, analyze crypto news sentiment, predict price movements, and autonomously execute trades on Binance—all visualized through a beautiful, dynamic glassmorphism UI.

## 🔥 Key Features

### 1. 🤖 Ensemble Machine Learning (Price Prediction)
- Uses both **XGBoost** and **Random Forest** regressors to predict the next closing price.
- Calculates an aggregated price prediction and a **Model Confidence Score** based on the variance between the two algorithms.
- Autonomously determines **BUY**, **SELL**, or **HOLD** signals.

### 2. 📰 Live NLP Sentiment Analysis (BERT)
- Pulls live crypto news headlines seamlessly via RSS.
- Uses HuggingFace's `distilbert-base-uncased-finetuned-sst-2-english` to score market sentiment from -1.0 (Bearish) to +1.0 (Bullish).
- Streams sentiment scoring live to the frontend dashboard.

### 3. 🧠 AI Analyst (LangGraph + Llama 3.1)
- Features a dedicated chat interface powered by a local Large Language Model (`llama3.1` running via Ollama).
- Built on modern **LangGraph** architecture with a conversational memory buffer.
- Equipped with custom tools allowing the AI to read the live Binance Orderbook, check XGBoost predictions, and analyze current news sentiment upon request.

### 4. ⚡ Live Binance Integration
- Connects directly to the Binance API to fetch live candlestick data (K-lines) and Orderbook depth.
- Executes real Market/Limit/Stop orders autonomously based on ML signals.

### 5. 🎨 Premium Glassmorphism UI
- A gorgeous, dark-mode web interface built with vanilla HTML/CSS/JS.
- Dynamic candlestick charting using Lightweight Charts.
- Live Model Diagnostics panel revealing the inner workings of the ML pipeline.

---

## ⚙️ Installation & Setup

### Prerequisites
1. **Python 3.12+**
2. **Ollama** installed on your system (for the local AI Analyst).

### Step 1: Clone & Install Dependencies
```bash
git clone https://github.com/YOUR_USERNAME/AI-Trading-Terminal.git
cd AI-Trading-Terminal
pip install -r requirements.txt
```

### Step 2: Setup Local AI (Ollama)
Open a separate terminal and download/run the Llama 3.1 model:
```bash
ollama run llama3.1
```
*(Leave this running in the background).*

### Step 3: Configure API Keys
Create a `.env` file in the root directory and add your Binance API credentials:
```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

### Step 4: Run the Terminal
Start the FastAPI backend server:
```bash
python web_app.py
```
Open your browser and navigate to `http://localhost:8000`.

---

## 🚀 Usage

1. **Dashboard Overview:** View live price charts, the active Binance orderbook, and your current P&L.
2. **Start Autotrading:** Click the **START** button in the AI Autotrading panel. The bot will begin aggregating data and dropping Buy/Sell markers on the chart.
3. **Talk to the AI Analyst:** In the chat panel on the right, ask questions like *"What is the current market sentiment and what does XGBoost think I should do?"*

---

## 🛡️ Disclaimer
This software is for educational and research purposes only. Do not risk real money using this bot without extensive backtesting and risk management. Cryptocurrencies are highly volatile. Use at your own risk.
