import requests
import logging
import os
from transformers import pipeline
import warnings

# Suppress verbose huggingface warnings for a cleaner terminal
warnings.filterwarnings('ignore')
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3' 

logger = logging.getLogger("sentiment")

class SentimentAnalyzer:
    def __init__(self):
        logger.info("Initializing BERT NLP Sentiment Pipeline (downloading model if first run)...")
        try:
            self.nlp = pipeline("sentiment-analysis", model="distilbert-base-uncased-finetuned-sst-2-english", revision="main")
            logger.info("BERT NLP Pipeline ready.")
        except Exception as e:
            logger.error(f"Failed to load NLP model: {e}")
            self.nlp = None

    def fetch_crypto_news(self, limit=5):
        try:
            import xml.etree.ElementTree as ET
            url = "https://cointelegraph.com/rss"
            headers = {"User-Agent": "Mozilla/5.0"}
            response = requests.get(url, headers=headers, timeout=5)
            response.raise_for_status()
            root = ET.fromstring(response.content)
            
            # The titles often have html entities, so we clean them up if needed
            titles = []
            for item in root.findall('.//item'):
                title_elem = item.find('title')
                if title_elem is not None and title_elem.text:
                    # Clean up encoding artifacts
                    clean_title = title_elem.text.replace('&#8217;', "'").replace('&apos;', "'").replace('&#39;', "'")
                    titles.append(clean_title)
                if len(titles) >= limit:
                    break
                    
            if titles:
                return titles
            return []
        except Exception as e:
            logger.error(f"Failed to fetch news from RSS: {e}")
            return []

    def get_market_sentiment(self):
        headlines = self.fetch_crypto_news(limit=5)
        if not headlines or not self.nlp:
            return {"headlines": [], "average_score": 0.0}

        results = []
        total_score = 0
        for text in headlines:
            try:
                # The model returns [{'label': 'POSITIVE'/'NEGATIVE', 'score': 0.99}]
                out = self.nlp(text)[0]
                label = out['label']
                # Map score to -1 (bearish) to 1 (bullish)
                val = out['score'] if label == 'POSITIVE' else -out['score']
                total_score += val
                results.append({"text": text, "score": val, "label": label})
            except Exception as e:
                logger.error(f"Error analyzing text: {text} | {e}")
        
        avg = total_score / len(results) if results else 0.0
        return {"headlines": results, "average_score": avg}
