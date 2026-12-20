"""skills/ 폴더의 스킬(SKILL.md)을 자동으로 읽어옵니다.

새 스킬을 추가하려면 skills/<스킬이름>/SKILL.md 형태로 폴더를 넣기만 하면 됩니다.
(Claude Code / Agent Skills 형식 그대로: YAML frontmatter + 본문, 선택적으로 references/ 폴더)

선택 설정 skills/<스킬이름>/skill.json:
  label            화면 표시 이름
  summary          짧은 설명
  system_files     SKILL.md 본문 대신 시스템 프롬프트로 쓸 파일 목록(스킬 폴더 기준 경로).
                   SKILL.md 가 Claude Code 전용 오케스트레이터(스크립트·서브에이전트 호출)일 때 사용.
  reference_files  "참고자료까지 함께 쓰기" 때 붙일 파일 목록. 없으면 references/*.md 전부.
  contract_note    출력 형식 규칙에 덧붙일 스킬 전용 지시
  hooks            전처리/후처리 파이썬 파일(예: hooks.py). preprocess(fields, ctx) -> str,
                   postprocess(before, after, ctx) -> (fields, [notes]) 를 선택적으로 정의.
"""
from __future__ import annotations

import importlib.util
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

SKILLS_DIR = Path(__file__).parent / "skills"

_FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


@dataclass
class Skill:
    id: str
    name: str
    label: str
    description: str
    summary: str
    body: str
    references: dict[str, str] = field(default_factory=dict)
    contract_note: str = ""
    hooks: ModuleType | None = None

    def to_public(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "label": self.label,
            "summary": self.summary,
            "description": self.description,
            "references": sorted(self.references.keys()),
        }

    def system_prompt(self, include_references: bool) -> str:
        text = self.body
        if include_references and self.references:
            parts = [text, "\n\n# 참고 자료 (references)\n"]
            for fname, content in sorted(self.references.items()):
                parts.append(f"\n<reference file=\"{fname}\">\n{content}\n</reference>\n")
            text = "".join(parts)
        return text


def _parse_frontmatter(raw: str) -> tuple[dict, str]:
    m = _FRONTMATTER.match(raw)
    if not m:
        return {}, raw
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        # 단순 key: value 만 사용 (중첩 metadata 는 무시)
        if line and not line.startswith((" ", "\t")) and ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, raw[m.end():]


def _read(d: Path, rel: str) -> str:
    p = (d / rel).resolve()
    if d.resolve() not in p.parents:
        raise ValueError(f"스킬 폴더 밖의 파일은 읽을 수 없습니다: {rel}")
    return p.read_text(encoding="utf-8")


def _load_hooks(d: Path, rel: str) -> ModuleType | None:
    path = d / rel
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location(f"skillhooks_{d.name.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_hook_cache: dict[Path, tuple[float, ModuleType | None]] = {}


def _cached_hooks(d: Path, rel: str) -> ModuleType | None:
    path = d / rel
    mtime = path.stat().st_mtime if path.exists() else 0.0
    cached = _hook_cache.get(path)
    if cached and cached[0] == mtime:
        return cached[1]
    mod = _load_hooks(d, rel)
    _hook_cache[path] = (mtime, mod)
    return mod


def load_skills() -> dict[str, Skill]:
    skills: dict[str, Skill] = {}
    if not SKILLS_DIR.exists():
        return skills
    for d in sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir()):
        skill_md = d / "SKILL.md"
        if not skill_md.exists():
            continue
        meta, body = _parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        extra = {}
        if (d / "skill.json").exists():
            extra = json.loads((d / "skill.json").read_text(encoding="utf-8"))

        if extra.get("system_files"):
            body = "\n\n".join(_read(d, f).strip() for f in extra["system_files"])

        refs: dict[str, str] = {}
        if "reference_files" in extra:
            for rel in extra["reference_files"]:
                refs[Path(rel).name] = _read(d, rel)
        elif (d / "references").exists():
            for f in sorted((d / "references").glob("*.md")):
                refs[f.name] = f.read_text(encoding="utf-8")

        desc = meta.get("description", "")
        skills[d.name] = Skill(
            id=d.name,
            name=meta.get("name", d.name),
            label=extra.get("label", meta.get("name", d.name)),
            description=desc,
            summary=extra.get("summary", desc[:120] + ("…" if len(desc) > 120 else "")),
            body=body.strip(),
            references=refs,
            contract_note=extra.get("contract_note", ""),
            hooks=_cached_hooks(d, extra["hooks"]) if extra.get("hooks") else None,
        )
    return skills
