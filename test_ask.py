import sys
import os
sys.path.append(os.getcwd())

from config import Config
from google import genai
from rag import retrieve_context

try:
    tenant = "shiva"
    question = "summarie"
    print("Retrieving context...")
    docs = retrieve_context(question, tenant)
    print(f"Context docs: {docs}")
    
    context = "\n".join(docs)
    prompt = f"Context: {context}\nQuestion: {question}"
    
    print("Calling Gemini API...")
    client = genai.Client(api_key=Config.GEMINI_API_KEY)
    response = client.models.generate_content(
        model="gemini-1.5-flash",
        contents=prompt
    )
    print("Response:", response.text)
except Exception as e:
    import traceback
    traceback.print_exc()
