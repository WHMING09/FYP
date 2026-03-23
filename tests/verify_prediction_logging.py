import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Load env vars
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("Warning: python-dotenv not installed, skipping load_dotenv()")

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

try:
    from db import firebase
    print("Successfully imported db.firebase")
    
    print("Attempting to write a prediction log to Firestore...")
    # Try to log
    log_id = firebase.log_prediction(
        user_id="test_user_123",
        ticker="AAPL",
        horizon="5d",
        predicted_return=0.025,
        direction="up",
        estimate_pct=2.5,
        mse=0.0001
    )
    
    if log_id:
        print(f"SUCCESS: Logged prediction to Firestore with ID: {log_id}")
    else:
        print("FAILURE: log_prediction returned None")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
