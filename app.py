from flask import Flask
from config import Config
from auth import auth_bp
from chat import chat_bp
from admin import admin_bp
from database import init_db

app = Flask(__name__)

app.config.from_object(Config)

# Initialize database
init_db()

# Register blueprints
app.register_blueprint(auth_bp)
app.register_blueprint(chat_bp)
app.register_blueprint(admin_bp)

if __name__ == "__main__":
    app.run(debug=True)