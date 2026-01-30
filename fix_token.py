import requests

# ISI DENGAN DATA KAMU
client_id = '198506'
client_secret = '5fe710e47fcb3ee5a82d324c0601bc617d11674b'
auth_code = '03556188d1addece0c7c80d7ef04e9ef883e5078'

url = "https://www.strava.com/oauth/token"
payload = {
    'client_id': client_id,
    'client_secret': client_secret,
    'code': auth_code,
    'grant_type': 'authorization_code'
}

response = requests.post(url, data=payload)
print(response.json())