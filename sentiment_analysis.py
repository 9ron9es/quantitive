import os
from dotenv import load_dotenv
import datetime as dt
import requests
import pandas as pd
import re
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from textblob import TextBlob
import time

load_dotenv()
news_api = os.getenv("news_api")
hf_token = os.getenv("hf_token") 

queries = ["forex", "stock market", "gold", "oil", "currency", "dow jones", "nasdaq", "s&p 500"]
assets = ["Apple", "Google", "Microsoft", "Amazon", "Tesla", "Gold", "Oil", "Dow Jones", "NASDAQ", "S&P 500"]

sentiment_running = False

def fetch_market_headlines(from_date, to_date):
    all_articles = []
    for q in queries:
        params = {
            "q": q,
            "from": from_date,
            "to": to_date,
            "language": "en",
            "sortBy": "publishedAt",
            "page": 1,
            "apiKey": news_api
        }
        try:
            r = requests.get("https://newsapi.org/v2/everything", params=params, timeout=10)
            r.raise_for_status()
            articles = r.json().get("articles", [])
            for a in articles:
                a['query'] = q
                all_articles.append(a)
            print(f"Fetched {len(articles)} articles for: {q}")
        except Exception as e:
            print(f"Error fetching {q}: {e}")
    return all_articles

def clean_text(article):
    text = " ".join(filter(None, [article.get("title", ""), article.get("description", "")]))
    text = re.sub(r"http\S+", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def vader_sentiment(texts):
    vader = SentimentIntensityAnalyzer()
    return [vader.polarity_scores(t)["compound"] for t in texts]

def textblob_sentiment(texts):
    return [TextBlob(t).sentiment.polarity for t in texts]

def finbert_api_sentiment(texts):
    scores = []
    API_URL = "https://api-inference.huggingface.co/models/ProsusAI/finbert"
    headers = {"Authorization": f"Bearer {hf_token}"}
    
    for text in texts:
        if not text.strip():
            scores.append(0.0)
            continue
            
        payload = {"inputs": text}
        try:
            response = requests.post(API_URL, headers=headers, json=payload, timeout=30)
            if response.status_code == 200:
                result = response.json()
                if isinstance(result, list) and len(result) > 0:
                    sentiment_scores = {item['label']: item['score'] for item in result[0]}
                    compound = sentiment_scores.get('positive', 0) - sentiment_scores.get('negative', 0)
                    scores.append(compound)
                else:
                    scores.append(0.0)
            else:
                print(f"FinBERT API error: {response.status_code}")
                scores.append(0.0)
        except Exception as e:
            print(f"FinBERT API exception: {e}")
            scores.append(0.0)
        time.sleep(0.5)
    
    return scores

def sentiment_label(score):
    if score < -0.1:
        return "Negative"
    elif score <= 0.1:
        return "Neutral"
    else:
        return "Positive"

def detect_asset(title):
    if not title:
        return "General"
    title_lower = title.lower()
    for asset in assets:
        if asset.lower() in title_lower:
            return asset
    return "General"

def aggregate_daily_sentiment(articles, scores):
    daily_sent = {}
    for article, score in zip(articles, scores):
        date = article["publishedAt"][:10]
        if date not in daily_sent:
            daily_sent[date] = []
        daily_sent[date].append(score)
    
    for date in daily_sent:
        daily_sent[date] = sum(daily_sent[date]) / len(daily_sent[date])
    
    return daily_sent

def run_sentiment_analysis():
    """Run sentiment analysis once - called from Flask"""
    print("Running sentiment analysis...")
    
    try:
        from_date = (dt.date.today() - dt.timedelta(days=7)).isoformat()
        to_date = dt.date.today().isoformat()
        
        articles = fetch_market_headlines(from_date, to_date)
        
        if not articles:
            print("No articles fetched!")
            return False
            
        df = pd.DataFrame(articles)
        df["source"] = df["source"].apply(lambda x: x["name"] if isinstance(x, dict) else x)

        texts = [clean_text(a) for a in articles]
        vader_scores = vader_sentiment(texts)
        tb_scores = textblob_sentiment(texts)
        finbert_scores = finbert_api_sentiment(texts)

        ensemble_scores = [(v + t + f)/3 for v, t, f in zip(vader_scores, tb_scores, finbert_scores)]
        df["sentiment_score"] = ensemble_scores
        df["sentiment_label"] = [sentiment_label(s) for s in ensemble_scores]
        df["asset"] = df["title"].apply(detect_asset)

        daily_sentiment = aggregate_daily_sentiment(articles, ensemble_scores)

        print(f"Analyzed {len(df)} articles")
        
        df.to_csv("sentiment.csv", index=False)
        print("Sentiment data saved!")
        
        avg_sentiment = df["sentiment_score"].mean()
        print(f"Average sentiment: {avg_sentiment:.3f} ({sentiment_label(avg_sentiment)})")
        
        return True
        
    except Exception as e:
        print(f"Sentiment analysis error: {e}")
        return False

def run_sentiment_stream():
    """Run this periodically from Flask"""
    global sentiment_running
    sentiment_running = True
    
    print("Starting periodic sentiment analysis...")
    
    while sentiment_running:
        try:
            print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] Running sentiment analysis...")
            success = run_sentiment_analysis()
            
            if success:
                print("Sentiment analysis completed successfully")
            else:
                print("Sentiment analysis failed")
            
            for i in range(300):
                if not sentiment_running:
                    break
                time.sleep(1)
                
        except Exception as e:
            print(f"Sentiment stream error: {e}")
            time.sleep(300)

def stop_sentiment_stream():
    global sentiment_running
    sentiment_running = False
    print("Sentiment stream stopped")

if __name__ == "__main__":
    run_sentiment_stream()