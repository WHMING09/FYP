# pages/3_Home.py
import streamlit as st
import requests
import plotly.express as px
import pandas as pd
import plotly.graph_objects as go
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.append(str(BASE_DIR))

from app.utils.auth_utils import require_auth, get_auth_headers, logout

# API endpoint
API_URL = "http://127.0.0.1:8001/data/ticker"
PREDICT_URL = "http://127.0.0.1:8001/advice/predict"
ADVICE_URL = "http://127.0.0.1:8001/advice/generate"

st.set_page_config(page_title="FinBot - Home", layout="wide")

# Hide sidebar
st.markdown("""
    <style>
        [data-testid="stSidebar"] {
            display: none;
        }
    </style>
""", unsafe_allow_html=True)

# Require login - redirect if not authenticated
require_auth()


# Helper Functions & Session State Initialization

def fetch_ticker_data(ticker, period):
    try:
        headers = get_auth_headers()
        payload = {"ticker": ticker, "period": period}
        response = requests.post(API_URL, json=payload, headers=headers, timeout=10)
        if response.status_code == 200:
            return response.json().get("data", [])
        else:
            st.error(f"API error {response.status_code}: {response.text}")
            return None
    except Exception as e:
        st.error(f"Error connecting to API: {str(e)}")
        return None

def trigger_fetch_callback():
    st.session_state.trigger_fetch = True

# Initialize session state
if "last_ticker" not in st.session_state:
    st.session_state.last_ticker = "TSLA"
if "last_period" not in st.session_state:
    st.session_state.last_period = "1mo"
if "last_label" not in st.session_state:
    st.session_state.last_label = "Last 1 month"
if "trigger_fetch" not in st.session_state:
    st.session_state.trigger_fetch = True

# 2. Early Fetch Execution (for Header display)

# We perform an initial fetch if needed so the header has data immediately
if st.session_state.get("trigger_fetch", False) or "last_data" not in st.session_state:
    with st.spinner("Loading initial data..."):
        data = fetch_ticker_data(st.session_state.last_ticker, st.session_state.last_period)
        if data:
            st.session_state.last_data = data
            st.session_state.trigger_fetch = False

# Custom header with user info and logout
user_email = st.session_state.get("user_email", st.session_state.get("user", "User"))
col1, col2, col3, col4 = st.columns([8, 3, 2, 1])

with col1:
    st.title("FinBot")

with col2:
    # Current Price Display
    if "last_data" in st.session_state and st.session_state.last_data:
        latest_df = pd.DataFrame(st.session_state.last_data)
        if not latest_df.empty:
            latest_price = latest_df["Close"].iloc[-1]
            prev_price = latest_df["Close"].iloc[-2] if len(latest_df) > 1 else latest_price
            delta = latest_price - prev_price
            st.metric(
                label=f"{st.session_state.last_ticker} Current Price",
                value=f"${latest_price:,.2f}",
                delta=f"{delta:,.2f} ({ (delta/prev_price)*100 :.2f}%)" if prev_price != 0 else None
            )

with col3:
    st.markdown(f"<div style='margin-top: 25px;'><strong>User:</strong> {user_email}</div>", unsafe_allow_html=True)

with col4:
    st.markdown("<div style='margin-top: 20px;'>", unsafe_allow_html=True)
    if st.button("Logout", key="logout_btn"):
        logout()
        st.switch_page("pages/1_Auth.py")
    st.markdown("</div>", unsafe_allow_html=True)

st.markdown("---")

# Soft reminder if risk not completed
if not st.session_state.get("risk_completed", False):
    st.info("Complete your [Risk Assessment](2_Risk_Assessment.py) for personalized recommendations!")

st.markdown("""
Search for a stock ticker (e.g TSLA or SPY) and view historical charts.  
This is for educational purposes only — not financial advice.
""")

# Function to plot data
def plot_ticker_data(data, ticker, selected_label, chart_type):
    if not data:
        st.warning("No data returned for this period.")
        return

    df = pd.DataFrame(data)
    df["Date"] = pd.to_datetime(df["Date"])

    if df.empty:
        st.warning("No data points available for the selected period.")
        return

    if chart_type == "Candlestick":
        fig = go.Figure(
            data=[
                go.Candlestick(
                    x=df["Date"],
                    open=df["Open"],
                    high=df["High"],
                    low=df["Low"],
                    close=df["Close"]
                )
            ]
        )
        fig.update_layout(
            title=f"{ticker} Price History ({selected_label})",
            xaxis_title="Date",
            yaxis_title="Price",
            xaxis_rangeslider_visible=True
        )
        st.plotly_chart(fig, use_container_width=True)

        # Volume chart
        vol_fig = px.bar(
            df,
            x="Date",
            y="Volume",
            title="Trading Volume"
        )
        st.plotly_chart(vol_fig, use_container_width=True)
    else:
        # Line chart
        fig = px.line(
            df,
            x="Date",
            y="Close",
            title=f"{ticker} Closing Prices ({selected_label})"
        )
        fig.update_layout(
            xaxis_title="Date",
            yaxis_title="Price"
        )
        st.plotly_chart(fig, use_container_width=True)

        # Data table (shared)
        st.dataframe(
            df[["Date", "Open", "High", "Low", "Close", "Volume"]],
            use_container_width=True
        )

