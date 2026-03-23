# pages/1_Auth.py
import streamlit as st
import sys
import os
import requests
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.append(str(BASE_DIR))

import pyrebase
from src.config.firebase_client import FIREBASE_CONFIG
from app.utils.auth_utils import restore_session, set_session_in_query, clear_session_from_query, logout

# Initialize Firebase client
firebase = pyrebase.initialize_app(FIREBASE_CONFIG)
auth_client = firebase.auth()

# Hide sidebar on login page
st.markdown("""
    <style>
        [data-testid="stSidebar"] {
            display: none;
        }
    </style>
""", unsafe_allow_html=True)

# Check if user is already logged in (from query params)
if "session_id" not in st.session_state:
    restore_session()

# If already logged in, redirect to appropriate page
if "session_id" in st.session_state:
    if st.session_state.get("risk_completed", False):
        st.switch_page("pages/3_Home.py")
    else:
        st.switch_page("pages/2_Risk_Assessment.py")

st.title("FinBot - Login")

# Tabs
tab1, tab2 = st.tabs(["Login", "Sign Up"])

with tab1:
    email = st.text_input("Email")
    pw = st.text_input("Password", type="password")

    if st.button("Login"):
        try:
            # Step 1: Authenticate with Firebase
            resp = auth_client.sign_in_with_email_and_password(email, pw)
            id_token = resp["idToken"]

            # Step 2: Exchange Firebase token for backend session ID
            session_resp = requests.post(
                "http://127.0.0.1:8001/auth/session",
                headers={"Authorization": f"Bearer {id_token}"},
                timeout=10
            )

            if session_resp.status_code == 200:
                session_data = session_resp.json()
                session_id = session_data["session_id"]
                
                # Store in session state
                st.session_state.session_id = session_id
                st.session_state.user_email = resp["email"]
                st.session_state.user_id = resp["localId"]
                
                # Store in query params for persistence across refreshes
                set_session_in_query(session_id)

                st.success("Logged in successfully!")
                
                # Check risk profile completion (via /user/profile)
                profile_resp = requests.get(
                    "http://127.0.0.1:8001/user/profile",
                    headers={"Authorization": f"Bearer {session_id}"},
                    timeout=5
                )

                if profile_resp.ok:
                    profile = profile_resp.json()
                    st.session_state.risk_completed = profile.get("risk_completed", False)
                else:
                    st.session_state.risk_completed = False

                # Auto redirect
                if st.session_state.risk_completed:
                    st.switch_page("pages/3_Home.py")
                else:
                    st.switch_page("pages/2_Risk_Assessment.py")
            else:
                st.error(f"Session creation failed: {session_resp.text}")

        except Exception as e:
            st.error(f"Login error: {str(e)}")

with tab2:
    new_email = st.text_input("New Email")
    new_pw = st.text_input("New Password", type="password")

    if st.button("Sign Up"):
        try:
            auth_client.create_user_with_email_and_password(new_email, new_pw)
            st.success("Account created! Please login.")
        except Exception as e:
            st.error(f"Sign up error: {str(e)}")

# Sidebar (only if logged in)
if "session_id" in st.session_state:
    st.sidebar.success(f"User: {st.session_state.get('user_email', 'Logged in')}")
    if st.sidebar.button("Logout"):
        logout()
        st.rerun()