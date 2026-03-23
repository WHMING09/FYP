from google import genai
import os
from dotenv import load_dotenv
import logging

logging.basicConfig(filename='verify_llm.log', level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')

def verify_gemini():
    logging.info("--- Gemini LLM Verification Started ---")
    print("--- Gemini LLM Verification Started ---")
    
    # Load .env
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    
    if not api_key:
        logging.error("GEMINI_API_KEY not found in .env file.")
        print("❌ Error: GEMINI_API_KEY not found in .env file.")
        return
    
    # Create client (new SDK)
    try:
        client = genai.Client(api_key=api_key)
        logging.info("genai.Client() created successfully.")
        print("✅ genai.Client() created successfully.")
    except Exception as e:
        logging.error(f"Error creating client: {e}")
        print(f"❌ Error creating client: {e}")
        return

    # Attempt generation
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents="Say 'Gemini is working!' in a friendly way."
        )
        logging.info(f"Response from Gemini: {response.text.strip()}")
        print(f"\n🤖 Response from Gemini:\n{response.text.strip()}")
        logging.info("Verification SUCCESSFUL!")
        print("\n✅ Verification SUCCESSFUL!")
    except Exception as e:
        logging.error(f"Generation failed: {e}")
        print(f"\n❌ Generation failed: {e}")

if __name__ == "__main__":
    verify_gemini()