# Layout for controls
col_ticker, col_period, col_chart = st.columns([2, 2, 2])

with col_ticker:
    ticker = st.text_input(
        "Ticker Symbol", 
        value=st.session_state.last_ticker,
        key="ticker_input",
        on_change=trigger_fetch_callback
    ).upper()

with col_period:
    period_options = {
        "Last 5 days": "5d",
        "Last 1 month": "1mo",
        "Last 3 months": "3mo",
        "Last 6 months": "6mo",
        "Last 1 year": "1y",
        "Year to date": "ytd",
        "Maximum available": "max"
    }
    # Find the index of the last used period
    labels_list = list(period_options.keys())
    try:
        default_index = labels_list.index(st.session_state.last_label)
    except ValueError:
        default_index = 1
        
    selected_label = st.selectbox(
        "Time Period", 
        labels_list, 
        index=default_index,
        key="period_select",
        on_change=trigger_fetch_callback
    )
    period = period_options[selected_label]

with col_chart:
    chart_type = st.radio("Chart Type", ["Line", "Candlestick"], horizontal=True)

# Fetch button
refresh_clicked = st.button("Refresh Data")

# Execution logic for fetching
if refresh_clicked:
    with st.spinner("Refreshing data..."):
        data = fetch_ticker_data(ticker, period)
        if data is not None:
            st.session_state.last_data = data
            st.session_state.last_ticker = ticker
            st.session_state.last_period = period
            st.session_state.last_label = selected_label
        st.session_state.trigger_fetch = False
elif st.session_state.get("trigger_fetch", False):
    # This covers changes from selectbox/text_input via callback
    with st.spinner("Updating data..."):
        data = fetch_ticker_data(ticker, period)
        if data is not None:
            st.session_state.last_data = data
            st.session_state.last_ticker = ticker
            st.session_state.last_period = period
            st.session_state.last_label = selected_label
        st.session_state.trigger_fetch = False
        
# Display data if available in session state
if "last_data" in st.session_state:
    plot_ticker_data(
        st.session_state.last_data, 
        st.session_state.last_ticker, 
        st.session_state.last_label, 
        chart_type
    )



# Unified: AI Stock Analysis & Educational Advice
st.markdown("---")
st.subheader("🤖 AI Stock Analysis & Educational Advice")
st.caption(
    "Select a horizon and click the button below. "
    "FinBot will run a machine learning prediction on historical data, "
    "then generate a plain-English educational summary tailored to your risk profile. "
    "This is **not** financial advice."
)

FULL_ADVICE_URL = "http://127.0.0.1:8001/advice/full"

analysis_col1, analysis_col2 = st.columns([1, 3])
with analysis_col1:
    horizon_options = {"5 Days": "5d", "1 Month": "1mo", "6 Months": "6mo"}
    selected_horizon_label = st.selectbox(
        "Prediction Horizon",
        list(horizon_options.keys()),
        key="horizon_select"
    )
    horizon_code = horizon_options[selected_horizon_label]

risk_profile = st.session_state.get("risk_profile", "Balanced")
st.markdown(f"**Your risk profile:** `{risk_profile}`")

if st.button("Analyse & Get AI Advice", key="full_advice_btn", type="primary"):
    ticker = st.session_state.get("last_ticker", "TSLA")
    with st.spinner(f"Running XGBoost model on {ticker} → asking Gemini to explain..."):
        try:
            headers = get_auth_headers()
            payload = {
                "ticker": ticker,
                "horizon": horizon_code,
                "risk_profile": risk_profile,
                "historical_trend": None
            }
            resp = requests.post(FULL_ADVICE_URL, json=payload, headers=headers, timeout=40)

            if resp.status_code == 200:
                data = resp.json()
                st.session_state.full_advice_result = data
                st.session_state.full_advice_ticker = ticker
                st.session_state.full_advice_horizon = selected_horizon_label
            else:
                st.error(f"Error {resp.status_code}: {resp.text}")

        except Exception as e:
            st.error(f"Request failed: {str(e)}")

