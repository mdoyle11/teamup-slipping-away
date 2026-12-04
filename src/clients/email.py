import base64
from datetime import datetime
from email.message import EmailMessage
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import pandas as pd
from src.config import Config
from src.utils.logger import logger


class EmailClient:
  """Delivers automated pipeline email reports via the Gmail API."""

  def __init__(self):
    self.sender_email = Config.SENDER_EMAIL
    self.recipient_email = Config.RECIPIENT_EMAIL
    self.bcc_email = getattr(Config, "BCC_EMAIL", "")
    self.client_id = Config.CLIENT_ID
    self.client_secret = Config.CLIENT_SECRET
    self.refresh_token = Config.REFRESH_TOKEN
    self.token_uri = "https://oauth2.googleapis.com/token"
    self.scopes = ["https://www.googleapis.com/auth/gmail.send"]

  def _get_gmail_service(self):
    """Builds and authenticates the Gmail API service using a refresh token."""
    creds = Credentials(
        token=None,  # Will be automatically populated upon refresh
        refresh_token=self.refresh_token,
        token_uri=self.token_uri,
        client_id=self.client_id,
        client_secret=self.client_secret,
        scopes=self.scopes,
    )
    # Explicitly refresh to get a valid short-lived access token
    creds.refresh(Request())
    return build("gmail", "v1", credentials=creds)

  @staticmethod
  def _parse_recipients(raw_value: str | None) -> list[str]:
    """Parses a comma-separated email string into a clean list of addresses."""
    if not raw_value:
      return []
    return [addr.strip() for addr in str(raw_value).split(",") if addr.strip()]

  def send_email(self, df: pd.DataFrame) -> None:
    """Sends an HTML email report with top stats via the Gmail API."""
    if not all([
        self.sender_email,
        self.client_id,
        self.client_secret,
        self.refresh_token,
    ]):
      logger.warning(
          "Gmail API OAuth credentials not configured. Skipping email report."
      )
      return

    recipients = self._parse_recipients(self.recipient_email)
    bcc_recipients = self._parse_recipients(self.bcc_email)

    if not recipients:
      logger.warning("No recipient email configured. Skipping email report.")
      return

    today_str = datetime.now().strftime("%b %d, %Y")
    logger.info(
        f"Preparing pipeline report email for {recipients}"
        + (f" (BCC: {bcc_recipients})" if bcc_recipients else "")
        + "..."
    )

    # Construct the standard EmailMessage just like before
    msg = EmailMessage()
    msg["Subject"] = f"Slipping Away Summary — {today_str}"
    msg["From"] = self.sender_email
    msg["To"] = ", ".join(recipients)
    if bcc_recipients:
      msg["Bcc"] = ", ".join(bcc_recipients)

    df_html = df.to_html(index=False, border=0, classes="styled-table")

    html_content = f"""
        <html>
          <head>
            <style>
              .styled-table {{
                border-collapse: collapse;
                width: 100%;
                font-family: Arial, sans-serif;
                font-size: 13px;
                border: 1px solid #cccccc;
              }}
              .styled-table th, .styled-table td {{
                padding: 10px 12px;
                border: 1px solid #cccccc;
                text-align: left;
              }}
              .styled-table th {{
                background-color: #f4f6f8;
                color: #333333;
                font-weight: bold;
                text-align: left;
              }}
              .styled-table tr:nth-child(even) {{
                background-color: #f9f9f9;
              }}
            </style>
          </head>
          <body style="font-family: Arial, sans-serif; color: #333333;">
            <h2>Customers Slipping Away ({today_str})</h2>
            <p><strong>{len(df)} customers are slipping away.</strong></p>
            <br>
            {df_html}
            <br>
          </body>
        </html>
        """
    msg.add_alternative(html_content, subtype="html")

    try:
      service = self._get_gmail_service()

      # Gmail API requires the raw MIME message to be base64url encoded
      raw_message = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
      body = {"raw": raw_message}

      # 'me' refers to the authenticated user owning the refresh token
      sent_message = (
          service.users().messages().send(userId="me", body=body).execute()
      )

      logger.info(
          f"Email report successfully sent to {recipients}"
          + (f" (BCC: {bcc_recipients})" if bcc_recipients else "")
          + f"! (Message ID: {sent_message.get('id')})"
      )
    except HttpError as error:
      logger.error(
          f"Gmail API HTTP error while sending email: {error}", exc_info=True
      )
    except Exception as e:
      logger.error(f"Failed to send report email: {e}", exc_info=True)