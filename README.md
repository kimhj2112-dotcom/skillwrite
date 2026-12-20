# WriteBetter: 스킬 기반 한국어 글 다듬기 사이트

가사, 블로그 글, 유튜브 대본, 쇼츠 대본을 Claude와 한국어 글쓰기 스킬로 다듬습니다.
결과는 화면에서 직접 고친 뒤 **Google Drive의 `writebetter` 폴더**에 저장합니다.

| 스킬 | 하는 일 | 출처 |
|---|---|---|
| **humanize-korean** (Humanize KR) | 10개 카테고리 86개 AI 티 패턴과 어휘 사전으로 정밀 윤문합니다. 사실·수치·인용은 그대로 둡니다. | [epoko77-ai/im-not-ai](https://github.com/epoko77-ai/im-not-ai) v2.4.8 (MIT, `skills/humanize-korean/LICENSE`) |
| **humanizer** | 번역투, 쉼표 과다, 뻔한 AI 어휘 같은 AI 말투를 교정합니다. | [daleseo/korean-skills](https://github.com/daleseo/korean-skills) (MIT, `skills/LICENSE-korean-skills`) |
| **style-guide** | 어조, 용어, 숫자·날짜 형식을 하나로 통일합니다. | 위와 같음 |

### humanize-korean 이 웹에서 동작하는 방식
원본 `SKILL.md`는 Claude Code에서 스크립트와 서브에이전트를 여러 번 부르는 오케스트레이터입니다.
웹에서는 원작자가 만든 **단일 호출 경로**를 씁니다.
- 시스템 프롬프트: `references/roles/monolith.md`와 `references/quick-rules.md`
- **전처리**: `scripts/lexical_layer.py`로 원문에서 어색한 낱말을 찾아 `[어휘 점검]` 목록을 함께 보냅니다.
- **후처리**: 윤문이 원문에 없던 어색한 낱말을 새로 만들면 그 문장만 원문으로 되돌립니다.
- 결과 요약의 첫 줄에 자가 채점 등급(A~D)이 나옵니다.

원본 저장소 업데이트: `C:\Users\T470\im-not-ai`에서 `./update.sh --copy --force`를 실행하면 Claude Code에 설치된 스킬이 갱신됩니다.
사이트에도 반영하려면 `~/.claude/skills/humanize-korean` 폴더 내용을 `skills/humanize-korean`에 덮어씁니다.
이때 `skill.json`, `hooks.py`, `LICENSE`는 남겨 두세요.

## 구조

```
app.py              Flask 서버 (API + 정적 파일)
refiner.py          선택한 스킬을 순서대로 적용하는 Claude 파이프라인
skill_loader.py     skills/ 폴더 자동 인식
drive.py            Google Drive 저장 (OAuth)
content_types.json  글 유형별 입력 폼과 다듬기 지침
skills/             설치된 스킬 (SKILL.md + references/)
static/             index.html, style.css, app.js
```

## 실행하기

**`start.bat`을 더블클릭하면 끝입니다.**

1. 처음 실행하면 가상환경(`.venv`)을 만들고 필요한 패키지를 설치합니다. 1~3분 걸리고, 처음 한 번만 합니다.
2. API 키가 없으면 메모장이 열립니다. 키를 넣고 저장한 뒤 메모장을 닫으세요(아래 참고).
3. 서버가 켜지면 브라우저에서 http://127.0.0.1:5000 이 자동으로 열립니다.
4. 검은 창을 닫거나 `Ctrl+C`를 누르면 서버가 꺼집니다.

## Claude API 키 넣는 법

1. https://console.anthropic.com 에 가입하거나 로그인합니다.
2. **Settings → Billing**에서 결제 수단을 등록하고 크레딧을 충전합니다. 크레딧이 없으면 키가 있어도 오류가 납니다.
3. **Settings → API Keys → Create Key**에서 이름(예: writebetter)을 정하고 키를 만듭니다.
4. `sk-ant-api03-...`로 시작하는 키를 **바로 복사**합니다. 이 화면을 닫으면 다시 볼 수 없습니다.
5. 프로젝트 폴더의 `.env` 파일을 메모장으로 엽니다. 없으면 `start.bat`이 만들어 줍니다.
   다음 줄의 `sk-ant-...` 부분을 복사한 키로 바꿉니다.
   ```
   ANTHROPIC_API_KEY=sk-ant-api03-여기에복사한키전체
   ```
   - `=` 앞뒤에 공백을 넣지 마세요. 따옴표도 넣지 않습니다.
   - 키 전체가 줄바꿈 없이 한 줄에 있어야 합니다.
6. 저장(Ctrl+S)하고 `start.bat`을 다시 실행합니다. 창에 `API 키 확인됨 (sk-ant-api03…abcd)`가 나오면 성공입니다.

| 증상 | 해결 |
|---|---|
| "Claude API 키가 올바르지 않습니다" | 키를 다시 복사해 넣으세요. 콘솔에서 지운 키는 쓸 수 없습니다. |
| "credit balance is too low" 같은 400 오류 | Billing에서 크레딧을 충전하세요. |
| "요청이 너무 많습니다" | 잠시 후 다시 시도하세요(사용량 한도). |

`.env`는 `.gitignore`에 들어 있어서 git에 올라가지 않습니다. 이 파일은 남에게 공유하지 마세요.

`.env`의 다른 설정:
- `CLAUDE_MODEL`: 사용할 모델. 기본값은 `claude-opus-5-5`이고, 더 싸고 빠르게 쓰려면 `claude-sonnet-5-5`로 바꿉니다.
- `CLAUDE_EFFORT`: 생각하는 깊이(`low`, `medium`, `high`). 높을수록 꼼꼼하지만 느리고 비쌉니다.
- `PORT`: 서버 포트(기본 5000).

수동으로 실행하려면 `python start.py`를 쓰거나, 패키지를 직접 설치한 뒤 `python app.py`를 실행합니다.

## Google Drive 연결 (처음 한 번)

1. [Google Cloud 콘솔](https://console.cloud.google.com/)에서 프로젝트를 만들고 **Google Drive API**를 "사용"으로 설정합니다.
2. **API 및 서비스 → OAuth 동의 화면**을 설정합니다. 유형은 외부로 두고, 테스트 사용자에 본인 구글 계정을 추가합니다.
3. **사용자 인증 정보 → 사용자 인증 정보 만들기 → OAuth 클라이언트 ID**에서 유형을 **데스크톱 앱**으로 고릅니다.
4. 받은 JSON 파일을 이 폴더에 `credentials.json`이라는 이름으로 저장합니다.
5. 사이트 3단계에서 **Google Drive 연결**을 누르면 브라우저에 구글 로그인 창이 뜹니다. 허용하면 `token.json`이 생기고, 그 뒤로는 자동으로 연결됩니다.

기본 권한(`drive.file`)으로는 이 앱이 만든 파일과 폴더에만 접근할 수 있습니다. 그래서 내 드라이브 최상위에
`writebetter` 폴더를 앱이 직접 만들어 씁니다. **이미 손으로 만들어 둔 `writebetter` 폴더에 저장하려면**
`.env`에 `GOOGLE_DRIVE_FULL_ACCESS=1`을 넣고 `token.json`을 지운 뒤 다시 연결하세요.

## 스킬 추가하기

`skills/` 아래에 Agent Skills 형식의 폴더를 넣고 브라우저를 새로고침하면 스킬 목록에 바로 나타납니다.

```
skills/
  my-skill/
    SKILL.md          # --- name / description --- frontmatter + 지침 본문
    references/*.md   # (선택) "참고자료까지 함께 쓰기"를 켜면 같이 전달
    skill.json        # (선택) 아래 설정
    hooks.py          # (선택) 전처리·후처리 파이썬 코드
```

`skill.json`에서 쓸 수 있는 설정:

| 키 | 설명 |
|---|---|
| `label`, `summary` | 화면에 보일 이름과 짧은 설명 |
| `system_files` | `SKILL.md` 대신 시스템 프롬프트로 쓸 파일 목록. Claude Code 전용 오케스트레이터 스킬에 사용합니다. |
| `reference_files` | "참고자료까지 함께 쓰기"를 켰을 때 붙일 파일 목록. 없으면 `references/*.md` 전부를 붙입니다. |
| `contract_note` | 이 스킬에만 적용할 출력 규칙 |
| `hooks` | `preprocess(fields, ctx) -> str`(요청에 덧붙일 글), `postprocess(before, after, ctx) -> (fields, notes)`를 정의한 파이썬 파일 |

`hooks.py`는 서버에서 그대로 실행되는 코드입니다. 믿을 수 있는 출처의 스킬에만 넣으세요.

예를 들어 같은 저장소의 맞춤법 검사 스킬은 `npx skills add daleseo/korean-skills@grammar-checker`로
받거나, 저장소에서 `skills/grammar-checker` 폴더를 복사해 오면 됩니다.

## 글 유형(폼) 추가하기

`content_types.json`의 `types` 배열에 항목을 추가하면 새 폼이 생깁니다.

- `fields`: 입력 칸 목록. `refine: true`인 칸만 스킬로 다듬습니다.
- `guide`: 이 유형에서 지켜야 할 규칙 (예: 가사의 음절 수 유지)
- `default_skills`: 이 유형을 고르면 자동으로 체크되는 스킬

## 사이트 동작 과정

### 0. 서버 켜기 (`start.bat` → `start.py` → `app.py`)
1. `start.py`가 가상환경(`.venv`)과 패키지를 확인하고, `requirements.txt`가 바뀌었으면 다시 설치합니다.
2. `.env`에서 `ANTHROPIC_API_KEY`를 찾습니다. 없으면 메모장을 열어 입력을 받습니다.
3. `.env`의 `PORT`(기본 5000)가 비어 있는지 확인합니다.
   - WriteBetter가 이미 그 포트에서 돌고 있으면 새로 켜지 않고 켜져 있는 서버를 엽니다.
     **코드를 고친 뒤에는 켜져 있던 서버 창을 먼저 닫아야** 바뀐 내용이 반영됩니다.
   - 다른 프로그램이 쓰고 있으면 `PORT`를 바꾸라고 안내하고 멈춥니다.
4. `app.py`(Flask)가 `http://127.0.0.1:포트`에서 시작합니다. `/api/config`가 응답하면 브라우저가 자동으로 열립니다.

### 1. 화면 불러오기
1. 브라우저가 `index.html`, `style.css`, `app.js`를 받습니다.
2. `app.js`가 `GET /api/config`를 부릅니다. 서버는 요청마다 `skills/` 폴더와 `content_types.json`을 새로 읽어서
   스킬 목록, 글 유형(폼), 모델 이름, Drive 연결 상태를 돌려줍니다. 그래서 스킬이나 유형을 추가하면 새로고침만 하면 됩니다.
3. 브라우저에 저장된 초안(localStorage)이 있으면 마지막에 쓰던 글 유형과 입력 내용, 스킬 선택, 어조를 되살립니다.
   초안은 **글 유형마다 따로** 저장되므로 탭을 바꿔도 다른 유형에 쓰던 글이 지워지지 않습니다.

### 2. 글 입력과 스킬 고르기 (01단계)
1. 위쪽 탭에서 글 유형(가사, 블로그, 유튜브, 쇼츠, 일반)을 고르면 그 유형의 입력 칸이 그려지고 기본 스킬이 체크됩니다.
2. 오른쪽에서 스킬을 켜고 끄거나 ▲▼로 순서를 바꿉니다. 켜진 스킬 앞의 번호가 적용 순서입니다.
3. 어조, 추가 요청, "참고자료까지 함께 쓰기"를 정합니다. 입력할 때마다 초안이 자동 저장됩니다.

### 3. 다듬기 (`POST /api/refine`)
**다듬기 시작**을 누르면 브라우저가 글 유형, 입력 칸, 스킬 순서, 어조, 추가 요청을 서버로 보냅니다.

1. **검사**: 알 수 없는 유형, 설치되지 않은 스킬, 비어 있는 필수 칸이 있으면 바로 오류를 돌려줍니다.
2. **다듬을 칸 고르기**: `refine: true`인 칸 중 내용이 있는 것만 보냅니다. 곡 제목처럼 `refine: false`인 칸은 그대로 둡니다.
3. **스킬을 순서대로 적용** (`refiner.py`). 스킬마다 Claude를 한 번씩 부르고, 앞 스킬의 결과를 다음 스킬이 받습니다.
   - (있으면) 스킬의 `hooks.py` 전처리를 실행합니다. humanize-korean은 여기서 어색한 낱말 목록(`[어휘 점검]`)을 만듭니다.
   - **시스템 프롬프트** = 스킬 지침(`SKILL.md` 본문 또는 `skill.json`의 `system_files`)
     \+ (선택) 참고자료 \+ 이 사이트의 출력 규칙. 스킬 지침은 매번 같으므로 프롬프트 캐시를 씁니다.
   - **사용자 메시지** = 글 유형 지침 \+ 어조 \+ 추가 요청 \+ 어휘 점검 \+ `<field name="...">`로 나눈 원문.
   - Claude(`.env`의 `CLAUDE_MODEL`, `CLAUDE_EFFORT`)가 `<field>` 형식의 결과와 `<notes>` 변경 요약을 돌려줍니다.
     모델이 요청을 거절하면 서버 쪽 대체 모델(fallback)이 이어서 처리합니다.
   - 응답에서 칸별 결과를 꺼냅니다. 모델이 빠뜨린 칸은 이전 단계의 값을 그대로 씁니다.
   - (있으면) `hooks.py` 후처리를 실행합니다. humanize-korean은 윤문이 원문에 없던 어색한 낱말을 새로 만든 문장을 원문으로 되돌립니다.
4. 마지막 결과와 단계별 변경 요약을 브라우저로 돌려줍니다.
5. 오류가 나면 원인을 한국어 메시지로 돌려줍니다(API 키 오류, 사용량 한도, 크레딧 부족 같은 API 오류, 네트워크 오류,
   그 밖의 서버 오류). 메시지는 **다듬기 시작** 버튼 아래에 나옵니다.

### 4. 결과 고치기 (02단계)
1. 칸마다 다듬은 글이 나오고 바로 고칠 수 있습니다. **원문 나란히 보기**를 켜면 원문과 비교할 수 있습니다.
2. 오른쪽 **무엇이 바뀌었나**에 스킬별 변경 요약이 나옵니다. humanize-korean은 첫 줄에 자가 채점 등급(A~D)이 나옵니다.
3. **수정한 글에 스킬 다시 적용**을 누르면 지금 화면의 글을 원문으로 삼아 3번 과정을 한 번 더 거칩니다.
4. **복사**, **.txt 내려받기**로 바로 가져갈 수도 있습니다.

### 5. Google Drive에 저장 (03단계)
1. 처음 한 번 **Google Drive 연결**을 누르면 이 PC의 브라우저에 구글 로그인 창이 뜹니다(`POST /api/drive/connect`).
   허용하면 `token.json`이 생기고 그 뒤로는 자동으로 연결됩니다. 3분 안에 로그인하지 않으면 연결을 취소하고 다시 누르라고 안내합니다.
2. **writebetter 폴더에 저장**을 누르면(`POST /api/save`) 제목, 각 칸의 내용을 한 문서로 묶어
   내 드라이브의 `writebetter` 폴더(없으면 새로 만듦)에 `[유형] 제목_날짜-시각` 이름으로 올립니다.
   형식은 Google 문서, .txt, .md 중에서 고릅니다. 저장되면 문서 링크가 나옵니다.

### 왼쪽 검색 창
- 구글, 네이버, 표준국어대사전, 네이버 국어사전, 위키백과에서 낱말이나 표현을 찾아볼 수 있습니다. 주소를 직접 넣어도 됩니다.
- 표준국어대사전, 네이버 첫 화면, 유튜브처럼 다른 사이트 안에 표시되는 것을 막아 둔 곳이 있습니다. 서버가 먼저
  `GET /api/frame-check`로 확인하고, 막힌 사이트는 오류 화면 대신 **새 창에서 열기** 버튼을 보여 줍니다.
- 가운데 막대를 끌어 너비를 바꾸고, 위쪽 **검색 창 숨기기**로 접을 수 있습니다. 설정은 브라우저에 저장됩니다.
