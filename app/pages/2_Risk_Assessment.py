import streamlit as st
import sys
from pathlib import Path

# Add project root to sys.path at the VERY TOP
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.append(str(BASE_DIR))

import requests
import json
from app.utils.auth_utils import require_auth, get_auth_headers, logout

# Configuration
API_BASE_URL = "http://127.0.0.1:8001"  # FastAPI port
API_ENDPOINT = f"{API_BASE_URL}/risk"

st.set_page_config(page_title="FinBot - Risk Assessment", layout="centered")

# Helper function to mark risk as completed in Firestore
def mark_risk_completed_in_firestore():
    """Mark user's risk assessment as completed in Firestore"""
    try:
        headers = get_auth_headers()
        response = requests.post(
            "http://127.0.0.1:8001/user/profile/risk-completed",
            headers=headers,
            timeout=5
        )
        return response.status_code == 200
    except Exception as e:
        print(f"Failed to mark risk as completed: {e}")
        return False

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

# Custom header with user info and logout
user_email = st.session_state.get("user_email", st.session_state.get("user", "User"))
col1, col2, col3 = st.columns([6, 2, 1])
with col1:
    st.empty()  # Spacer
with col2:
    st.markdown(f"**👤 {user_email}**")
with col3:
    if st.button("Logout", key="logout_btn"):
        logout()
        st.switch_page("pages/1_Auth.py")

st.markdown("---")

# Navigation button to Home
col_nav1, col_nav2 = st.columns([1, 6])
with col_nav1:
    if st.button("← Home", key="nav_home"):
        st.switch_page("pages/3_Home.py")

st.title("Risk Tolerance Assessment")
st.markdown("""
Answer the following questions to help determine your investment risk profile.  
This is for **educational purposes only** — not personalized financial advice.  
Consult a licensed advisor for real decisions.
""")

# Questions (6 total - mix of multiple choice and scale)
st.subheader("1. What is your primary investment goal?")
goal = st.radio(
    "Select one:",
    [
        "Preserve capital (very low risk)",
        "Generate steady income with some growth",
        "Achieve long-term capital growth (moderate risk)",
        "Maximize growth even with high volatility"
    ],
    index=1
)

st.subheader("2. What is your investment time horizon?")
horizon = st.radio(
    "How long until you need the money?",
    [
        "Less than 3 years",
        "3–5 years",
        "6–10 years",
        "More than 10 years"
    ],
    index=2
)

st.subheader("3. How would you react to a 20% drop in your portfolio value in one year?")
reaction = st.radio(
    "Choose the response that best describes you:",
    [
        "I would sell everything to avoid further losses",
        "I would be concerned and consider reducing risk",
        "I would stay invested — markets recover",
        "I would see it as a buying opportunity"
    ],
    index=2
)

st.subheader("4. How comfortable are you with short-term fluctuations?")
fluctuation = st.slider(
    "1 = Very uncomfortable (prefer stability), 5 = Very comfortable (expect ups & downs)",
    min_value=1,
    max_value=5,
    value=3,
    step=1
)

st.subheader("5. What is your investment experience level?")
experience = st.radio(
    "Select one:",
    [
        "Beginner (little/no experience)",
        "Intermediate (some stocks/funds)",
        "Advanced (understand volatility, diversification)"
    ],
    index=1
)

st.subheader("6. If you could increase potential returns by taking more risk, would you?")
more_risk = st.slider(
    "1 = No, prioritize protection, 5 = Yes, willing to take significant risk",
    min_value=1,
    max_value=5,
    value=3,
    step=1
)

# Simple deterministic scoring function (client-side for demo; move to API later)
def calculate_risk_score():
    score = 0
    
    # Goal (0-3)
    goal_map = {"Preserve capital (very low risk)": 0, 
                "Generate steady income with some growth": 1,
                "Achieve long-term capital growth (moderate risk)": 2,
                "Maximize growth even with high volatility": 3}
    score += goal_map.get(goal, 1)
    
    # Horizon (0-3)
    horizon_map = {"Less than 3 years": 0, "3–5 years": 1, "6–10 years": 2, "More than 10 years": 3}
    score += horizon_map.get(horizon, 2)
    
    # Reaction (0-3)
    reaction_map = {"I would sell everything to avoid further losses": 0,
                    "I would be concerned and consider reducing risk": 1,
                    "I would stay invested — markets recover": 2,
                    "I would see it as a buying opportunity": 3}
    score += reaction_map.get(reaction, 2)
    
    # Fluctuation & More Risk sliders (direct 1-5)
    score += (fluctuation - 1)  # 0-4
    score += (more_risk - 1)    # 0-4
    
    # Experience bonus (0-2)
    exp_map = {"Beginner (little/no experience)": 0,
               "Intermediate (some stocks/funds)": 1,
               "Advanced (understand volatility, diversification)": 2}
    score += exp_map.get(experience, 1)
    
    return score  # Max ~24

if st.button("Calculate My Risk Profile", type="primary"):
    with st.spinner("Analyzing..."):
        try:
            # Collect as NAMED DICT matching RiskRequest model
            payload = {
                "goal": goal,
                "horizon": horizon,
                "reaction": reaction,
                "fluctuation": fluctuation,
                "experience": experience,
                "more_risk": more_risk
            }

            print("DEBUG: Sending to API:", payload)  # For your terminal debugging

            # Option 2: Send to API (recommended for production)
            headers = get_auth_headers()
            
            payload = {
                "goal": goal,
                "horizon": horizon,
                "reaction": reaction,
                "fluctuation": fluctuation,
                "experience": experience,
                "more_risk": more_risk
            }
            
            response = requests.post(
                API_ENDPOINT,  
                json=payload,
                headers=headers,
                timeout=10
            )

            if response.status_code == 200:
                result = response.json()
                st.success(f"Your Risk Profile: **{result['risk_profile']}** (Score: {result['score']})")
                st.info(result['description'])
                
                # Mark as completed in Firestore AND session cache
                if mark_risk_completed_in_firestore():
                    st.session_state.risk_completed = True
                    st.session_state.risk_profile = result["risk_profile"]  # Store for use across pages
                    st.success("✅ Risk assessment saved to your profile!")
                else:
                    st.warning("⚠️ Could not save to profile. Please try again later.")
                
                # Offer to go to home page
                if st.button("Continue to Home Page →"):
                    st.switch_page("pages/3_Home.py")
            else:
                st.error(f"API Error {response.status_code}: {response.text}")
                st.info("Check backend console for logs")

        except requests.exceptions.ConnectionError:
            st.error("Cannot connect to backend API. Is FastAPI running on port 8001?")
        except Exception as e:
            st.error(f"Unexpected error: {str(e)}")

st.markdown("---")
st.caption("This is a simplified educational tool. Real risk profiling should involve a qualified advisor.")