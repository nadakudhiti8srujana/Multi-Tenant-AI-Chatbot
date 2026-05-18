from flask import Blueprint, render_template, request, session, jsonify
from werkzeug.utils import secure_filename
from google import genai
import os
import sqlite3

from config import Config
from rag import process_file, retrieve_context

chat_bp = Blueprint("chat", __name__)

# Gemini Client
client = genai.Client(api_key=Config.GEMINI_API_KEY)


import uuid

def get_recent_sessions(tenant):
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    # Get the latest message for each session to act as the title
    c.execute('''
        SELECT session_id, question 
        FROM chat_logs 
        WHERE tenant=? AND session_id IS NOT NULL
        GROUP BY session_id 
        HAVING id = MIN(id) 
        ORDER BY MAX(id) DESC 
        LIMIT 10
    ''', (tenant,))
    sessions = c.fetchall()
    
    # Also get legacy messages without session_id as individual chats for backwards compatibility
    c.execute("SELECT id, question FROM chat_logs WHERE tenant=? AND session_id IS NULL ORDER BY id DESC LIMIT 5", (tenant,))
    legacy = c.fetchall()
    
    conn.close()
    
    # Format: list of dicts with id/session_id and title
    history = [{"session_id": s[0], "title": s[1]} for s in sessions]
    for leg in legacy:
        history.append({"session_id": f"legacy_{leg[0]}", "title": leg[1]})
        
    return history

def get_chat_history(tenant, session_id):
    if not session_id:
        return []
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    if session_id.startswith("legacy_"):
        real_id = session_id.split("_")[1]
        c.execute("SELECT question, answer FROM chat_logs WHERE tenant=? AND id=?", (tenant, real_id))
    else:
        c.execute("SELECT question, answer FROM chat_logs WHERE tenant=? AND session_id=? ORDER BY id ASC", (tenant, session_id))
    logs = c.fetchall()
    conn.close()
    return logs

def get_shared_chat_history(session_id):
    if not session_id:
        return []
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT question, answer, tenant FROM chat_logs WHERE session_id=? ORDER BY id ASC", (session_id,))
    logs = c.fetchall()
    conn.close()
    return logs

def save_chat_log(tenant, session_id, question, answer):
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("INSERT INTO chat_logs (tenant, session_id, question, answer) VALUES (?, ?, ?, ?)", (tenant, session_id, question, answer))
    conn.commit()
    conn.close()


@chat_bp.route("/dashboard")
def dashboard():
    if "user" not in session:
        return render_template("login.html")
        
    if session["user"] == "admin":
        return redirect("/admin")

    tenant = session["tenant"]
    recent_sessions = get_recent_sessions(tenant)

    return render_template(
        "dashboard.html",
        username=session["user"],
        tenant=tenant,
        recent_sessions=recent_sessions
    )

@chat_bp.route("/get_chat/<session_id>")
def get_chat(session_id):
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
        
    tenant = session["tenant"]
    logs = get_chat_history(tenant, session_id)
    return jsonify({"logs": logs})

@chat_bp.route("/share/<session_id>")
def share_chat(session_id):
    logs = get_shared_chat_history(session_id)
    if not logs:
        return "Chat not found or is private.", 404
        
    # The tenant name is from the first message
    tenant_name = logs[0][2] if logs else "Enterprise AI"
    return render_template("share.html", logs=logs, tenant=tenant_name)

@chat_bp.route("/upload", methods=["POST"])
def upload():
    try:
        if "user" not in session:
            return jsonify({"error": "Unauthorized"}), 401
            
        if "document" not in request.files:
            return jsonify({"error": "No document uploaded"}), 400
            
        file = request.files["document"]
        if file.filename == "":
            return jsonify({"error": "No file selected"}), 400
            
        tenant = session["tenant"]
        tenant_folder = f"uploads/{tenant}"
        os.makedirs(tenant_folder, exist_ok=True)
        filename = secure_filename(file.filename)
        path = os.path.join(tenant_folder, filename)
        # Save file
        file.save(path)

        # Process file into vector DB and get extracted text
        full_text = process_file(path, tenant)
        
        # Generate professional summary using Gemini
        summary = generate_doc_summary(filename, full_text)

        return jsonify({
            "message": "Document uploaded and processed successfully!",
            "summary": summary,
            "filename": filename
        })
    except Exception as e:
        import traceback
        print("=== UPLOAD ERROR TRACEBACK ===")
        traceback.print_exc()
        print("==============================")
        return jsonify({"error": str(e)}), 500

def generate_doc_summary(filename, text):
    if not text:
        return "The document has been successfully processed and indexed, but no readable text content could be extracted for summarization."
        
    # Limit text to first 12000 chars to avoid token limits
    sample = text[:12000]
    prompt = f"""
    You are an expert enterprise document intelligence assistant. Provide a highly professional, beautiful, and concise summary of this uploaded document.
    Document Name: {filename}
    
    INSTRUCTIONS:
    1. Summarize in exactly 3-4 structured bullet points.
    2. Identify the main topic, core findings/key-takeaways, and general context.
    3. Make it look extremely clean, premium, and easy to read.
    4. If the document is in a regional language (like Telugu, Hindi, Tamil, etc.), provide the summary in English, but add a one-line translation/gist at the end.
    
    Document Content:
    {sample}
    """
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        return response.text
    except Exception as e:
        # Robust Offline Summary Fallback!
        lines = [line.strip() for line in text.split("\n") if len(line.strip()) > 35]
        summary_bullets = []
        for line in lines[:3]: # Extract first 3 long descriptive lines
            summary_bullets.append(f"• **Key Operational Domain**: {line[:180]}...")
        if summary_bullets:
            return f"**[Offline RAG Summary]**\nHere is a quick structured summary extracted directly from **{filename}**:\n\n" + "\n\n".join(summary_bullets)
        return "Document has been successfully indexed and is ready for queries, but a direct summary could not be generated at this time."

