from google import genai

"""
this lists all the available models for your key
use that model in the env

"""
client = genai.Client(api_key="YOUR_GOOGLE_API_KEY")

for m in client.models.list():
    print(m.name)