# Display result if available
if "full_advice_result" in st.session_state:
    result = st.session_state.full_advice_result
    ticker_shown  = st.session_state.get("full_advice_ticker", "")
    horizon_shown = st.session_state.get("full_advice_horizon", "")

    st.markdown(f"#### Results for **{ticker_shown}** — {horizon_shown}")

    # Anomaly warning banner
    if result.get("is_anomaly", False):
        st.error(
            "⚠️ **Anomaly Detected:** This prediction is unusually large for the selected horizon. "
            "The model may be overfitting or reacting to an outlier pattern. "
            "Treat this output with extra caution."
        )

    # Prediction metrics row
    m1, m2, m3 = st.columns(3)
    with m1:
        icon = "📈" if result["direction"] == "up" else "📉"
        st.metric("Predicted Direction", f"{icon} {result['direction'].upper()}")
    with m2:
        st.metric("Estimated Change", f"{result['estimate_pct']}%")
    with m3:
        st.metric("Model Error (MSE)", f"{result['mse_test']:.5f}")

    features = result.get("features_used", [])
    feature_str = ", ".join(features) if features else "lag, MA5, MA20"
    st.caption(
        f"XGBoost trained on 3y of daily data using {len(features)} features: {feature_str}. "
        "Educational only — not financial advice."
    )

    # Gemini advice — split body from disclaimer
    advice = result.get("advice", "")
    DISCLAIMER = (
        "This is for educational purposes only. It is not financial advice. "
        "Investing involves risk. Consult a licensed financial advisor before "
        "making any investment decisions."
    )
    st.markdown("#### 📖 Educational Summary")
    if DISCLAIMER in advice:
        body, _ = advice.split(DISCLAIMER, 1)
        st.info(body.strip())
    else:
        st.info(advice)
    st.warning(f"⚠️ {DISCLAIMER}")

# Historical Strategy Backtesting
st.markdown("---")
st.subheader("📉 Historical Strategy Backtesting")
st.caption(
    "Evaluate how the ML strategy would have performed in the past. "
    "This uses an expanding-window model to avoid look-ahead bias, "
    "retraining the XGBoost model periodically as it moves through history."
)

with st.expander("Configure & Run Backtest"):
    bt_col1, bt_col2 = st.columns(2)
    with bt_col1:
        default_start = datetime.now() - timedelta(days=365)
        bt_start_date = st.date_input("Backtest Start Date", value=default_start)
    with bt_col2:
        bt_initial_cash = st.number_input("Initial Cash ($)", value=10000, step=1000)

    if st.button(" Run Backtest", key="run_backtest_btn"):
        ticker = st.session_state.get("last_ticker", "TSLA")
        BACKTEST_URL = "http://127.0.0.1:8001/strategy/backtest"
        
        with st.spinner(f"Running historical backtest for {ticker}... This may take a minute."):
            try:
                headers = get_auth_headers()
                payload = {
                    "ticker": ticker,
                    "start": bt_start_date.strftime("%Y-%m-%d"),
                    "cash": float(bt_initial_cash)
                }
                resp = requests.post(BACKTEST_URL, json=payload, headers=headers, timeout=180)

                if resp.status_code == 200:
                    st.session_state.backtest_results = resp.json()
                    st.session_state.backtest_ticker = ticker
                else:
                    st.error(f"Error {resp.status_code}: {resp.text}")

            except Exception as e:
                st.error(f"Request failed: {str(e)}")

# Display Backtest Results
if "backtest_results" in st.session_state:
    res = st.session_state.backtest_results
    bt_ticker = st.session_state.get("backtest_ticker", "")
    
    st.markdown(f"### Backtest Results for **{bt_ticker}**")
    
    # Strategy vs Buy & Hold
    col_strat, col_bh = st.columns(2)
    
    with col_strat:
        st.markdown("#### 🤖 ML Strategy")
        st.metric("Final Value", f"${res['strategy_final_value']:,.2f}")
        delta_strat = f"{res['strategy_return_pct']}%"
        st.metric("Total Return", delta_strat, delta=delta_strat)
        st.metric("Total Trades", res['total_trades'])

    with col_bh:
        st.markdown("#### 📈 Buy & Hold (Benchmark)")
        st.metric("Final Value", f"${res['buy_hold_final_value']:,.2f}")
        delta_bh = f"{res['buy_hold_return_pct']}%"
        st.metric("Total Return", delta_bh, delta=delta_bh)
        st.caption("Benchmark: Buying on start date and holding until today.")

    if st.checkbox("Show Detailed Trade Log"):
        if res.get("trade_log"):
            log_df = pd.DataFrame(res["trade_log"])
            st.dataframe(log_df, use_container_width=True)
        else:
            st.info("No trades were made during this period.")
