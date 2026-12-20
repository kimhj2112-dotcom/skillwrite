"""Google Drive 'writebetter' 폴더에 결과를 저장합니다.

준비물: Google Cloud 콘솔에서 만든 OAuth 클라이언트(데스크톱 앱) JSON 을
프로젝트 폴더에 credentials.json 으로 저장. 처음 연결할 때 브라우저가 열려 로그인/허용하면
token.json 이 생기고 이후로는 자동 로그인됩니다.
"""
from __future__ import annotations

import io
import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

BASE = Path(__file__).parent
CREDENTIALS_FILE = BASE / os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
TOKEN_FILE = BASE / "token.json"
FOLDER_NAME = os.getenv("DRIVE_FOLDER_NAME", "writebetter")

# 기본: 이 앱이 만든 파일/폴더에만 접근(drive.file).
# 이미 직접 만들어 둔 writebetter 폴더를 쓰고 싶다면 .env 에 GOOGLE_DRIVE_FULL_ACCESS=1
SCOPES = (["https://www.googleapis.com/auth/drive"]
          if os.getenv("GOOGLE_DRIVE_FULL_ACCESS") == "1"
          else ["https://www.googleapis.com/auth/drive.file"])

FOLDER_MIME = "application/vnd.google-apps.folder"
GDOC_MIME = "application/vnd.google-apps.document"


def _load_creds() -> Credentials | None:
    if not TOKEN_FILE.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if creds.valid:
        return creds
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
            return creds
        except Exception:
            return None
    return None


def status() -> dict:
    return {
        "has_credentials_file": CREDENTIALS_FILE.exists(),
        "connected": _load_creds() is not None,
        "folder": FOLDER_NAME,
    }


def connect() -> None:
    """로컬 브라우저로 OAuth 동의 화면을 띄워 토큰을 발급받습니다(이 PC에서 실행할 때)."""
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            f"{CREDENTIALS_FILE.name} 파일이 없습니다. README 의 'Google Drive 연결' 절차를 따라 주세요.")
    flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
    try:
        # 로그인 창을 닫아 버려도 서버가 영원히 기다리지 않도록 3분 제한
        creds = flow.run_local_server(port=0, prompt="consent", timeout_seconds=180)
    except Exception as e:  # 시간 초과, 창 닫기, 권한 거부
        raise TimeoutError("구글 로그인이 3분 안에 끝나지 않았거나 취소되었습니다. 다시 눌러 주세요.") from e
    TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")


def _service():
    creds = _load_creds()
    if creds is None:
        raise PermissionError("Google Drive 가 연결되지 않았습니다. 먼저 'Drive 연결'을 눌러 주세요.")
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def _folder_id(svc) -> str:
    q = (f"name = '{FOLDER_NAME}' and mimeType = '{FOLDER_MIME}' "
         "and 'root' in parents and trashed = false")
    found = svc.files().list(q=q, fields="files(id)", pageSize=1).execute().get("files", [])
    if found:
        return found[0]["id"]
    folder = svc.files().create(
        body={"name": FOLDER_NAME, "mimeType": FOLDER_MIME}, fields="id").execute()
    return folder["id"]


def save(filename: str, content: str, fmt: str = "gdoc") -> dict:
    """fmt: gdoc(구글 문서) | txt | md"""
    svc = _service()
    parent = _folder_id(svc)
    body = {"name": filename, "parents": [parent]}
    if fmt == "gdoc":
        body["mimeType"] = GDOC_MIME
        upload_mime = "text/plain"
    elif fmt == "md":
        body["name"] += ".md"
        upload_mime = "text/markdown"
    else:
        body["name"] += ".txt"
        upload_mime = "text/plain"
    media = MediaIoBaseUpload(io.BytesIO(content.encode("utf-8")), mimetype=upload_mime)
    f = svc.files().create(body=body, media_body=media, fields="id,name,webViewLink").execute()
    return {"id": f["id"], "name": f["name"], "link": f.get("webViewLink")}
