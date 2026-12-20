"""WriteBetter 용 humanize-korean 훅 (원작자 스크립트 scripts/lexical_layer.py 를 그대로 사용).

- preprocess : 원문에서 어색한 낱말을 찾아 [어휘 점검] 블록을 만들어 윤문 요청에 붙인다.
- postprocess: 윤문이 원문에 없던 '바꿈 우선' 낱말을 새로 만들면 그 문장만 원문으로 되돌린다.
둘 다 실패해도 윤문을 막지 않는다(graceful degrade).
"""
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).parent / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

# WriteBetter 글 유형 → lexicon 장르 키 (그 외는 '일반')
_GENRE = {"general": None, "blog": None, "youtube": None, "shorts": None, "lyrics": None}


def preprocess(fields: dict[str, str], ctx: dict) -> str:
    try:
        import lexical_layer as lx
        text = "\n\n".join(fields.values())
        return lx.hint_block_for(text, _GENRE.get(ctx.get("type_id")))
    except Exception:
        return ""


def postprocess(before: dict[str, str], after: dict[str, str], ctx: dict) -> tuple[dict[str, str], list[str]]:
    notes: list[str] = []
    try:
        import lexical_layer as lx
    except Exception:
        return after, notes
    out = dict(after)
    for key, new in after.items():
        old = before.get(key, "")
        if not old or not new:
            continue
        try:
            fixed, restored, _skipped = lx.restore(old, new)
        except Exception:
            continue
        if restored:
            out[key] = fixed
            words = sorted({w for r in restored for w in r["headwords"]})
            notes.append(f"어휘 복원: 윤문이 새로 만든 어색한 낱말({', '.join(words)}) 때문에 "
                         f"{len(restored)}개 문장을 원문으로 되돌림")
    return out, notes
