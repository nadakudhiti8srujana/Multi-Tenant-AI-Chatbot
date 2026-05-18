from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from sentence_transformers import SentenceTransformer
import chromadb

# Embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")

# ChromaDB client
client = chromadb.PersistentClient(path="chroma_db")


import os
import pandas as pd
import docx
from langchain_core.documents import Document

def process_file(file_path, tenant):

    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == ".pdf":
        loader = PyPDFLoader(file_path)
        pages = loader.load()
    elif ext == ".docx":
        doc = docx.Document(file_path)
        text = "\\n".join([p.text for p in doc.paragraphs])
        pages = [Document(page_content=text)]
    elif ext in [".txt", ".md", ".markdown"]:
        with open(file_path, 'r', encoding='utf-8') as f:
            pages = [Document(page_content=f.read())]
    elif ext in [".csv", ".xlsx", ".xls"]:
        if ext == ".csv":
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
        text = df.to_string()
        pages = [Document(page_content=text)]
    elif ext == ".pptx":
        from pptx import Presentation
        prs = Presentation(file_path)
        text = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    text.append(shape.text)
        pages = [Document(page_content="\n".join(text))]
    elif ext == ".json":
        import json
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            text = json.dumps(data, indent=2)
            pages = [Document(page_content=text)]
    elif ext == ".xml":
        with open(file_path, 'r', encoding='utf-8') as f:
            text = f.read()
            pages = [Document(page_content=text)]
    elif ext in [".html", ".htm"]:
        from html.parser import HTMLParser
        class MLStripper(HTMLParser):
            def __init__(self):
                super().__init__()
                self.reset()
                self.fed = []
            def handle_data(self, d):
                self.fed.append(d)
            def get_data(self):
                return ''.join(self.fed)
        with open(file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
            stripper = MLStripper()
            stripper.feed(html_content)
            clean_text = stripper.get_data()
            pages = [Document(page_content=clean_text)]
    elif ext in [".png", ".jpg", ".jpeg"]:
        from google import genai
        from config import Config
        genai_client = genai.Client(api_key=Config.GEMINI_API_KEY)
        # Upload using Files API
        uploaded_file = genai_client.files.upload(file=file_path)
        response = genai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[
                uploaded_file,
                "Describe this image in extreme detail. Extract all text, numbers, chart data, graphs, and summarize the overall context so it can be searched later."
            ]
        )
        text = f"Image Description ({os.path.basename(file_path)}):\n{response.text}"
        pages = [Document(page_content=text)]
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    # Split text into chunks
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50
    )

    docs = splitter.split_documents(pages)

    # Create tenant collection
    collection = client.get_or_create_collection(name=tenant)

    # Store embeddings
    filename = os.path.basename(file_path)
    for i, doc in enumerate(docs):

        chunk_text = f"Source Document: {filename}\n\n{doc.page_content}"
        embedding = model.encode(chunk_text).tolist()

        collection.upsert(
            documents=[chunk_text],
            embeddings=[embedding],
            metadatas=[{"source": filename}],
            ids=[f"{tenant}_{filename}_{i}"]
        )

    # Return full text for dynamic summarization
    full_text = "\n".join([doc.page_content for doc in pages])
    return full_text


def is_summarization_query(question):
    q = question.lower().strip()
    patterns = [
        "summarize", "summary", "summarise", "overview", "key points", "main points", 
        "key takeaways", "keytakeaways", "what is this about", "about this document", 
        "explain this document", "brief of this", "gist", "what does this document say",
        "describe this file", "summarize the uploaded file", "summarize the file",
        "core findings", "key findings", "main takeaways", "highlights", "tldr", "tl;dr"
    ]
    return any(p in q for p in patterns)

def get_latest_tenant_file(tenant, collection=None):
    # Try directory listing first
    tenant_folder = f"uploads/{tenant}"
    if os.path.exists(tenant_folder):
        try:
            files = [f for f in os.listdir(tenant_folder) if os.path.isfile(os.path.join(tenant_folder, f))]
            if files:
                files.sort(key=lambda x: os.path.getmtime(os.path.join(tenant_folder, x)), reverse=True)
                return files[0]
        except Exception:
            pass
            
    # Try ChromaDB collection query as fallback
    if collection:
        try:
            results = collection.get(include=["metadatas"])
            if results and "metadatas" in results and results["metadatas"]:
                sources = list(set([m["source"] for m in results["metadatas"] if m and "source" in m]))
                if sources:
                    return sources[0]
        except Exception:
            pass
    return None

def retrieve_context(question, tenant, current_filename=None):
    try:
        # Get tenant collection
        collection = client.get_collection(name=tenant)

        # Check if the query is a document-level query (e.g., summary, key points)
        if is_summarization_query(question):
            # Resolve target filename
            target_file = current_filename
            
            # If not explicitly focused, try to extract file name from question or use latest upload
            if not target_file:
                # 1. Try matching with uploaded filenames
                tenant_folder = f"uploads/{tenant}"
                if os.path.exists(tenant_folder):
                    uploaded_files = [f for f in os.listdir(tenant_folder) if os.path.isfile(os.path.join(tenant_folder, f))]
                    for f in uploaded_files:
                        if f.lower() in question.lower():
                            target_file = f
                            break
                # 2. Fallback to latest uploaded file
                if not target_file:
                    target_file = get_latest_tenant_file(tenant, collection)
            
            if target_file:
                # Fetch all chunks of the target file
                results = collection.get(where={"source": target_file})
                if results and "documents" in results and results["documents"]:
                    # Sort chunks by original order (last number in chunk ID)
                    zipped = list(zip(results["ids"], results["documents"]))
                    def get_chunk_index(item):
                        try:
                            return int(item[0].split("_")[-1])
                        except Exception:
                            return 0
                    zipped.sort(key=get_chunk_index)
                    ordered_docs = [item[1] for item in zipped]
                    
                    # Return all ordered chunks (limit to top 120 chunks to prevent context overflow)
                    return ordered_docs[:120], [target_file]

        # Convert question to embedding for semantic search
        embedding = model.encode(question).tolist()

        # Build query arguments
        query_args = {
            "query_embeddings": [embedding],
            "n_results": 15
        }
        
        # Add metadata filter if a specific file is targeted
        if current_filename:
            query_args["where"] = {"source": current_filename}

        # Search similar chunks
        results = collection.query(**query_args)

        if results and "documents" in results and len(results["documents"]) > 0:
            docs = results["documents"][0]
            metadatas = results["metadatas"][0] if "metadatas" in results and results["metadatas"] else []
            sources = list(set([m["source"] for m in metadatas if m and "source" in m]))
            return docs, sources
        return [], []
    except Exception:
        return [], []