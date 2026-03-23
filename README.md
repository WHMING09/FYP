# FinBot - AI-Powered Financial Advisor Bot

**Project Title:** AI-Powered Financial Advisor Bot for Active Portfolio Management  
**Student:** Hao Ming
**Module:** Final Year Project (BSc Computer Science)  
**Goal:** A dynamic investment recommendation system using real-time financial data, XGBoost-based price forecasting, and Gemini-driven educational advice.

---

## 🚀 Project Status: Production Ready (March 22, 2026)

The project has evolved from a basic MVP into a feature-rich financial analysis platform.

### Key Features
- **Secure Authentication**: Firebase-backed session management with opaque bearer tokens.
- **AI Price Forecasting**: Integrated **XGBoost** regression model trained on technical indicators (MACD, RSI, Bollinger Bands) to predict N-day forward returns.
- **LLM-Driven Insights**: Uses **Gemini 2.5 Flash** to generate context-aware, educational market summaries tailored to the user's risk profile.
- **Dynamic Risk Assessment**: Interactive questionnaire that calculates and logs user investment profiles.
- **Strategy Backtesting**: A dedicated **Backtrader** engine that simulates the trading strategy on historical data, complete with a Buy & Hold benchmark.
- **Real-Time Data**: Live market feeds using `yfinance` for up-to-date analysis.

---

## 🏗 Folder Structure
```text
FInal/
├── app/                        # Streamlit Frontend
│   ├── main.py                 # Landing Page & Entry Point
│   ├── pages/
│   │   ├── 1_Auth.py           # Secure Login/Signup
│   │   ├── 2_Risk_Assessment.py # Interactive Risk Profiling
│   │   └── 3_Home.py           # Core Analysis & Backtesting Dashboard
│   └── utils/
│       └── auth_utils.py       # Helper functions for session handling
├── src/
│   ├── api/
│   │   └── main.py             # FastAPI Backend (XGBoost logic, Gemini prompts, Auth)
│   ├── backtesting/
│   │   ├── engine.py           # Backtrader orchestration
│   │   └── strategy.py         # ML-driven trading strategy logic
│   ├── db/
│   │   └── firebase.py         # Firestore logging (Risk, Predictions, Logs)
│   └── config/
│       └── firebase_client.py  # Frontend Firebase configuration
├── requirements.txt            # Project dependencies
└── .env                        # Environment variables (API Keys & Config)
```

---

## 🛠 Setup & Installation

### 1. Environment Variables (`.env`)
Ensure you have a `.env` file in the root directory:
```env
GEMINI_API_KEY=your_gemini_key
GOOGLE_APPLICATION_CREDENTIALS=firebase-service-account.json
# Client-side info for Firebase
```

### 2. Dependencies
We recommend using **Conda** for environment management:
```bash
conda activate finbot-env
pip install -r requirements.txt
```

---

## 🏃 How to Run

### Step 1: Start the Backend (FastAPI)
```bash
# From project root
cd src/api
uvicorn src.api.main:app --reload --port 8001
```

### Step 2: Start the Frontend (Streamlit)
```bash
# In a new terminal
cd app
streamlit run main.py
```

---

## 🛡 Disclaimer
This is an educational prototype built for a Final Year Project — **it is NOT real financial advice**. All recommendations and predictions are for demonstration purposes only. Consult a licensed professional for actual investment decisions.