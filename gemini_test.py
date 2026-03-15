from dotenv import load_dotenv
import os
from pathlib import Path
import google.generativeai as genai

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

key = os.getenv("GOOGLE_API_KEY")
print("Key loaded:", bool(key), "prefix:", (key or "")[:10])

if not key:
    print("ERROR: No GOOGLE_API_KEY found!")
    exit(1)

genai.configure(api_key=key)
model = genai.GenerativeModel("gemini-1.5-flash")
resp = model.generate_content("ping")
print("Response:", resp.text)
print("SUCCESS!")
