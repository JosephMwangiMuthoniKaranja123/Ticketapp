
import os
import base64
from datetime import datetime

import requests


# Daraja sandbox settings
BASE_URL = "https://sandbox.safaricom.co.ke"

CONSUMER_KEY = os.environ.get("MPESA_CONSUMER_KEY")
CONSUMER_SECRET = os.environ.get("MPESA_CONSUMER_SECRET")
SHORTCODE = os.environ.get("MPESA_SHORTCODE")
PASSKEY = os.environ.get("MPESA_PASSKEY")
CALLBACK_URL = os.environ.get("MPESA_CALLBACK_URL")

def access_token():
    if not CONSUMER_KEY or not CONSUMER_SECRET:
        raise ValueError("MPESA API CREDENTIALS ARE MISSING")
    url=f"{BASE_URL}/oauth/v1/generate?grant_type=client_credentials"
    response=requests.get(
        url=url,
        auth=(CONSUMER_KEY,CONSUMER_SECRET),
        timeout=30
    )
    response.raise_for_status()
    return response.json()["access_token"]
def lipa_na_mpesa_password():
    timestamp=datetime.now().strftime("%Y%m%d%H%M%S")
    password_string=SHORTCODE + PASSKEY + timestamp
    password=base64.b64encode(password_string.encode()).decode("utf-8")
    return timestamp,password

def stk_push_request(phonenumber,amount,order_id):
    if not all([SHORTCODE,PASSKEY,CALLBACK_URL]):
        raise ValueError("MPESA CONFIGURATION INCOMPLETE")
    url = f"{BASE_URL}/mpesa/stkpush/v1/processrequest"
    access_token=access_token()
    timestamp,password=lipa_na_mpesa_password()

    headers={
        "Authorization":f"Bearer {access_token}",
         "Content-Type": "application/json",
    }
    payload = {
        "BusinessShortCode": SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": amount,
        "PartyA": phonenumber,
        "PartyB": SHORTCODE,
        "PhoneNumber": phonenumber,
        "CallBackURL": CALLBACK_URL,
        "AccountReference": f"ORDER-{order_id}",
        "TransactionDesc": f"Payment for order {order_id}",
    }

    response=requests.post(
        url=url,
        json=payload,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()
    return response.json()