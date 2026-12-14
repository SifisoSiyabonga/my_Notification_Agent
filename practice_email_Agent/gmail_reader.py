"""Step 1: Sign in to Gmail and read new emails.

What this teaches:
- OAuth sign-in: the first run opens your browser, you click "Allow",
  and Google gives this app a token. The token is saved to token.json,
  so you only sign in once.
- The Gmail API: search for messages, then fetch each one's details.
"""

import base64
import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Read-only: this app can look at your mail but never send, delete or change it.
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

CREDENTIALS_FILE = "credentials.json"  # downloaded from Google Cloud (see README)
TOKEN_FILE = "token.json"              # created automatically after you sign in


def get_gmail_service():
    """Sign in (or reuse the saved token) and return a Gmail API client."""
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            # Token expired: refresh it silently, no browser needed.
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise FileNotFoundError(
                    "credentials.json not found. Follow the Google Cloud steps in README.md."
                )
            # First run: opens your browser to Google's sign-in page.
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def _header(headers, name):
    for h in headers:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def _plain_text_body(payload):
    """Find the text/plain part of an email (emails are often nested in parts)."""
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    for part in payload.get("parts", []) or []:
        text = _plain_text_body(part)
        if text:
            return text
    return ""


def fetch_new_emails(service, already_seen, max_results=20):
    """Return unread inbox emails from the last day that we haven't processed yet."""
    result = service.users().messages().list(
        userId="me", q="is:unread in:inbox newer_than:1d", maxResults=max_results
    ).execute()

    emails = []
    for ref in result.get("messages", []):
        if ref["id"] in already_seen:
            continue
        msg = service.users().messages().get(userId="me", id=ref["id"], format="full").execute()
        headers = msg["payload"].get("headers", [])
        emails.append({
            "id": msg["id"],
            "from": _header(headers, "From"),
            "subject": _header(headers, "Subject") or "(no subject)",
            "date": _header(headers, "Date"),
            # Fall back to Gmail's short preview if there's no plain-text body.
            "body": _plain_text_body(msg["payload"]) or msg.get("snippet", ""),
        })
    return emails
