import requests

# We need to simulate a login session to upload, but we can also just run the RAG summarizer directly to test!
from config import Config
from google import genai
from rag import process_file
from chat import generate_doc_summary

print("Testing RAG extraction and summary locally...")
try:
    # Use one of the uploaded files
    file_path = "uploads/mount/01_TechNova_Enterprise_Report.pdf"
    import os
    if not os.path.exists(file_path):
        # Let's find any file in uploads
        for root, dirs, files in os.walk("uploads"):
            for f in files:
                file_path = os.path.join(root, f)
                break
            if file_path:
                break
                
    print(f"Using test file: {file_path}")
    full_text = process_file(file_path, "mount")
    print(f"Extracted text length: {len(full_text) if full_text else 0}")
    print("Generating summary...")
    summary = generate_doc_summary(os.path.basename(file_path), full_text)
    print("--- SUMMARY ---")
    print(summary)
    print("---------------")
except Exception as e:
    import traceback
    traceback.print_exc()
