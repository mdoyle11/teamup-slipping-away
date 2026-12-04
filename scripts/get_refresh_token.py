from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://" + "www.googleapis.com" + "/auth/gmail.send"]

flow = InstalledAppFlow.from_client_secrets_file(
    'secrets/test_creds.json',
    scopes=SCOPES,
    redirect_uri='http://localhost'
)

auth_url, _ = flow.authorization_url(access_type='offline', prompt='consent')
print("Send this URL to the Workspace user:\n", auth_url)

code = input("\nPaste the authorization code here: ").strip()

flow.fetch_token(code=code)
creds = flow.credentials

print("\n--- SAVE THESE FOR CLOUD RUN ---")
print("CLIENT_ID:", creds.client_id)
print("CLIENT_SECRET:", creds.client_secret)
print("REFRESH_TOKEN:", creds.refresh_token)
