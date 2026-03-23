# src/api/main.py

import sys
from pathlib import Path

# Allow importing from 'src' even when running from 'src/api'
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.append(str(BASE_DIR))

from fastapi import FastAPI, Request, status, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from google import genai
from dotenv import load_dotenv
import os

# Load environment variables FIRST before configuring third-party services
load_dotenv()

import platform
from datetime import datetime, timedelta
from pydantic import BaseModel
from uuid import uuid4

from typing import Optional

# Your modules
from src.db.firebase import log_risk, log_prediction, db
from firebase_admin import auth, firestore
import yfinance as yf
import xgboost as xgb
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error

# In-memory session store (for dev; replace with Firestore in production)
sessions = {}  # {session_id: {"uid": str, "email": str, "exp": datetime}}

app = FastAPI(
    title="FinBot API",
    description="Backend API for the Financial Advisor Bot final year project.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS for Streamlit
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": f"Unexpected error: {str(exc)}"},
    )

# ──────────────────────────────────────────────────────────────
# Authentication & Session Management
# ──────────────────────────────────────────────────────────────

security = HTTPBearer(auto_error=False)

async def get_current_user(
    authorization: str = Header(None, alias="Authorization")
):
    """
    Validate opaque session ID from Authorization: Bearer <session_id>
    Returns user info if valid.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")

    session_id = authorization.split(" ")[1].strip()

    if session_id not in sessions:
        raise HTTPException(status_code=401, detail="Invalid session")

    sess = sessions[session_id]
    if datetime.utcnow() > sess["exp"]:
        del sessions[session_id]
        raise HTTPException(status_code=401, detail="Session expired")

    return {"uid": sess["uid"], "email": sess.get("email")}

@app.post("/auth/session")
async def create_session(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    Create backend session after successful Firebase login.
    Client receives opaque session_id to use in Authorization header.
    """
    try:
        decoded = auth.verify_id_token(credentials.credentials)
        session_id = str(uuid4())
        expires = datetime.utcnow() + timedelta(hours=24)  # Adjust expiry as needed

        sessions[session_id] = {
            "uid": decoded["uid"],
            "email": decoded.get("email"),
            "exp": expires
        }

        return {
            "session_id": session_id,
            "expires_at": expires.isoformat(),
            "message": "Session created - use in Authorization: Bearer <session_id>"
        }
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Firebase token invalid: {str(e)}")

@app.get("/auth/validate")
async def validate_session(user: dict = Depends(get_current_user)):
    """Check if current session is still valid"""
    return {"valid": True, "uid": user["uid"], "email": user["email"]}

@app.delete("/auth/session")
async def delete_session(user: dict = Depends(get_current_user)):
    """Logout - remove session"""
    return {"message": "Session ended"}

# ──────────────────────────────────────────────────────────────
# Health & Root Endpoints
# ──────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def read_root():
    gemini_status = "Yes" if os.getenv("GEMINI_API_KEY") else "No"
    return {
        "message": "Welcome to FinBot API",
        "gemini_key_loaded": gemini_status,
        "environment": os.getenv("ENVIRONMENT", "development")
    }

@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "api_version": "0.1.0",
        "python_version": platform.python_version(),
        "timestamp": datetime.utcnow().isoformat()
    }

# ──────────────────────────────────────────────────────────────
# Risk Assessment Endpoint (protected)
# ──────────────────────────────────────────────────────────────

class RiskRequest(BaseModel):
    goal: str
    horizon: str
    reaction: str
    fluctuation: int
    experience: str
    more_risk: int

class RiskResponse(BaseModel):
    risk_profile: str
    score: int
    description: str

def calculate_risk_score(data: RiskRequest) -> int:
    score = 0
    goal_map = {
        "Preserve capital (very low risk)": 0,
        "Generate steady income with some growth": 1,
        "Achieve long-term capital growth (moderate risk)": 2,
        "Maximize growth even with high volatility": 3
    }
    score += goal_map.get(data.goal, 1)

    horizon_map = {
        "Less than 3 years": 0,
        "3–5 years": 1,
        "6–10 years": 2,
        "More than 10 years": 3
    }
    score += horizon_map.get(data.horizon, 2)

    reaction_map = {
        "I would sell everything to avoid further losses": 0,
        "I would be concerned and consider reducing risk": 1,
        "I would stay invested — markets recover": 2,
        "I would see it as a buying opportunity": 3
    }
    score += reaction_map.get(data.reaction, 2)

    score += (data.fluctuation - 1)
    score += (data.more_risk - 1)

    exp_map = {
        "Beginner (little/no experience)": 0,
        "Intermediate (some stocks/funds)": 1,
        "Advanced (understand volatility, diversification)": 2
    }
    score += exp_map.get(data.experience, 1)

    return score

