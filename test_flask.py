import sys, os
sys.path.append(os.getcwd())

from flask import Flask, session
from chat import chat_bp

app = Flask(__name__)
app.secret_key = 'hackathon_secret_key'
app.register_blueprint(chat_bp)

with app.test_client() as c:
    with c.session_transaction() as sess:
        sess['tenant'] = 'mount'
        sess['user'] = 'shiva'
    
    response = c.post('/ask', data={'question': 'summarie'})
    print(f"Status Code: {response.status_code}")
    print(f"Response Data: {response.data.decode('utf-8')}")
