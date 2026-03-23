"""
Authentication utilities for Streamlit app.
Handles session persistence across page refreshes using query parameters.
"""
import streamlit as st
import requests
from typing import Optional, Dict, Any


def get_session_from_query() -> Optional[str]:
    """Retrieve session_id from query parameters if available."""
    query_params = st.query_params
    return query_params.get("session_id", None)


def set_session_in_query(session_id: str):
    """Store session_id in query parameters for persistence."""
    st.query_params["session_id"] = session_id


def clear_session_from_query():
    """Remove session_id from query parameters."""
    if "session_id" in st.query_params:
        del st.query_params["session_id"]


def restore_session() -> bool:
    """
    Restore session from query parameters if available.
    Validates the session with the backend.
    Returns True if session is valid, False otherwise.
    """
    session_id = get_session_from_query()
    
    if not session_id:
        return False
    
    # Validate session with backend
    try:
        resp = requests.get(
            "http://127.0.0.1:8001/auth/validate",
            headers={"Authorization": f"Bearer {session_id}"},
            timeout=5
        )
        
        if resp.status_code == 200:
            user_data = resp.json()
            # Restore session state
            st.session_state.session_id = session_id
            st.session_state.user_email = user_data.get("email", "")
            st.session_state.user_id = user_data.get("uid", "")
            
            # Restore risk_completed status
            try:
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
            except:
                st.session_state.risk_completed = False
            
            return True
        else:
            # Session invalid, clear it
            clear_session_from_query()
            return False
    except Exception as e:
        # Backend unreachable or error
        print(f"Session validation error: {e}")
        return False


def require_auth(redirect_to: str = "pages/1_Auth.py"):
    """
    Check if user is authenticated. If not, redirect to login.
    Call this at the top of protected pages.
    """
    # First, try to restore from query params if session_state is empty
    if "session_id" not in st.session_state:
        if not restore_session():
            st.switch_page(redirect_to)
            st.stop()
    
    # Validate current session
    session_id = st.session_state.get("session_id")
    if not session_id:
        st.switch_page(redirect_to)
        st.stop()
    
    # Ensure session_id is in query params for persistence
    if get_session_from_query() != session_id:
        set_session_in_query(session_id)
    
    # Verify session is still valid
    try:
        resp = requests.get(
            "http://127.0.0.1:8001/auth/validate",
            headers={"Authorization": f"Bearer {session_id}"},
            timeout=5
        )
        if resp.status_code != 200:
            # Session invalid, clear everything
            logout()
            st.switch_page(redirect_to)
            st.stop()
    except Exception as e:
        # Backend error - for now, allow access but log error
        print(f"Session validation error: {e}")


def logout():
    """Clear session and logout from backend."""
    session_id = st.session_state.get("session_id")
    
    if session_id:
        try:
            requests.delete(
                "http://127.0.0.1:8001/auth/session",
                headers={"Authorization": f"Bearer {session_id}"},
                timeout=5
            )
        except:
            pass  # Ignore errors on logout
    
    st.session_state.clear()
    clear_session_from_query()


def get_auth_headers() -> Dict[str, str]:
    """Get Authorization headers for API requests."""
    session_id = st.session_state.get("session_id")
    if not session_id:
        raise ValueError("No session_id found. User must be authenticated.")
    return {"Authorization": f"Bearer {session_id}"}
