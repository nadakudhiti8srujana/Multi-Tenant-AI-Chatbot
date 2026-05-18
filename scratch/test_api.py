import traceback
from config import Config
from google import genai
client = genai.Client(api_key=Config.GEMINI_API_KEY)
try:
    response = client.models.generate_content(model='gemini-2.5-flash', contents='test')
    print('SUCCESS:', response.text)
except Exception as e:
    print('ERROR:')
    traceback.print_exc()
