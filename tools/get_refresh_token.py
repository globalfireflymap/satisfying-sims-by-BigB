"""One-time helper: obtain a YouTube OAuth refresh token for GitHub Secrets.

Usage (on your own computer, not in Actions):
    pip install google-auth-oauthlib
    python tools/get_refresh_token.py client_secret.json

A browser window opens; sign in with the Google account that OWNS the channel
(pick the brand-account channel if you use one). The script prints the three
values to store as repository secrets.

IMPORTANT: in Google Cloud Console -> OAuth consent screen, set Publishing status
to "In production". Refresh tokens issued while the app is in "Testing" expire
after 7 days, which would silently break your daily uploads.
"""
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

if len(sys.argv) != 2:
    sys.exit(__doc__)

flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
cfg = json.load(open(sys.argv[1]))
inst = cfg.get("installed") or cfg.get("web")
print("\nAdd these as GitHub repository secrets (Settings -> Secrets and variables -> Actions):\n")
print("YT_CLIENT_ID     =", inst["client_id"])
print("YT_CLIENT_SECRET =", inst["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)
