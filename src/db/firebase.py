import firebase_admin
from firebase_admin import firestore
from dotenv import load_dotenv
import json
import os
from pathlib import Path
import os

load_dotenv()

# Google Cloud Credentials path when running from different directories making it absolute path
if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
    cred_path = Path(os.getenv("GOOGLE_APPLICATION_CREDENTIALS"))
    if not cred_path.is_absolute():
        project_root = Path(__file__).resolve().parent.parent.parent
        abs_path = project_root / cred_path
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(abs_path)

print(f"DEBUG: Loaded firebase.py. Env Credentials: {os.getenv('GOOGLE_APPLICATION_CREDENTIALS')}")

# Initialize Firebase via ADC
if not firebase_admin._apps:
    firebase_admin.initialize_app()
    print("Firebase Admin SDK initialized via Application Default Credentials.")

db = firestore.client()

def log_risk(user_id: str, answers: dict, profile: str, score: int):
    """Log risk assessment to Firestore"""
    try:
        doc_ref = db.collection("risk_logs").document()
        doc_ref.set({
            "user_id": user_id,
            "timestamp": firestore.SERVER_TIMESTAMP,
            "answers": answers or {},  # native dict
            "risk_profile": profile,
            "score": score
        })
        print(f"Logged to Firestore (risk): {doc_ref.id}")
        return doc_ref.id
    except Exception as e:
        print(f"Firestore logging failed (risk): {e}")
        return None

def log_prediction(user_id: str, ticker: str, horizon: str, predicted_return: float, direction: str, estimate_pct: float, mse: float):
    """Log stock prediction to Firestore"""
    try:
        doc_ref = db.collection("prediction_logs").document()
        doc_ref.set({
            "user_id": user_id,
            "timestamp": firestore.SERVER_TIMESTAMP,
            "ticker": ticker,
            "horizon": horizon,
            "predicted_return": predicted_return,
            "direction": direction,
            "estimate_pct": estimate_pct,
            "mse": mse
        })
        print(f"Logged to Firestore (prediction): {doc_ref.id}")
        return doc_ref.id
    except Exception as e:
        print(f"Firestore logging failed (prediction): {e}")
        return None
