from cryptography.fernet import Fernet
import os
from dotenv import load_dotenv
from elasticsearch import Elasticsearch
import base64
import jwt
import datetime
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import re
import random
import string
from fastapi import HTTPException
from constants import SAARTHI_REGISTRATION_EMAIL_CONSTANTS
import sib_api_v3_sdk
import json

load_dotenv()

encryption_key = os.getenv("USER_PASS_ENCRYPTION_KEY")
mysql_db_user = os.getenv("MYSQL_DB_USER")
mysql_db_pass = os.getenv("MYSQL_DB_PASS")
mysql_db_name = os.getenv("MYSQL_DB_NAME")
mysql_db_host = os.getenv("MYSQL_DB_HOST")
jwt_secret = os.getenv("SAARTHI_GPT_JWT_SECRET")
es_host = os.getenv("ELASTIC_SEARCH_HOST")
email_api_key = os.getenv("EMAIL_API_KEY")

es_user = os.getenv("ELASTICSEARCH_USER")
es_password = os.getenv("ELASTICSEARCH_PASSWORD")
es = Elasticsearch(es_host, basic_auth=(es_user, es_password))


def is_valid_email(email):
    regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    return re.match(regex, email) is not None


def generate_auto_password(name, length=12):
    clean_name = "".join(name.split())
    all_characters = string.ascii_letters + string.digits + string.punctuation
    random_part = "".join(
        random.choice(all_characters) for _ in range(length - len(clean_name))
    )

    password = clean_name + random_part
    password_list = list(password)
    random.shuffle(password_list)

    return "".join(password_list)


def does_user_exists(email):
    try:
        query = {"query": {"term": {"email": email}}}
        result = es.search(index="users", body=query)
        does_entry_exists = result["hits"]["total"]["value"] > 0

        return does_entry_exists
    except Exception as e:
        return str(e)


def encrypt_token(string):
    f = Fernet(encryption_key)
    encoded_string = string.encode("utf-8")
    token = f.encrypt(encoded_string)
    return token


def decrypt_token(token, string):
    try:
        f = Fernet(encryption_key)
        if isinstance(token, str):
            token = token.encode("utf-8")
        decrypted_token = f.decrypt(token)
        decrypted_string = decrypted_token.decode("utf-8")
        return decrypted_string == string
    except Exception as e:
        print(f"Error: {e}")
        return False


def send_registration_email(user_details):

    configuration = sib_api_v3_sdk.Configuration()
    configuration.api_key["api-key"] = email_api_key

    api_instance = sib_api_v3_sdk.TransactionalEmailsApi(
        sib_api_v3_sdk.ApiClient(configuration)
    )
    subject = SAARTHI_REGISTRATION_EMAIL_CONSTANTS["subject"]

    subject = subject.replace("<name>", user_details["name"])

    html_content = SAARTHI_REGISTRATION_EMAIL_CONSTANTS["body"]

    now = datetime.now()
    now_ist = now.astimezone(ZoneInfo("Asia/Kolkata"))

    html_content = (
        html_content.replace("<name>", user_details["name"])
        .replace("<email>", user_details["email"])
        .replace("<category>", user_details["category"])
        .replace("<reason_to_apply>", user_details["reason_to_apply"])
        .replace("<time>", now_ist.strftime("%d/%m/%Y: %H:%M"))
    )

    sender = {"email": SAARTHI_REGISTRATION_EMAIL_CONSTANTS["sender_email"]}

    recievers = SAARTHI_REGISTRATION_EMAIL_CONSTANTS["receiver_email"]

    arr = recievers.split(",")
    to = []

    for email in arr:
        to.append({"email": email})

    headers = {"Some-Custom-Name": "unique-id-1234"}
    send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
        to=to,
        headers=headers,
        html_content=html_content,
        sender=sender,
        subject=subject,
    )

    api_response = api_instance.send_transac_email(send_smtp_email)


def generate_token(user_email):
    payload = {
        "user_email": user_email,
        "exp": datetime.utcnow() + timedelta(hours=720),
    }

    encoded_jwt = jwt.encode(payload, jwt_secret, algorithm="HS256")
    return encoded_jwt


