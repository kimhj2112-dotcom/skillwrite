"""WriteBetter: 스킬 기반 글 다듬기 웹 서버 (Flask)

실행:  python app.py   →  http://127.0.0.1:5000
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

load_dotenv(Path(__file__).parent / ".env")

import drive  # noqa: E402  (.env 로드 후 import)
import refiner  # noqa: E402
from skill_loader import load_skills  # noqa: E402

BASE = Path(__file__).parent
app = Flask(__name__, static_folder="static", static_url_path="/static")


def content_types() -> list[dict]:
    return json.loads((BASE / "content_types.json").read_text(encoding="utf-8"))["types"]


def err(msg: str, code: int = 400):
    return jsonify({"error": msg}), code


@app.errorhandler(Exception)
def handle_unexpected(e):
    # /api/* 에서 난 예외는 HTML 오류 페이지 대신 JSON 으로 돌려줘 화면에 원인이 보이게 합니다.
    if not request.path.startswith("/api/"):
        return e if isinstance(e, HTTPException) else ("서버 오류", 500)
    if isinstance(e, HTTPException):
        return err(e.description or e.name, e.code or 500)
    app.logger.exception("처리하지 못한 오류")
    return err(f"서버 내부 오류: {type(e).__name__}: {e}", 500)


def _text(v) -> str:
    return v.strip() if isinstance(v, str) else ""


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/api/config")
def config():
    # 스킬과 글 유형은 매 요청마다 다시 읽으므로, 폴더/JSON 을 추가하면 새로고침만으로 반영됩니다.
    return jsonify({
        "skills": [s.to_public() for s in load_skills().values()],
        "types": content_types(),
        "model": refiner.MODEL,
        "drive": drive.status(),
    })


@app.post("/api/refine")
def refine():
    data = request.get_json(force=True, silent=True) or {}
    types = {t["id"]: t for t in content_types()}
    type_def = types.get(data.get("type"))
    if not type_def:
        return err("알 수 없는 글 유형입니다.")

    all_skills = load_skills()
    skill_ids = data.get("skills") or []
    missing = [s for s in skill_ids if s not in all_skills]
    if missing:
        return err(f"설치되지 않은 스킬: {', '.join(missing)}")
    if not skill_ids:
        return err("적용할 스킬을 하나 이상 선택해 주세요.")

    raw_fields = data.get("fields") if isinstance(data.get("fields"), dict) else {}
    refine_keys = [f["key"] for f in type_def["fields"] if f.get("refine")]
    fields = {k: _text(raw_fields.get(k)) for k in refine_keys if _text(raw_fields.get(k))}
    for f in type_def["fields"]:
        if f.get("required") and not _text(raw_fields.get(f["key"])):
            return err(f"'{f['label']}' 칸을 입력해 주세요.")
    if not fields:
        return err("다듬을 내용이 없습니다.")

    try:
        result = refiner.run_pipeline(
            [all_skills[s] for s in skill_ids], type_def, fields,
            tone=_text(data.get("tone")) or "keep", extra=_text(data.get("extra")),
            include_references=bool(data.get("include_references")),
        )
    except anthropic.AuthenticationError:
        return err("Claude API 키가 올바르지 않습니다. .env 의 ANTHROPIC_API_KEY 를 확인해 주세요.", 500)
    except anthropic.RateLimitError:
        return err("요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.", 429)
    except anthropic.APIStatusError as e:
        return err(f"Claude API 오류 ({e.status_code}): {e.message}", 502)
    except anthropic.APIConnectionError:
        return err("Claude API 에 연결할 수 없습니다. 네트워크를 확인해 주세요.", 502)
    except RuntimeError as e:
        return err(str(e), 422)
    return jsonify(result)


@app.get("/api/drive/status")
def drive_status():
    return jsonify(drive.status())


@app.post("/api/drive/connect")
def drive_connect():
    try:
        drive.connect()  # 이 PC 의 브라우저에 구글 로그인 창이 뜹니다
    except FileNotFoundError as e:
        return err(str(e))
    except TimeoutError as e:
        return err(str(e), 408)
    except Exception as e:  # 사용자가 권한을 거부하는 등
        return err(f"연결 실패: {e}", 500)
    return jsonify(drive.status())


def _safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', " ", s).strip()[:80] or "제목 없음"


@app.post("/api/save")
def save():
    data = request.get_json(force=True, silent=True) or {}
    content = _text(data.get("content"))
    if not content.strip():
        return err("저장할 내용이 없습니다.")
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    name = f"[{_safe_name(_text(data.get('type_label')) or '글')}] {_safe_name(_text(data.get('title')))}_{stamp}"
    try:
        info = drive.save(name, content + "\n", _text(data.get("format")) or "gdoc")
    except PermissionError as e:
        return err(str(e), 401)
    except Exception as e:
        return err(f"Drive 저장 실패: {e}", 500)
    return jsonify(info)


# ───────── 왼쪽 검색 창: 이 주소를 화면 안(iframe)에 띄울 수 있는지 ─────────
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")


def _blocks_framing(headers) -> bool:
    xfo = (headers.get("X-Frame-Options") or "").strip().lower()
    if xfo in ("deny", "sameorigin") or xfo.startswith("allow-from"):
        return True
    for csp in headers.get_all("Content-Security-Policy") or []:
        for directive in csp.split(";"):
            parts = directive.strip().lower().split()
            if parts and parts[0] == "frame-ancestors":
                return "*" not in parts[1:]  # 이 사이트(127.0.0.1)가 목록에 있을 리 없음
    return False


@app.get("/api/frame-check")
def frame_check():
    url = request.args.get("url", "")
    if not re.match(r"^https?://", url, re.I):
        return jsonify({"embeddable": False})
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept-Language": "ko"})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:  # 리다이렉트를 따라간 최종 응답 기준
            headers = r.headers
    except urllib.error.HTTPError as e:
        headers = e.headers
    except Exception:
        return jsonify({"embeddable": True, "unknown": True})  # 확인 실패 시 일단 시도
    return jsonify({"embeddable": not _blocks_framing(headers)})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key.startswith("sk-ant-") or key == "sk-ant-...":
        print("\n  [경고] ANTHROPIC_API_KEY 가 설정되지 않았습니다. .env 파일을 확인하세요.")
    else:
        print(f"\n  API 키 확인됨 ({key[:10]}…{key[-4:]})")
    print(f"  WriteBetter → http://127.0.0.1:{port}\n")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
