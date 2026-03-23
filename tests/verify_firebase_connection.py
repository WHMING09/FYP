import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Load env vars (simulating behavior in main.py)
load_dotenv()

# Add src to path so we can import 'src.db.firebase' or 'db.firebase'
# Assuming we are running from project root
sys.path.append(os.path.join(os.getcwd(), 'src'))

print("Attempting to import firebase module...")
try:
    from db import firebase
    print("Successfully imported db.firebase")
    
    print("Attempting to write to Firestore...")
    # Try to log
    log_id = firebase.log_risk(
        user_id="verification_script_user",
        answers={"test": "direct_verification", "source": "script"},
        profile="Verification Profile",
        score=100
    )
    
    if log_id:
        print(f"SUCCESS: Logged to Firestore with ID: {log_id}")
    else:
        print("FAILURE: log_risk returned None (check previous error logs)")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
