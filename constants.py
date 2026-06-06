# Library
from dotenv import load_dotenv
import os

load_dotenv()

# Instialization
sender_email = os.getenv("SENDER_EMAIL")
receiver_email = os.getenv("RECEIVERS_EMAILS")
email_app_pass = os.getenv("EMAIL_APP_PASS")

# Constants
elasticsearch_index_name = "pdf_documents"
elasticsearch_pdf_mapping = {
    "properties": {
        "name": {
            "type": "text",
        },
        "year": {
            "type": "integer",
        },
        "doc_id": {
            "type": "text",
        },
    }
}

SAARTHI_REGISTRATION_EMAIL_CONSTANTS = {
    "sender_email": sender_email,
    "receiver_email": receiver_email,
    "subject": "New Waitlist Submission: <name> Added to Waitlist",
    "body": f"""
        <p>Hi Team <br/>
We have received a new submission for the join waitlist form. Here are the details:</p>
        
            <p><strong>User Name:</strong> <name><br/>
<strong>Email:</strong> <email><br/>
<strong>User Category:</strong> <category><br/>
<strong>Reason:</strong> <reason_to_apply><br/>
<strong>Submission Time:</strong> <time></p>
    

        <p>The user has been successfully added to the waitlist.</p>

        <div>
            <p>Thanks and Regards <br/>
Team Saarthi</p>
        </div>
""",
}