def signup_user(item):
    email = item.email
    password = item.password
    name = item.name
    category = item.category

    response = {}
    try:
        query = {"query": {"term": {"email": email}}}

        result = es.search(index="users", body=query)
        does_entry_exists = result["hits"]["total"]["value"] > 0

        if does_entry_exists:
            response = {"data": "User already exists", "code": 400}
        else:
            encrypted_password = encrypt_token(password)
            doc = {
                "email": email,
                "password": base64.b64encode(encrypted_password).decode("utf-8"),
                "name": name,
                "category": category,
                "is_active": False,
                "created_at": datetime.now(),
                "updated_at": datetime.now(),
            }
            es.index(index="users", body=doc)
            response = {"data": "Success registered user", "code": 200}

        return response
    except Exception as e:
        errorMessage = f"Error while signing up user: {e}"
        return errorMessage


def add_user_to_saarthi(item):
    email = item.email
    name = item.name
    category = item.category
    reason_to_apply = item.reason_to_apply

    if not email or not name or not category:
        raise HTTPException(status_code=400, detail="Fields cannot be empty")

    is_valid = is_valid_email(email)
    if is_valid:
        query = {"query": {"term": {"email": email}}}

        result = es.search(index="users", body=query)
        does_entry_exists = result["hits"]["total"]["value"] > 0

        if does_entry_exists:
            raise HTTPException(status_code=400, detail="User already exists")

        else:
            password = generate_auto_password(name.split(" ")[0])
            encrypted_password = encrypt_token(password)
            doc = {
                "email": email,
                "password": base64.b64encode(encrypted_password).decode("utf-8"),
                "name": name,
                "category": category,
                "is_active": False,
                "reason_to_apply": reason_to_apply,
                "user_type": "SAARTHI",
                "created_at": datetime.now(),
                "updated_at": datetime.now(),
            }
            es.index(index="users", body=doc)
            send_registration_email(doc)
            return {"data": "Successfully Registered User", "code": 200}
    else:
        raise HTTPException(status_code=400, detail="Invalid email address")


def get_user_tab_access(user_email):

    response = {}
    try:
        query = {"query": {"term": {"email": user_email}}}

        result = es.search(index="data_dashboard_tab_access", body=query)
        does_entry_exists = result["hits"]["total"]["value"] > 0

        if does_entry_exists:
            user_details = result["hits"]["hits"][0]["_source"]
            response = {
                "code": 200,
                "data": {
                    "is_admin": user_details["is_admin"],
                    "tab_access": json.loads(user_details["tab_access"]),
                },
            }

        else:
            response = {"code": 400, "data": "User Not Found"}

        return response
    except Exception as e:
        return {"code": 500, "data": str(e)}


def check_user_active(email):
    query = {
        "query": {
            "bool": {
                "must": [
                    {"term": {"email": email}},
                    {"match": {"user_type": 'DASHBOARD'}},
                ]
            }
        }
    }

    result = es.search(index="users", body=query)
    user = result["hits"]["hits"][0]["_source"]
    return user['is_active']


def fetch_users():
    try:
        es.indices.refresh(index="users")
        result = es.search(index="users", size=1000)
        data = result["hits"]["hits"]
        users = []
        if len(data) > 0:
            for user in data:
                source = user["_source"]
                del source['password']  # Remove password from the response
                users.append({
                    **source,
                    "_id": user["_id"],
                })

        return {"code": 200, "data": users }

    except Exception as e:
        return {"code": 500, "data": str(e)}
    

def fetch_users_tab_access():
    try:
        es.indices.refresh(index="data_dashboard_tab_access")
        result = es.search(index="data_dashboard_tab_access", size=100)
        data = result["hits"]["hits"]
        users = []
        if len(data) > 0:
            for user in data:
                source = user["_source"]
                is_active = check_user_active(source["email"])
                users.append(
                    {
                        "email": source["email"],
                        "tab_access": json.loads(source["tab_access"]),
                        "is_active" : is_active
                    }
                )

        return {"code": 200, "data": users}

    except Exception as e:
        return {"code": 500, "data": str(e)}