@app.post("/risk", response_model=RiskResponse)
async def compute_risk(data: RiskRequest, user: dict = Depends(get_current_user)):
    print(f"DEBUG: Risk request from UID: {user['uid']}")

    try:
        score = calculate_risk_score(data)

        if score <= 8:
            profile = "Conservative"
            desc = "You prioritize capital preservation. Low volatility preferred."
        elif score <= 16:
            profile = "Balanced"
            desc = "You seek moderate growth with acceptable short-term fluctuations."
        else:
            profile = "Aggressive"
            desc = "You are comfortable with higher risk for potentially higher returns."

        log_id = log_risk(
            user_id=user["uid"],
            answers=data.dict(),
            profile=profile,
            score=score
        )

        return RiskResponse(
            risk_profile=profile,
            score=score,
            description=desc + (f" (Logged ID: {log_id})" if log_id else "")
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ──────────────────────────────────────────────────────────────
# Ticker Data Endpoint (protected)
# ──────────────────────────────────────────────────────────────

class TickerRequest(BaseModel):
    ticker: str
    period: str

@app.post("/data/ticker")
async def fetch_ticker_data(request: TickerRequest, user: dict = Depends(get_current_user)):
    print(f"DEBUG: Fetching {request.ticker} ({request.period}) for UID {user['uid']}")
    try:
        stock = yf.Ticker(request.ticker)
        data = stock.history(period=request.period)

        if data.empty:
            raise ValueError(f"No data found for {request.ticker} in period {request.period}")

        data_dict = data.reset_index().to_dict(orient="records")
        return {"data": data_dict, "ticker": request.ticker, "period": request.period}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ──────────────────────────────────────────────────────────────
# Prediction Endpoint (Protected)
# ──────────────────────────────────────────────────────────────

class PredictRequest(BaseModel):
    ticker: str  # example: "TSLA"
    horizon: str  # example: "5d", "1mo", "6mo"


# ── Horizon → forward-return window mapping ─────────────────
_HORIZON_DAYS = {"5d": 5, "1mo": 20, "6mo": 120}
# Anomaly thresholds: estimate_pct above these values is flagged
_ANOMALY_THRESHOLDS = {"5d": 8.0, "1mo": 20.0, "6mo": 45.0}


def _compute_rsi(series: pd.Series, window: int = 14) -> pd.Series:
    """Classic Wilder RSI."""
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window).mean()
    loss = (-delta.clip(upper=0)).rolling(window).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _run_prediction(ticker: str, horizon: str) -> dict:
    """
    Improved prediction helper:
    - Direct N-day forward return as target (no linear scaling)
    - 10 engineered features: EMA, MACD, RSI, Volatility, Volume, BB, spread
    - Tuned XGBoost hyperparameters
    Returns: direction, estimate_pct, mse_test, predicted_return, feature_names, is_anomaly
    """
    n_days = _HORIZON_DAYS.get(horizon, 5)

    stock = yf.Ticker(ticker)
    df = stock.history(period="3y")   # 3y gives enough data for 120-day targets
    if df.empty or len(df) < 150:
        raise ValueError(f"Insufficient historical data for '{ticker}'")

    close  = df["Close"]
    volume = df["Volume"]
    high   = df["High"]
    low    = df["Low"]
    returns = close.pct_change()

    # ── Feature engineering ──────────────────────────────────
    ema12  = close.ewm(span=12, adjust=False).mean()
    ema26  = close.ewm(span=26, adjust=False).mean()
    macd   = (ema12 - ema26) / close  # normalised MACD

    bb_mid   = close.rolling(20).mean()
    bb_std   = close.rolling(20).std()
    bb_upper = bb_mid + 2 * bb_std
    bb_lower = bb_mid - 2 * bb_std
    bb_pos   = (close - bb_lower) / (bb_upper - bb_lower).replace(0, np.nan)  # 0..1

    vol_ma5      = volume.rolling(5).mean()
    volume_ratio = (volume / vol_ma5.replace(0, np.nan)).fillna(1.0)

    features = pd.DataFrame({
        # Momentum / trend
        "lag1":          returns.shift(1),
        "ma5":           returns.rolling(5).mean(),
        "ma20":          returns.rolling(20).mean(),
        "ema12_ret":     ema12.pct_change(),
        "ema26_ret":     ema26.pct_change(),
        "macd":          macd,
        # Oscillator
        "rsi14":         _compute_rsi(close, 14) / 100, 
        # Volatility
        "volatility10":  returns.rolling(10).std(),
        # Volume
        "volume_ratio":  volume_ratio,
        # Price structure
        "hl_spread":     (high - low) / close,
        "bb_position":   bb_pos,
    }).dropna()

    # ── Direct N-day forward-return target ───────────────────
    # Target = actual percentage change over the next n_days trading days
    y = close.pct_change(n_days).shift(-n_days)

    common_idx   = features.index.intersection(y.dropna().index)
    data_df      = pd.concat(
        [features.loc[common_idx], y.loc[common_idx].rename("target")], axis=1
    ).dropna()

    if len(data_df) < 60:
        raise ValueError("Not enough aligned data after feature engineering")

    X_final = data_df.drop(columns=["target"])
    y_final = data_df["target"]

    # ── Tuned XGBoost ───────
    X_train, X_test, y_train, y_test = train_test_split(
        X_final, y_final, test_size=0.2, shuffle=False  # time-ordered split
    )
    model = xgb.XGBRegressor(
        objective="reg:squarederror",
        n_estimators=300,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=5,
        random_state=42,
        verbosity=0,
    )
    model.fit(X_train, y_train)

    # ── Predict with latest data row ─────────────────────────
    last_row             = X_final.iloc[[-1]]
    predicted_return     = float(model.predict(last_row)[0])
    direction            = "up" if predicted_return > 0 else "down"
    estimate             = round(abs(predicted_return) * 100, 2)

    try:
        mse = float(mean_squared_error(y_test, model.predict(X_test)))
    except Exception:
        mse = 0.0

    # ── Anomaly flag ─────────────────────────────────────────
    threshold  = _ANOMALY_THRESHOLDS.get(horizon, 30.0)
    is_anomaly = estimate > threshold

    return {
        "direction":       direction,
        "estimate_pct":    estimate,
        "mse_test":        mse,
        "predicted_return": predicted_return,
        "feature_names":   list(X_final.columns),
        "is_anomaly":      is_anomaly,
        "anomaly_threshold": threshold,
    }


