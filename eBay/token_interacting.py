import base64
import requests

CLIENT_ID = ""
CLIENT_SECRET = ""

credentials = f"{CLIENT_ID}:{CLIENT_SECRET}"
encoded_credentials = base64.b64encode(credentials.encode()).decode()

headers = {
    "Content-Type": "application/x-www-form-urlencoded",
    "Authorization": f"Basic {encoded_credentials}"
}

data = {
    "grant_type": "client_credentials",
    "scope": "https://api.ebay.com/oauth/api_scope"
}

url = "https://api.ebay.com/identity/v1/oauth2/token"

def update_token():
    response = requests.post(url, headers=headers, data=data)
    if response.status_code == 200:
        token = response.json()["access_token"]
        write_token(token)
        print("✅ Access Token updated")
        return token
    else:
        print("❌ Ошибка:", response.status_code, response.text)

def get_token(): 
    try:
        with open('eBay/resources/token.txt', 'r') as file:
            return file.read()
    except FileNotFoundError:
        return None

def write_token(token): 
    with open('eBay/resources/token.txt', 'w') as file:
        file.write(token)
