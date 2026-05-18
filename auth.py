from flask import Blueprint, render_template, request, redirect, session, url_for
import sqlite3
import os

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/")
def home():
    return render_template("index.html")

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        tenant = request.form["tenant"]

        conn = sqlite3.connect("database.db")
        c = conn.cursor()

        # Prevent duplicate users
        c.execute("SELECT * FROM users WHERE username=?", (username,))
        if c.fetchone():
            conn.close()
            return render_template("register.html", error="Username already exists! Please choose another.")

        c.execute(
            "INSERT INTO users(username,password,tenant) VALUES(?,?,?)",
            (username, password, tenant)
        )

        conn.commit()
        conn.close()

        os.makedirs(f"uploads/{tenant}", exist_ok=True)

        return redirect("/login")

    return render_template("register.html")

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("database.db")
        c = conn.cursor()

        c.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        )

        user = c.fetchone()

        conn.close()

        if user:
            session["user"] = username
            session["tenant"] = user[3]
            
            if username == "admin":
                return redirect("/admin")

            return redirect("/dashboard")

    return render_template("login.html")

@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@auth_bp.route("/google-login")
def google_login():
    # Mock Google OAuth Login for demonstration
    session["user"] = "Google User"
    session["tenant"] = "google_workspace"
    
    # Create the workspace folder
    os.makedirs(f"uploads/google_workspace", exist_ok=True)
    
    # Add to DB
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=?", ("Google User",))
    if not c.fetchone():
        c.execute("INSERT INTO users(username,password,tenant) VALUES(?,?,?)", ("Google User", "mock", "google_workspace"))
        conn.commit()
    conn.close()
    
    return redirect("/dashboard")
