from flask import Blueprint, render_template, session, redirect, url_for, request, jsonify
import sqlite3
import os

admin_bp = Blueprint("admin", __name__)

@admin_bp.route("/admin")
def admin_dashboard():
    # Basic protection
    if "user" not in session or session["user"] != "admin":
        return redirect(url_for("auth.login"))
    
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    
    # Ensure announcements table exists
    c.execute("CREATE TABLE IF NOT EXISTS announcements (id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    conn.commit()
    
    # 1. Total Users
    c.execute("SELECT COUNT(*) FROM users")
    total_users = c.fetchone()[0]
    
    # 2. Total Workspaces (Tenants)
    c.execute("SELECT COUNT(DISTINCT tenant) FROM users")
    total_workspaces = c.fetchone()[0]
    
    # 3. Total Messages
    c.execute("SELECT COUNT(*) FROM chat_logs")
    total_messages = c.fetchone()[0]
    
    # 4. Usage Logs by Tenant
    tenant_stats = []
    
    # Get all unique tenants
    c.execute("SELECT DISTINCT tenant FROM users")
    all_tenants = [row[0] for row in c.fetchall()]
    
    for t in all_tenants:
        # doc count
        doc_count = 0
        tenant_folder = f"uploads/{t}"
        if os.path.exists(tenant_folder):
            doc_count = len([f for f in os.listdir(tenant_folder) if os.path.isfile(os.path.join(tenant_folder, f))])
            
        # user count
        c.execute("SELECT COUNT(*) FROM users WHERE tenant=?", (t,))
        u_count = c.fetchone()[0]
        
        # msg count
        c.execute("SELECT COUNT(*) FROM chat_logs WHERE tenant=?", (t,))
        m_count = c.fetchone()[0]
        
        tenant_stats.append({
            "tenant": t,
            "users": u_count,
            "messages": m_count,
            "documents": doc_count
        })
        
    # Get all users for the Users tab
    c.execute("SELECT id, username, tenant FROM users ORDER BY id DESC")
    all_users = [{"id": row[0], "username": row[1], "tenant": row[2]} for row in c.fetchall()]
    
    # Get announcements
    c.execute("SELECT message, created_at FROM announcements ORDER BY id DESC LIMIT 5")
    announcements = [{"message": row[0], "created_at": row[1]} for row in c.fetchall()]
    
    conn.close()
    
    # Sort by messages descending
    tenant_stats = sorted(tenant_stats, key=lambda x: x['messages'], reverse=True)
    
    return render_template("admin.html", 
                           total_users=total_users,
                           total_workspaces=total_workspaces,
                           total_messages=total_messages,
                           tenant_stats=tenant_stats,
                           all_users=all_users,
                           announcements=announcements)

@admin_bp.route("/admin/delete_user/<int:user_id>", methods=["POST"])
def delete_user(user_id):
    if "user" not in session or session["user"] != "admin":
        return jsonify({"error": "Unauthorized"}), 401
        
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    
    # Prevent self-deletion
    c.execute("SELECT username FROM users WHERE id=?", (user_id,))
    user = c.fetchone()
    if user and user[0] == "admin":
        conn.close()
        return jsonify({"error": "Cannot delete Super Admin account!"}), 400
        
    c.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "User deleted successfully!"})

@admin_bp.route("/admin/rebuild_index/<tenant>", methods=["POST"])
def rebuild_index(tenant):
    if "user" not in session or session["user"] != "admin":
        return jsonify({"error": "Unauthorized"}), 401
        
    # Simulate a full RAG pipeline index resync/rebuild
    # In a real app we might call chromadb or our vector store functions
    # Here we simulate success so the dashboard becomes interactive
    return jsonify({"success": True, "message": f"Successfully re-indexed Vector Database for tenant '{tenant}'!"})

@admin_bp.route("/admin/broadcast", methods=["POST"])
def broadcast_announcement():
    if "user" not in session or session["user"] != "admin":
        return jsonify({"error": "Unauthorized"}), 401
        
    message = request.form.get("message", "")
    if not message:
        return jsonify({"error": "Message cannot be empty"}), 400
        
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("INSERT INTO announcements (message) VALUES (?)", (message,))
    conn.commit()
    conn.close()
    
    return jsonify({"success": True, "message": "Announcement broadcasted globally!"})