@chat_bp.route("/get_documents", methods=["GET"])
def get_documents():
    if "user" not in session: return jsonify({"error": "Unauthorized"}), 401
    tenant = session["tenant"]
    tenant_folder = f"uploads/{tenant}"
    docs = []
    if os.path.exists(tenant_folder):
        for f in os.listdir(tenant_folder):
            path = os.path.join(tenant_folder, f)
            if os.path.isfile(path):
                docs.append({
                    "name": f,
                    "size": os.path.getsize(path)
                })
    return jsonify({"documents": docs})


@chat_bp.route("/ask", methods=["POST"])
def ask():

    question = request.form["question"]
    session_id = request.form.get("session_id", "")
    current_filename = request.form.get("filename", "")
    tenant = session["tenant"]
    
    if not session_id:
        session_id = uuid.uuid4().hex

    # Retrieve relevant chunks gracefully
    try:
        docs, sources = retrieve_context(question, tenant, current_filename if current_filename else None)
        context = "\n".join(docs)
    except Exception:
        docs = []
        sources = []
        context = ""

    # Fetch history for NLP context within this session
    history_logs = get_chat_history(tenant, session_id)
    history_text = ""
    for q, a in history_logs:
        history_text += f"User: {q}\nAI: {a}\n\n"

    prompt = f'''
    You are an advanced Enterprise AI Assistant for a private knowledge base.
    
    CRITICAL INSTRUCTIONS:
    1. STRICT RAG GROUNDING: You MUST ONLY use the information provided in the "DOCUMENT CONTEXT" below to answer the user's question. DO NOT use your pre-trained knowledge. DO NOT hallucinate facts.
    2. MISSING INFO: If the answer is NOT found in the "Document Context", you must reply exactly with: "I could not find this information in your uploaded documents." Do not try to guess.
    3. MULTILINGUAL: If the user speaks in Telugu, Hindi, Tamil, or English, reply in THAT EXACT SAME LANGUAGE.
    4. MEMORY: Use the "Conversation History" to understand the flow.
    5. GREETINGS: If the user says "hi" or "hello", greet them normally, but for any factual question, rely ONLY on the context.
    
    --- CONVERSATION HISTORY ---
    {history_text}

    --- DOCUMENT CONTEXT (EXTRACTED FROM UPLOADS) ---
    {context}

    --- USER'S QUESTION ---
    {question}
    
    Answer thoroughly and professionally:
    '''

    # Gemini response with robust offline RAG fallback
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        answer = response.text
    except Exception as e:
        # Offline Fallback Engine: Parse retrieved local RAG database chunks directly!
        if docs:
            # We have matching chunks in ChromaDB! Let's format them beautifully as the answer!
            summary_points = []
            for doc in docs[:3]:  # Top 3 matching chunks
                clean_doc = " ".join(doc.strip().split())
                if len(clean_doc) > 120:
                    summary_points.append(f"• {clean_doc[:250]}...")
                else:
                    summary_points.append(f"• {clean_doc}")
            
            answer = f"**[Enterprise Offline RAG Mode]**\n\nHere are the most relevant findings extracted directly from your uploaded database matching **'{question}'**:\n\n" + "\n\n".join(summary_points)
        else:
            answer = "I could not find this information in your uploaded documents. Please make sure the document is uploaded and indexed properly."

    # Save to history
    save_chat_log(tenant, session_id, question, answer)

    return jsonify({
        "answer": answer,
        "sources": sources,
        "session_id": session_id
    })

@chat_bp.route("/rename_chat", methods=["POST"])
def rename_chat():
    if "user" not in session: return jsonify({"error": "Unauthorized"}), 401
    new_title = request.form["title"]
    session_id = request.form["session_id"]
    tenant = session["tenant"]
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    if str(session_id).startswith("legacy_"):
        real_id = session_id.split("_")[1]
        c.execute("UPDATE chat_logs SET question=? WHERE tenant=? AND id=?", (new_title, tenant, real_id))
    else:
        c.execute("UPDATE chat_logs SET question=? WHERE tenant=? AND session_id=? AND id=(SELECT MIN(id) FROM chat_logs WHERE session_id=?)", (new_title, tenant, session_id, session_id))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

@chat_bp.route("/delete_chat", methods=["POST"])
def delete_chat():
    if "user" not in session: return jsonify({"error": "Unauthorized"}), 401
    session_id = request.form["session_id"]
    tenant = session["tenant"]
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    if str(session_id).startswith("legacy_"):
        real_id = session_id.split("_")[1]
        c.execute("DELETE FROM chat_logs WHERE tenant=? AND id=?", (tenant, real_id))
    else:
        c.execute("DELETE FROM chat_logs WHERE tenant=? AND session_id=?", (tenant, session_id))
    conn.commit()
    conn.close()
    return jsonify({"success": True})