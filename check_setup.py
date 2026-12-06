"""Run this first:  python check_setup.py
Checks that your Gemini key works, then makes a tiny REAL test call to find a model that works for you."""
import sys

from itinerai.config import get_api_key, get_model_name
from itinerai.llm import discover_models

key = get_api_key()
if not key or key == "PASTE_YOUR_KEY_HERE":
    print("No key found. Copy .env.example to .env and paste your key (see README step 3).")
    sys.exit(1)

try:
    models = discover_models(key)
except Exception as e:
    print(f"Key check failed: {str(e)[:300]}")
    sys.exit(1)

print(f"Key accepted. {len(models)} suitable model(s) found. Testing them with a real call...\n")
from langchain_google_genai import ChatGoogleGenerativeAI

wanted = get_model_name()
order = ([wanted] if wanted not in models else []) + models
working = None
for m in order[:8]:
    try:
        ChatGoogleGenerativeAI(model=m, google_api_key=key).invoke("Reply with the single word: ok")
        print(f"  WORKS   {m}")
        working = working or m
        if m == wanted:
            break
    except Exception as e:
        print(f"  FAILED  {m}  ->  {str(e)[:110]}")

if not working:
    print("\nNo model worked. Check the errors above (quota? region? key restrictions?).")
    sys.exit(1)
print(f"\nPut this in your .env:\nGEMINI_MODEL={working}")
