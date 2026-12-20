"""WriteBetter 서버 시작 스크립트.

start.bat 을 더블클릭하거나  python start.py  로 실행합니다.
1) 가상환경(.venv) 생성 + 패키지 설치 (처음 한 번)
2) .env 의 Claude API 키 확인 (없으면 메모장으로 입력 안내)
3) 서버 실행 + 브라우저 자동 열기
"""
from __future__ import annotations

import os
import re
import json
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

BASE = Path(__file__).resolve().parent
VENV = BASE / ".venv"
VPY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
FLAG = VENV / "installed.flag"
ENV = BASE / ".env"
ENV_EXAMPLE = BASE / ".env.example"
REQ = BASE / "requirements.txt"

KEY_RE = re.compile(r"^ANTHROPIC_API_KEY=(sk-ant-[A-Za-z0-9_\-]{20,})\s*$", re.M)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def say(msg: str = "") -> None:
    print(msg, flush=True)


def step_venv() -> None:
    if not VPY.exists():
        say("[1/3] 가상환경을 만드는 중...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    # requirements.txt 가 바뀌면 다시 설치
    req_stamp = str(REQ.stat().st_mtime)
    if not FLAG.exists() or FLAG.read_text().strip() != req_stamp:
        say("[2/3] 필요한 패키지를 설치하는 중... (처음 한 번, 1~3분)")
        subprocess.check_call([str(VPY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
        subprocess.check_call([str(VPY), "-m", "pip", "install", "-q", "-r", str(REQ)])
        FLAG.write_text(req_stamp)
    else:
        say("[1-2/3] 가상환경과 패키지 확인 완료")


def read_key() -> str | None:
    if not ENV.exists():
        return None
    m = KEY_RE.search(ENV.read_text(encoding="utf-8-sig"))
    return m.group(1) if m else None


def open_editor(path: Path) -> None:
    if os.name == "nt":
        subprocess.call(["notepad.exe", str(path)])  # 메모장을 닫을 때까지 기다림
    else:
        subprocess.call([os.environ.get("EDITOR", "nano"), str(path)])


def step_env() -> None:
    if not ENV.exists():
        shutil.copy(ENV_EXAMPLE, ENV)
        say("\n  .env 파일을 새로 만들었습니다.")
    for attempt in range(2):
        key = read_key()
        if key:
            say(f"[3/3] API 키 확인됨 ({key[:12]}…{key[-4:]})")
            return
        say("\n  ┌───────────────────────────────────────────────────────┐")
        say("  │ Claude API 키가 필요합니다.                             │")
        say("  │ 곧 메모장이 열립니다. 아래 줄을 찾아                    │")
        say("  │   ANTHROPIC_API_KEY=sk-ant-...                          │")
        say("  │ sk-ant-... 부분을 내 키로 바꾸고  저장(Ctrl+S) → 닫기   │")
        say("  └───────────────────────────────────────────────────────┘\n")
        time.sleep(1)
        open_editor(ENV)
    say("\n  [오류] 올바른 API 키를 찾지 못했습니다.")
    say("  - 'ANTHROPIC_API_KEY=' 바로 뒤에 공백·따옴표 없이 붙여 넣었는지 확인하세요.")
    say("  - 키는 https://console.anthropic.com/settings/keys 에서 만들 수 있습니다.")
    sys.exit(1)


def port() -> int:
    if ENV.exists():
        m = re.search(r"^PORT=(\d+)", ENV.read_text(encoding="utf-8-sig"), re.M)
        if m:
            return int(m.group(1))
    return 5000


def port_in_use(p: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", p)) == 0


def is_writebetter(url: str) -> bool:
    try:
        with urllib.request.urlopen(url + "/api/config", timeout=3) as r:
            return "skills" in json.loads(r.read().decode("utf-8"))
    except Exception:
        return False


def open_browser_when_ready(url: str) -> None:
    for _ in range(60):
        try:
            urllib.request.urlopen(url + "/api/config", timeout=2)
            webbrowser.open(url)
            return
        except Exception:
            time.sleep(0.5)


def main() -> None:
    os.chdir(BASE)
    say("\n  ===============================")
    say("    WriteBetter 서버 시작")
    say("  ===============================\n")
    try:
        step_venv()
    except subprocess.CalledProcessError:
        say("\n  [오류] 패키지 설치에 실패했습니다. 인터넷 연결을 확인하고 다시 실행하세요.")
        sys.exit(1)
    step_env()

    p = port()
    url = f"http://127.0.0.1:{p}"
    if port_in_use(p):
        if is_writebetter(url):
            say(f"\n  [안내] WriteBetter 서버가 이미 {url} 에서 실행 중입니다.")
            say("  코드를 고친 뒤라면 먼저 켜져 있는 서버 창을 닫고(Ctrl+C) 다시 실행해야 반영됩니다.")
            say("  지금은 실행 중인 서버를 브라우저로 엽니다.")
            if "--no-browser" not in sys.argv:
                webbrowser.open(url)
        else:
            say(f"\n  [오류] {p}번 포트를 다른 프로그램이 쓰고 있습니다.")
            say("  .env 의 PORT= 값을 다른 숫자(예: 5050)로 바꾸고 다시 실행하세요.")
        sys.exit(1)
    say(f"\n  서버 주소: {url}")
    say("  이 창을 닫거나 Ctrl+C 를 누르면 서버가 꺼집니다.\n")
    if "--no-browser" not in sys.argv:
        threading.Thread(target=open_browser_when_ready, args=(url,), daemon=True).start()
    try:
        subprocess.call([str(VPY), str(BASE / "app.py")])
    except KeyboardInterrupt:
        pass
    say("\n  서버가 종료되었습니다.")


if __name__ == "__main__":
    main()