@app.post("/advice/predict")
async def predict_stock(request: PredictRequest, user: dict = Depends(get_current_user)):
    """
    Predict forward price change for selected stock (up/down and % estimate).
    Based on XGBoost regression trained on 2 years of daily returns.
    """
    print(f"DEBUG: Predicting {request.ticker} horizon={request.horizon} uid={user['uid']}")
    try:
        result = _run_prediction(request.ticker, request.horizon)
        log_prediction(
            user_id=user["uid"],
            ticker=request.ticker,
            horizon=request.horizon,
            predicted_return=result["predicted_return"],
            direction=result["direction"],
            estimate_pct=result["estimate_pct"],
            mse=result["mse_test"],
        )
        return {
            "direction":    result["direction"],
            "estimate_pct": result["estimate_pct"],
            "mse_test":     result["mse_test"],
            "note":         "Based on historical patterns. For educational purposes only.",
        }
    except Exception as e:
        print(f"Prediction Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

# ──────────────────────────────────────────────────────────────
# Full Advice Endpoint: Predict → LLM Advice (Protected)
# ──────────────────────────────────────────────────────────────

class FullAdviceRequest(BaseModel):
    ticker: str                              # e.g. "TSLA"
    horizon: str                             # "5d", "1mo", or "6mo"
    risk_profile: str                        # "Conservative", "Balanced", "Aggressive"
    historical_trend: Optional[str] = None   # chart trend summary

HORIZON_LABELS = {"5d": "5 days", "1mo": "1 month", "6mo": "6 months"}

@app.post("/advice/full")
async def full_advice(request: FullAdviceRequest, user: dict = Depends(get_current_user)):
    """
    Unified endpoint: runs XGBoost prediction then asks Gemini to produce
    a plain-English educational summary. Returns prediction metrics + advice text.
    Frontend sends only structured data.
    """
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    if not GEMINI_API_KEY:
        raise HTTPException(status_code=500, detail="Server config error: GEMINI_API_KEY not set.")

    # ── Step 1: Run ML prediction ──────────────────────────────
    try:
        pred = _run_prediction(request.ticker, request.horizon)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction engine error: {str(e)}")

    # Log the prediction
    try:
        log_prediction(
            user_id=user["uid"],
            ticker=request.ticker,
            horizon=request.horizon,
            predicted_return=pred["predicted_return"],
            direction=pred["direction"],
            estimate_pct=pred["estimate_pct"],
            mse=pred["mse_test"],
        )
    except Exception:
        pass  # Don't fail the request if logging fails

    # ── Step 2: Build smarter prompt ──────────────────────────
    horizon_label   = HORIZON_LABELS.get(request.horizon, request.horizon)
    direction_label = "rise" if pred["direction"] == "up" else "fall"
    trend_note      = request.historical_trend or "No recent trend summary available."
    is_anomaly      = pred.get("is_anomaly", False)
    threshold       = pred.get("anomaly_threshold", 30.0)
    feature_count   = len(pred.get("feature_names", []))

    anomaly_instruction = ""
    if is_anomaly:
        anomaly_instruction = f"""
⚠️ ANOMALY DETECTED: The predicted change of {pred['estimate_pct']}% over {horizon_label} \
exceeds the expected threshold of {threshold}% for this horizon.
You MUST explicitly flag this as an unusually large prediction, explain that it likely \
reflects overfitting or an unusual market pattern in the training data, and urge strong caution."""

    context_block = f"""User risk profile: {request.risk_profile}
Stock ticker: {request.ticker}
Analysis horizon: {horizon_label}
Historical trend note: {trend_note}
Features used by model: {feature_count} (EMA, MACD, RSI, Volatility, Volume, Bollinger Bands, MA)

XGBoost Model Prediction:
  - Predicted direction over {horizon_label}: {direction_label} ({pred['direction']})
  - Estimated price change: {pred['estimate_pct']}%
  - Model out-of-sample MSE: {pred['mse_test']:.6f}
  - Prediction is anomalous: {is_anomaly}"""

    DISCLAIMER = (
        "This is for educational purposes only. It is not financial advice. "
        "Investing involves risk. Consult a licensed financial advisor before "
        "making any investment decisions."
    )

    prompt = f"""You are an educational financial assistant helping everyday users understand stock data.
{anomaly_instruction}

A machine learning model (XGBoost, trained on {feature_count} technical indicators) analysed \
{request.ticker} and made a prediction for the next {horizon_label}.

Using ONLY the structured data below, write a clear, jargon-free educational summary (5–7 sentences) that:
1. States what the model predicts and translates it into plain English
2. {'⚠️ EXPLICITLY warns that this prediction is unusually large and may not be reliable' if is_anomaly else 'Notes the model confidence based on the MSE value'}
3. Briefly frames a BULL CASE and BEAR CASE in one sentence each (what could make it go higher vs lower)
4. Relates the prediction to the user's {request.risk_profile} risk profile specifically \
(e.g., what this means for a {request.risk_profile} investor)
5. Reminds the user that markets are driven by events the model cannot predict

Structured Data:
{context_block}

After your summary you MUST include EXACTLY this disclaimer on its own line, word-for-word:
"{DISCLAIMER}"

Do not write anything after the disclaimer."""

    # ── Step 3: Call Gemini ────────────────────────────────────
    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        advice_text = response.text.strip()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM generation failed: {str(e)}")

    return {
        # Prediction metrics
        "direction":     pred["direction"],
        "estimate_pct":  pred["estimate_pct"],
        "mse_test":      pred["mse_test"],
        "is_anomaly":    pred.get("is_anomaly", False),
        "features_used": pred.get("feature_names", []),
        # LLM output
        "advice":        advice_text,
        "horizon_label": horizon_label,
    }

# ──────────────────────────────────────────────────────────────
# User Profile Endpoints (protected)
# ──────────────────────────────────────────────────────────────

@app.get("/user/profile")
async def get_user_profile(user: dict = Depends(get_current_user)):
    try:
        user_id = user["uid"]
        doc_ref = db.collection("user_profiles").document(user_id)
        doc = doc_ref.get()
        if doc.exists:
            return doc.to_dict()
        else:
            default_profile = {
                "email": user.get("email", ""),
                "risk_completed": False,
                "created_at": firestore.SERVER_TIMESTAMP
            }
            doc_ref.set(default_profile)
            return default_profile
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/user/profile/risk-completed")
async def mark_risk_completed(user: dict = Depends(get_current_user)):
    try:
        user_id = user["uid"]
        doc_ref = db.collection("user_profiles").document(user_id)
        doc_ref.set({
            "risk_completed": True,
            "last_assessment_date": firestore.SERVER_TIMESTAMP
        }, merge=True)
        return {"success": True, "risk_completed": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ──────────────────────────────────────────────────────────────
# LLM Advice Generation (Protected)
# ──────────────────────────────────────────────────────────────

class AdviceRequest(BaseModel):
    ticker: str                             # e.g. "TSLA"
    period: str                             # e.g. "1mo", "3mo"
    risk_profile: str                       # e.g. "Conservative", "Balanced", "Aggressive"
    prediction: Optional[dict] = None       # optional dict: {direction, estimate_pct, horizon}
    historical_trend: Optional[str] = None  # optional short summary of chart trend

@app.post("/advice/generate")
async def generate_advice(request: AdviceRequest, user: dict = Depends(get_current_user)):
    """
    Generate natural-language educational advice using Gemini 3.0 Flash.
    The frontend sends only structured data — all prompt engineering is done here.
    """
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Server configuration error: GEMINI_API_KEY is not set."
        )

    # ── Build prompt internally — no prompt logic in frontend ──
    context_lines = [
        f"User risk profile: {request.risk_profile}",
        f"Stock ticker analysed: {request.ticker}",
        f"Time period: {request.period}",
        f"Historical trend: {request.historical_trend or 'No trend data provided'}",
    ]

    if request.prediction:
        pred = request.prediction
        direction = pred.get("direction", "unknown")
        estimate = pred.get("estimate_pct", "unknown")
        horizon = pred.get("horizon", request.period)
        context_lines += [
            "",
            "Model Prediction Summary:",
            f"  - Predicted direction: {direction}",
            f"  - Estimated price change: {estimate}%",
            f"  - Prediction horizon: {horizon}",
        ]

    context_block = "\n".join(context_lines)

    prompt = f"""You are an educational financial assistant helping users understand stock market concepts clearly and neutrally.

Using ONLY the structured data below, write a concise educational summary (3–5 sentences) that:
- Explains what the data suggests in simple, non-technical language
- Relates it to the user's risk profile ({request.risk_profile})
- Acknowledges that markets are uncertain and past data does not guarantee future results
- Does NOT recommend buying, selling, or any specific action

--- Structured Data ---
{context_block}
-----------------------

After your summary, you MUST end your response with EXACTLY this disclaimer on its own line:
"This is for educational purposes only. It is not financial advice. Investing involves risk. Consult a licensed financial advisor before making any investment decisions."

Do not add any text after the disclaimer."""

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model = "gemini-2.5-flash",
            contents=prompt
        )
        return {"advice": response.text.strip()}

    except HTTPException:
        raise  # Re-raise auth / config errors as-is
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"LLM generation failed: {str(e)}"
        )

# ──────────────────────────────────────────────────────────────
# Backtesting Endpoint (Protected)
# ──────────────────────────────────────────────────────────────

from src.backtesting.engine import run_backtest

class BacktestRequest(BaseModel):
    ticker: str                  # e.g. "TSLA"
    start: str                   # e.g. "2022-01-01"
    cash: float = 10000          # initial portfolio cash

@app.post("/strategy/backtest")
async def backtest_strategy(request: BacktestRequest, user: dict = Depends(get_current_user)):
    """
    Run a historical backtest of the ML trading strategy using Backtrader.
    Returns portfolio performance metrics.
    """
    print(f"DEBUG: Backtest {request.ticker} from {request.start} cash={request.cash} uid={user['uid']}")
    try:
        result = run_backtest(
            ticker=request.ticker,
            start=request.start,
            cash=request.cash,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Backtest Error: {e}")
        raise HTTPException(status_code=500, detail=f"Backtest failed: {str(e)}")

# ──────────────────────────────────────────────────────────────
# Run Server
# ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, reload=True)