def update_tab_access(item):
    email = item.email
    tab_access = item.tab_access

    try:
        query = {"query": {"term": {"email": email}}}
        result = es.search(index="data_dashboard_tab_access", body=query)
        does_entry_exists = result["hits"]["total"]["value"] > 0

        if does_entry_exists:
            doc_id = result["hits"]["hits"][0]["_id"]
            tab_access_temp = result["hits"]["hits"][0]["_source"]["tab_access"]
            updated_tab_access = {**json.loads(tab_access_temp), **tab_access}
            update_body = {
                "doc": {
                    "tab_access": json.dumps(updated_tab_access),
                    "updated_at": datetime.now(),
                }
            }
            es.update(index="data_dashboard_tab_access", id=doc_id, body=update_body)
            return "Success"
        else:
            return "User Not Found"
    except Exception as e:
        return str(e)
    

def give_dashboard_access(item):
    try:
        encrypted_password = encrypt_token(item.password)
        doc = {
            "email": item.email,
            "password": base64.b64encode(encrypted_password).decode("utf-8"),
            "name": item.name,
            "category": "",
            "is_active": True,
            "is_admin": False,
            "io_admin": False,
            "is_screenshot_admin" : False,
            "reason_to_apply": "",
            "user_type": "DASHBOARD",
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
        }
        new_user = es.index(index="users", body=doc)

        doc = {
            "email": item.email,
            "is_admin": False,
            "tab_access": json.dumps({}),
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
        }
        es.index(index="data_dashboard_tab_access", body=doc)
        return {
            "msg" : "Successfully Gave User Access to AI Dashboard",
            "user" : new_user
        }
    except Exception as error:
        return f"Error While Giving User Access to AI Dashboard : {error}"


def login_user(email, user_password, user_type):
    try:
        response = {}
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"term": {"email": email}},
                        {"match": {"user_type": user_type}},
                    ]
                }
            }
        }

        result = es.search(index="users", body=query)
        does_entry_exists = result["hits"]["total"]["value"] > 0

        if not does_entry_exists:
            response["code"] = 400
            response["message"] = "User Not Found"
        else:
            user = result["hits"]["hits"][0]["_source"]
            is_active = user["is_active"]
            user_type = user["user_type"]

            if is_active:
                password = user["password"]
                password = base64.b64decode(password)
                isPasswordCorrect = decrypt_token(token=password, string=user_password)

                if isPasswordCorrect:
                    response["code"] = 200
                    response["message"] = "Logged in successfully"
                    response["data"] = email
                    response["name"] = user['name']
                    response['io_admin'] = user['io_admin']
                    response['is_admin'] = user['is_admin'] if "is_admin" in user else False
                    response['is_screenshot_admin'] = user['is_screenshot_admin']
                    response["jwt_token"] = generate_token(email)
                    response["_id"] = result["hits"]["hits"][0]['_id']
                else:
                    response["code"] = 400
                    response["message"] = "Incorrect Password"
            else:
                response["code"] = 400
                response["message"] = "Not Authorized! Contact Admin."

        return response
    except Exception as e:
        errorMessage = f"Error while logging user in: {e}"
        return errorMessage


def update_user_password(item):
    try:
        email = item.email
        password = item.password

        if not email or not password:
            return {"code": 400, "data": "Email and Password are required!"}

        query = {"query": {"term": {"email": email}}}

        result = es.search(index="users", body=query)
        does_entry_exists = result["hits"]["total"]["value"] > 0

        if does_entry_exists:
            encrypted_password = encrypt_token(password)
            pass_to_save = base64.b64encode(encrypted_password).decode("utf-8")

            doc_id = result["hits"]["hits"][0]["_id"]
            update_body = {"doc": {"password": pass_to_save}}
            es.update(index="users", id=doc_id, body=update_body)
            return {"code": 200, "data": "Password has been updated Successfully"}
        else:
            return {"code": 400, "data": "User does not exists."}
    except Exception as e:
        return {"code": 500, "data": str(e)}


def update_user(item):
    try:
        is_active = item.is_active
        email_id = item.email_id

        query = {
            "query": {
                "bool": {
                    "must": [
                        {"term": {"email": email_id}},
                        {"match": {"user_type": "DASHBOARD"}},
                    ]
                }
            }
        }

        result = es.search(index="users", body=query)
        doc_id = result["hits"]["hits"][0]["_id"]

        update_body = {"doc": {"is_active": is_active}}
        es.update(index="users", id=doc_id, body=update_body)

        return {"code": 200, "data": "Success"}
    except Exception as e:
        return {"code": 500, "data": str(e)}
