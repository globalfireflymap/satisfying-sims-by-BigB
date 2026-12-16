"""YouTube Data API upload with scheduled publishing (status.publishAt).

Auth uses a long-lived OAuth refresh token stored in GitHub Secrets:
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
Get the refresh token once with tools/get_refresh_token.py.
"""
from __future__ import annotations

import os
import random
import time

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def _service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(path: str, meta: dict, publish_at_iso: str | None, cfg: dict, log=print) -> dict:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    yt = _service()
    status = {
        "privacyStatus": "private" if publish_at_iso else cfg.get("privacy_if_immediate", "public"),
        "selfDeclaredMadeForKids": bool(cfg.get("made_for_kids", False)),
        "containsSyntheticMedia": bool(cfg.get("contains_synthetic_media", False)),
    }
    if publish_at_iso:
        status["publishAt"] = publish_at_iso  # video goes public automatically at this instant
    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta.get("tags", []),
            "categoryId": str(cfg.get("category_id", "24")),
            "defaultLanguage": cfg.get("default_language", "en"),
            "defaultAudioLanguage": cfg.get("default_language", "en"),
        },
        "status": status,
    }
    media = MediaFileUpload(path, mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    response, attempt = None, 0
    while response is None:
        try:
            st, response = req.next_chunk()
            if st:
                log(f"    upload {int(st.progress() * 100)}%")
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and attempt < 6:
                attempt += 1
                time.sleep(min(60, 2 ** attempt + random.random()))
                continue
            raise
        except (ConnectionError, TimeoutError, OSError):
            if attempt >= 6:
                raise
            attempt += 1
            time.sleep(min(60, 2 ** attempt + random.random()))
    vid = response["id"]
    out_status = response.get("status", {})
    if publish_at_iso and not out_status.get("publishAt"):
        log("    WARNING: publishAt missing in the API response. Check this video in YouTube Studio. If it shows "
            "as locked/private, your API project needs the YouTube API compliance audit (see README, section 'Gotchas').")
    return {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}" if cfg.get("format", "short") == "short"
            else f"https://youtu.be/{vid}", "privacy": out_status.get("privacyStatus"), "publish_at": out_status.get("publishAt")}
