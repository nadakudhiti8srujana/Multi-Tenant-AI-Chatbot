import sqlite3
import os

conn = sqlite3.connect("database.db")
c = conn.cursor()

# Check if admin exists
c.execute("SELECT * FROM users WHERE username='admin'")
user = c.fetchone()

if not user:
    c.execute("INSERT INTO users(username, password, tenant) VALUES('admin', 'admin', 'admin_workspace')")
    conn.commit()
    print("Admin created. Username: admin, Password: admin")
else:
    # Update password to admin just in case
    c.execute("UPDATE users SET password='admin' WHERE username='admin'")
    conn.commit()
    print("Admin password reset. Username: admin, Password: admin")

conn.close()
os.makedirs("uploads/admin_workspace", exist_ok=True)
