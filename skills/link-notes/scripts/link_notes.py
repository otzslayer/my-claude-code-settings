#!/usr/bin/env -S uv run --no-project --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""볼트 노트의 frontmatter에만 up, related, tags를 기록하고 태그를 정리하는 도구.

본문은 절대 바꾸지 않는다. 기록 전에 본문이 바이트 단위로 같은지 확인하고,
mtime도 되돌려서 Obsidian의 최근 수정 순서가 흐트러지지 않게 한다.
"""

import argparse
import json
import math
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

VAULT = Path("/Users/jayhan/Vault")
LOG_DIR = Path("/Users/jayhan/Vault-backups/link-notes")
ALIASES = Path.home() / ".claude/tag-note-assets/tag-aliases.json"
MAPS = "5. Maps/"
SKIP = ("9. Templates/", "TaskNotes/", "4. Archive/Leetcode/", "_mdbase/")
# 태그 정리는 연결 대상이 아닌 Leetcode도 포함한다
TAG_SKIP = ("9. Templates/", "TaskNotes/", "_mdbase/")
# TaskNotes 플러그인이 할 일을 구분하는 태그
TASK_TAG = "task"
BOOKS = "armarium/"
# 모든 책 노트의 up에 들어가는 중심 노트
BOOK_MAP = MAPS + "책.md"
MAX_UP, MAX_RELATED, MAX_TAGS = 2, 5, 5
# 글자로 시작하고 YAML이 다른 값으로 읽지 않는 태그만 따옴표 없이 쓴다
PLAIN_TAG = re.compile(
    r"(?!(?:true|false|null|yes|no|on|off|y|n)\Z)[^\W\d_][\w/.+-]*", re.I
)


# (파일, 이전 원문, 새 원문, 바꾼 속성)
type Change = tuple[Path, str, str, list[str]]


class LinkError(ValueError):
    """기록하면 안 되는 제안."""


@dataclass(frozen=True)
class Note:
    path: str
    front: str | None
    body: str

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[-1][:-3]

    def values(self, key: str) -> list[str] | None:
        """속성 값을 목록으로 돌려준다. 속성이 없으면 None."""
        if self.front is None:
            return None
        lines = self.front.split("\n")
        span = key_span(lines, key)
        if span is None:
            return None
        first = lines[span[0]].split(":", 1)[1].strip()
        if first.startswith("[") and not first.startswith("[["):
            first = first.strip("[]")
            raw = first.split(",")
        else:
            raw = [first]
        raw += [
            line.strip()[2:]
            for line in lines[span[0] + 1 : span[1]]
            if line.strip().startswith("- ")
        ]
        return [v for v in (r.strip().strip("\"'") for r in raw) if v]


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def key_span(lines: list[str], key: str) -> tuple[int, int] | None:
    for i, line in enumerate(lines):
        if re.match(rf"{re.escape(key)}\s*:", line):
            end = i + 1
            while end < len(lines) and re.match(r"(\s+\S|- )", lines[end]):
                end += 1
            return i, end
    return None


def split_front(text: str) -> tuple[str | None, str]:
    """(frontmatter 안쪽, 닫는 구분선 뒤 본문)으로 나눈다."""
    match = re.match(r"---\n(?:(.*?)\n)?---[ \t]*(?=\n|\Z)", text, re.S)
    if not match:
        return None, text
    return match.group(1) or "", text[match.end() :]


def set_list(front: str, key: str, items: list[str], quote: bool) -> str:
    def show(item: str) -> str:
        if not quote and PLAIN_TAG.fullmatch(item):
            return item
        escaped = item.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'

    block = [f"{key}:", *(f"  - {show(i)}" for i in items)]
    if not items:
        block = [f"{key}: []"]
    lines = front.split("\n") if front else []
    span = key_span(lines, key)
    if span is None:
        return "\n".join([*lines, *block])
    return "\n".join([*lines[: span[0]], *block, *lines[span[1] :]])


def render(text: str, fields: dict[str, list[str]]) -> str:
    front, body = split_front(text)
    new = front or ""
    for key, items in fields.items():
        new = set_list(new, key, items, quote=key != "tags")
    # frontmatter가 없던 노트는 원문 전체가 그대로 본문이 되도록 줄바꿈을 더한다
    result = f"---\n{new}\n---" + (body if front is not None else "\n" + text)
    kept = split_front(result)[1]
    if kept != (body if front is not None else "\n" + text):
        raise LinkError("본문이 바뀐다")
    return result


def load(vault: Path) -> dict[str, Note]:
    notes: dict[str, Note] = {}
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for file in files:
            if not file.endswith(".md"):
                continue
            full = Path(root) / file
            path = nfc(str(full.relative_to(vault)))
            text = full.read_bytes().decode("utf-8", "replace")
            notes[path] = Note(path, *split_front(text))
    return notes


def link_target(link: str) -> str:
    return re.sub(r"^\[\[|\]\]$", "", link).split("|")[0].split("#")[0].strip()


class Index:
    def __init__(self, notes: dict[str, Note]) -> None:
        self.notes = notes
        self.by_name: dict[str, list[str]] = defaultdict(list)
        for path, note in notes.items():
            self.by_name[note.name.lower()].append(path)

    def resolve(self, target: str) -> str:
        target = nfc(link_target(target))
        for path in (target, target + ".md"):
            if path in self.notes:
                return path
        found = self.by_name.get(target.lower(), [])
        if len(found) == 1:
            return found[0]
        reason = "이름이 같은 노트가 여럿" if found else "대상이 없음"
        raise LinkError(f"{reason}: {target}")

    def link(self, path: str) -> str:
        name = self.notes[path].name
        if len(self.by_name[name.lower()]) == 1:
            return f"[[{name}]]"
        return f"[[{path[:-3]}|{name}]]"


def is_scope(note: Note) -> bool:
    return not note.path.startswith((*SKIP, MAPS))


def is_book(path: str) -> bool:
    return path.startswith(BOOKS)


def content(note: Note) -> str:
    """노트의 내용. 책 노트는 본문이 비어 있어 소개글과 목차를 대신 쓴다."""
    if not is_book(note.path):
        return note.body
    blocks = re.findall(
        r"^(?:description|toc):(.*?)(?=^\S|\Z)", note.front or "", re.M | re.S
    )
    return "\n".join([*blocks, note.body])


def pending(notes: dict[str, Note]) -> dict[str, list[str]]:
    scope = [n for n in notes.values() if is_scope(n)]
    return {
        "up": [n.path for n in scope if n.values("up") is None],
        "related": [n.path for n in scope if n.values("related") is None],
        # 책의 태그는 Armarium 플러그인이 붙인다
        "tags": [
            n.path
            for n in scope
            if not n.values("tags") and not is_book(n.path)
        ],
    }


def tokens(note: Note) -> Counter[str]:
    count: Counter[str] = Counter()
    for tag in note.values("tags") or []:
        count["#" + tag.lower()] += 40
        count.update(dict.fromkeys(tag.lower().split("-"), 6))
    for text, weight in ((note.name, 12), (content(note)[:12000], 1)):
        for word in re.findall(r"[a-z][a-z0-9+#.-]+|[가-힣]{2,}", text.lower()):
            # 조사와 어미가 달라도 같은 낱말로 세려고 한글은 앞 세 글자만 쓴다
            count[word.strip(".-") if word[0] < "가" else word[:3]] += weight
    return count


def candidates(
    notes: dict[str, Note], wanted: list[str], size: int
) -> dict[str, list[str]]:
    """연결 대상 노트 중에서 비슷한 순서로 후보를 고른다."""
    pool = {p: tokens(n) for p, n in notes.items() if is_scope(n)}
    df = Counter(t for c in pool.values() for t in c)
    inverted: dict[str, list[tuple[str, float]]] = defaultdict(list)
    vectors: dict[str, dict[str, float]] = {}
    for path, count in pool.items():
        raw = {
            t: (1 + math.log(c)) * math.log(len(pool) / df[t])
            for t, c in count.items()
            if 2 <= df[t] <= len(pool) * 0.15
        }
        norm = math.sqrt(sum(v * v for v in raw.values())) or 1.0
        top = sorted(raw.items(), key=lambda kv: -kv[1])[:150]
        vectors[path] = {t: v / norm for t, v in top}
        for token, value in vectors[path].items():
            inverted[token].append((path, value))
    result: dict[str, list[str]] = {}
    for path in wanted:
        score: dict[str, float] = defaultdict(float)
        for token, value in vectors.get(path, {}).items():
            for other, weight in inverted[token]:
                score[other] += value * weight
        folder = path.rsplit("/", 1)[0]
        ranked = sorted(
            (p for p in score if p != path),
            # 같은 폴더끼리는 이미 up으로 묶이므로 다른 곳의 노트를 앞세운다.
            # 책은 주제와 관계없이 한 폴더에 모여 있어 예외로 둔다.
            key=lambda p: (
                -score[p]
                * (0.6 if p.startswith(folder) and not is_book(p) else 1.0)
            ),
        )
        result[path] = ranked[:size]
    return result


def summary(note: Note, chars: int) -> dict:
    body = re.sub(r"!\[.*?\]\(.*?\)|https?://\S+", "", content(note))
    return {
        "headings": re.findall(r"^#{1,3} (.+)$", body, re.M)[:8],
        "excerpt": " ".join(body.split())[:chars],
    }


def digest(notes: dict[str, Note], chars: int, size: int) -> list[dict]:
    todo = pending(notes)
    found = candidates(notes, todo["related"], size)
    rows = []
    for path in sorted({p for paths in todo.values() for p in paths}):
        note = notes[path]
        rows.append(
            {
                "path": path,
                "needs": [k for k, paths in todo.items() if path in paths],
                "tags": note.values("tags") or [],
                **summary(note, chars),
                "candidates": found.get(path, []),
            }
        )
    return rows


def load_aliases(path: Path) -> dict[str, str]:
    return json.loads(path.read_text(encoding="utf-8"))


def merge_tags(tags: list[str], aliases: dict[str, str]) -> list[str]:
    """옛 태그를 남길 태그로 바꾸고 겹치면 처음 나온 자리만 남긴다."""
    return list(dict.fromkeys(aliases.get(t, t) for t in tags))


def plan(
    index: Index, item: dict, vocabulary: set[str], aliases: dict[str, str]
) -> dict[str, list[str]]:
    """제안 하나를 검사해 기록할 속성으로 바꾼다."""
    path = index.resolve(item["path"])
    note = index.notes[path]
    fields: dict[str, list[str]] = {}
    max_up = MAX_UP
    if is_book(path):
        item = {**item, "up": [BOOK_MAP, *item.get("up", [])]}
        max_up += 1
    for key, limit in (("up", max_up), ("related", MAX_RELATED)):
        if key not in item:
            continue
        old = [index.resolve(v) for v in note.values(key) or []]
        merged = list(
            dict.fromkeys(old + [index.resolve(v) for v in item[key]])
        )
        if path in merged:
            raise LinkError("자기 자신을 가리킨다")
        if len(merged) > limit:
            raise LinkError(f"{key}는 {limit}개까지")
        fields[key] = [index.link(p) for p in merged]
    if item.get("tags"):
        old_tags = merge_tags(note.values("tags") or [], aliases)
        merged = merge_tags(old_tags + item["tags"], aliases)
        if len(merged) > max(MAX_TAGS, len(old_tags)):
            raise LinkError(f"태그는 {MAX_TAGS}개까지")
        known = vocabulary | set(aliases.values())
        unknown = set(merged) - known - set(item.get("new_tags", []))
        if unknown:
            raise LinkError(f"없는 태그: {sorted(unknown)}")
        fields["tags"] = merged
    return fields


def backlinks(
    index: Index, proposed: dict[str, list[str]]
) -> dict[str, list[str]]:
    """책마다 새로 더할 되돌아오는 링크를 구한다."""
    targets = {t for links in proposed.values() for t in links if is_book(t)}
    result = {}
    for target in sorted(targets):
        saved = index.notes[target].values("related")
        if saved is None and target not in proposed:
            # 아직 검토하지 않은 책이 대기 목록에서 빠지지 않게 한다
            continue
        try:
            known = {index.resolve(v) for v in saved or []}
        except LinkError:
            continue
        known |= set(proposed.get(target, []))
        sources = [p for p, links in proposed.items() if target in links]
        room = max(0, MAX_RELATED - len(known))
        result[target] = [p for p in sources if p not in known][:room]
    return {target: links for target, links in result.items() if links}


def with_backlinks(
    index: Index,
    items: list[dict],
    vocabulary: set[str],
    aliases: dict[str, str],
) -> list[dict]:
    """책이 다른 책을 related로 가리키면 그 책에도 되돌아오는 링크를 더한다."""

    def reviewed_book(item: dict) -> str | None:
        """기록할 수 있고 related까지 고른 책이면 경로를 돌려준다."""
        try:
            plan(index, item, vocabulary, aliases)
        except LinkError:
            return None
        path = index.resolve(item["path"])
        return path if is_book(path) and "related" in item else None

    paths = [reviewed_book(item) for item in items]
    proposed = {
        path: [index.resolve(v) for v in item["related"]]
        for path, item in zip(paths, items, strict=True)
        if path
    }
    extra = backlinks(index, proposed)
    return [
        {**item, "related": [*item["related"], *extra[path]]}
        if path in extra
        else item
        for path, item in zip(paths, items, strict=True)
    ] + [
        {"path": target, "related": links}
        for target, links in extra.items()
        if target not in proposed
    ]


def apply(
    vault: Path,
    items: list[dict],
    log_dir: Path,
    write: bool,
    aliases: dict[str, str] | None = None,
) -> dict:
    notes = load(vault)
    index = Index(notes)
    vocabulary = {t for n in notes.values() for t in n.values("tags") or []}
    errors: list[dict] = []
    changes: list[Change] = []
    for item in with_backlinks(index, items, vocabulary, aliases or {}):
        try:
            fields = plan(index, item, vocabulary, aliases or {})
            full = vault / index.resolve(item["path"])
            old = full.read_bytes().decode("utf-8")
            new = render(old, fields)
        except (LinkError, UnicodeDecodeError) as exc:
            errors.append({"path": item["path"], "error": str(exc)})
            continue
        if new != old:
            changes.append((full, old, new, list(fields)))
    report = {"changes": len(changes), "errors": errors, "log": None}
    if not write or not changes:
        return report
    return {**report, "log": str(record(changes, log_dir))}


def record(changes: list[Change], log_dir: Path, suffix: str = "") -> Path:
    """되돌릴 기록을 먼저 남기고 노트를 바꾼다."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"{datetime.now():%Y%m%d-%H%M%S-%f}{suffix}.json"
    saved = [
        {"path": str(full), "old_front": split_front(old)[0], "keys": keys}
        for full, old, _, keys in changes
    ]
    log.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    for full, _, new, _ in changes:
        replace_text(full, new)
    return log


def combine_aliases(
    saved: dict[str, str], new: dict[str, str]
) -> dict[str, str]:
    """저장된 규칙과 새 규칙을 합치고 모든 옛 태그를 최종 태그에 잇는다."""
    for old, kept in new.items():
        if TASK_TAG in (old, kept):
            raise LinkError(f"{TASK_TAG} 태그는 병합하지 않는다")
        if saved.get(old, kept) != kept:
            raise LinkError(f"저장된 규칙과 다르다: {old} -> {saved[old]}")
    merged = {**saved, **new}
    result = {}
    for old in merged:
        kept, seen = old, set()
        while kept in merged:
            if kept in seen:
                raise LinkError(f"서로를 가리키는 규칙: {sorted(seen)}")
            seen.add(kept)
            kept = merged[kept]
        result[old] = kept
    return result


def has_readable_tags(note: Note) -> bool:
    """values()가 태그를 빠짐없이 읽을 수 있는 형식인지 본다."""
    lines = note.front.split("\n") if note.front else []
    span = key_span(lines, "tags")
    if span is None:
        return True
    head, *items = lines[slice(*span)]
    return (
        re.fullmatch(r"tags\s*:\s*(\[[^\[\]]*\]|[^\s\[,]*)\s*", head)
        is not None
        and all(re.fullmatch(r"\s*-(\s.*)?", i) for i in items)
        and not any(re.search(r"\s#", line) for line in (head, *items))
    )


def tag_notes(notes: dict[str, Note]) -> dict[str, Note]:
    """태그 정리 대상: 보호 폴더 밖에서 태그를 읽을 수 있는 노트."""
    return {
        p: n
        for p, n in notes.items()
        if not p.startswith(TAG_SKIP) and n.values("tags")
        if has_readable_tags(n)
    }


def unreadable(notes: dict[str, Note]) -> list[str]:
    return [
        p
        for p, n in notes.items()
        if not p.startswith(TAG_SKIP) and not has_readable_tags(n)
    ]


def tag_counts(notes: dict[str, Note]) -> Counter[str]:
    return Counter(t for n in notes.values() for t in n.values("tags") or [])


def removals(index: Index, plan: dict) -> dict[str, set[str]]:
    """제거 대상 노트를 검사하고 볼트 기준 경로로 바꾼다."""
    result: dict[str, set[str]] = {}
    for target, tags in plan.get("remove", {}).items():
        path = index.resolve(target)
        if path.startswith(TAG_SKIP):
            raise LinkError(f"건드리지 않는 폴더: {path}")
        if not has_readable_tags(index.notes[path]):
            raise LinkError(f"태그를 읽을 수 없는 형식: {path}")
        result[path] = result.get(path, set()) | set(tags)
    return result


def check_merge(
    scope: dict[str, Note], notes: dict[str, Note], plan: dict
) -> None:
    """새 규칙의 옛 태그와 남길 태그가 실제로 있는지 본다."""
    merge = plan.get("merge", {})
    known = set(tag_counts(notes)) | set(plan.get("new_tags", []))
    unknown = (set(merge) - set(tag_counts(scope))) | (
        set(merge.values()) - known
    )
    if unknown:
        raise LinkError(f"없는 태그: {sorted(unknown)}")


def retagged(note: Note, aliases: dict[str, str], drop: set[str]) -> list[str]:
    merged = merge_tags(note.values("tags") or [], aliases)
    if drop - set(merged):
        raise LinkError(f"노트에 없는 태그: {sorted(drop - set(merged))}")
    kept = [t for t in merged if t not in drop]
    if not kept:
        raise LinkError("태그가 모두 사라진다")
    return kept


def without_tags(text: str) -> tuple[list[str], str]:
    front, body = split_front(text)
    lines = front.split("\n") if front else []
    start, end = key_span(lines, "tags") or (0, 0)
    return lines[:start] + lines[end:], body


def retag(
    vault: Path,
    plan: dict,
    log_dir: Path,
    write: bool,
    aliases: dict[str, str],
) -> dict:
    """태그를 병합하고 제거한다. 오류가 하나라도 있으면 아무것도 쓰지 않는다."""
    notes = load(vault)
    scope = tag_notes(notes)
    report = {"changes": 0, "errors": [], "unreadable": unreadable(notes)}
    try:
        check_merge(scope, notes, plan)
        rules = combine_aliases(aliases, plan.get("merge", {}))
        drop = removals(Index(notes), plan)
    except LinkError as exc:
        return {**report, "errors": [{"error": str(exc)}], "log": None}
    errors: list[dict] = []
    changes: list[Change] = []
    after = dict(notes)
    for path in sorted(scope.keys() | drop.keys()):
        full = vault / path
        try:
            tags = retagged(notes[path], rules, drop.get(path, set()))
            if tags == notes[path].values("tags"):
                continue
            old = full.read_bytes().decode("utf-8")
            new = render(old, {"tags": tags})
            if without_tags(old) != without_tags(new):
                raise LinkError("태그가 아닌 곳이 바뀐다")
        except (LinkError, UnicodeDecodeError) as exc:
            errors.append({"path": path, "error": str(exc)})
            continue
        changes.append((full, old, new, ["tags"]))
        after[path] = Note(path, *split_front(new))
    counts = tag_counts(notes), tag_counts(after)
    used = tag_counts(scope)
    report |= {
        "changes": len(changes),
        "errors": errors,
        "kinds": [len(c) for c in counts],
        "used_once": [sum(v == 1 for v in c.values()) for c in counts],
        "merged": {t: used[t] for t in rules if used[t]},
        "removed": sum(map(len, drop.values())),
        "log": None,
    }
    if errors or not write or not changes:
        return report
    times = mtimes(vault, notes)
    log = record(changes, log_dir, "-tags")
    return {
        **report,
        "log": str(log),
        "mismatches": mismatches(vault, after, times),
    }


def mtimes(vault: Path, notes: dict[str, Note]) -> dict[str, int]:
    return {p: (vault / p).stat().st_mtime_ns for p in notes}


def mismatches(
    vault: Path, expected: dict[str, Note], times: dict[str, int]
) -> list[str]:
    """볼트 전체를 다시 읽어 내용이나 수정 시각이 예상과 다른 노트를 찾는다."""
    found = load(vault)
    now = mtimes(vault, found)
    return sorted(
        p
        for p in expected.keys() | found.keys()
        if expected.get(p) != found.get(p) or times.get(p) != now.get(p)
    )


def save_aliases(path: Path, new: dict[str, str]) -> int:
    rules = combine_aliases(load_aliases(path), new)
    text = json.dumps(rules, ensure_ascii=False, indent=1, sort_keys=True)
    replace_text(path, text + "\n")
    return len(rules)


def spelling(tag: str) -> str:
    """구분 기호와 복수형만 다른 태그가 같은 값이 되게 한다."""
    words = []
    for word in re.split(r"[-_ ]", tag.lower()):
        if len(word) > 3 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 3 and re.search(r"(?<![siuo])s$", word):
            word = word[:-1]
        words.append(word)
    return "".join(words)


def last_retag(log_dir: Path) -> float:
    """마지막 태그 정리 시각. 기록이 없으면 0."""
    names = sorted(p.name for p in log_dir.glob("*-tags.json"))
    if not names:
        return 0.0
    return datetime.strptime(names[-1][:15], "%Y%m%d-%H%M%S").timestamp()


def audit(
    vault: Path,
    plan: dict,
    aliases: dict[str, str],
    log_dir: Path,
    everything: bool,
) -> dict:
    """태그 분포와 병합 후보, 병합한 뒤 한 번만 쓰인 태그를 모은다."""
    notes = load(vault)
    scope = tag_notes(notes)
    used = tag_counts(scope)
    rules = combine_aliases(aliases, plan.get("merge", {}))
    groups: dict[str, dict[str, int]] = defaultdict(dict)
    for tag, count in used.most_common():
        if tag not in rules:
            groups[spelling(tag)][tag] = count
    merged = {
        p: merge_tags(n.values("tags") or [], rules)
        if p in scope
        else n.values("tags") or []
        for p, n in notes.items()
    }
    total = Counter(t for tags in merged.values() for t in tags)
    since = 0.0 if everything else last_retag(log_dir)
    review = []
    for path in sorted(scope):
        once = [t for t in merged[path] if total[t] == 1]
        if once and (vault / path).stat().st_mtime > since:
            review.append(
                {
                    "path": path,
                    "shared": [t for t in merged[path] if total[t] > 1],
                    "once": once,
                    **summary(notes[path], 300),
                }
            )
    return {
        "kinds": len(tag_counts(notes)),
        "used_once": sum(v == 1 for v in total.values()),
        "stale": {t: used[t] for t in rules if used[t]},
        "similar": [g for g in groups.values() if len(g) > 1],
        "unreadable": unreadable(notes),
        "review": review,
    }


def replace_text(full: Path, text: str) -> None:
    stat = full.stat()
    temp = full.with_name(f".{full.name[:40]}.link-notes")
    temp.write_bytes(text.encode("utf-8"))
    temp.chmod(stat.st_mode & 0o777)
    os.utime(temp, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    temp.replace(full)


def restore_key(front: str, old_front: str, key: str) -> str:
    """속성 하나를 예전 줄 그대로 되돌린다. 예전에 없었으면 지운다."""
    lines = front.split("\n") if front else []
    old_lines = old_front.split("\n")
    old_span = key_span(old_lines, key)
    block = old_lines[slice(*old_span)] if old_span else []
    span = key_span(lines, key) or (len(lines), len(lines))
    return "\n".join([*lines[: span[0]], *block, *lines[span[1] :]])


def undo(log: Path) -> int:
    """기록했던 속성만 이전 상태로 되돌리고 그 뒤의 다른 수정은 남긴다."""
    rows = json.loads(log.read_text(encoding="utf-8"))
    for row in rows:
        full = Path(row["path"])
        front, body = split_front(full.read_bytes().decode("utf-8"))
        old = row["old_front"]
        new = front or ""
        # keys가 없는 기록은 링크만 쓰던 첫 버전이 남긴 것이다
        for key in row.get("keys", ["up", "related"]):
            new = restore_key(new, old or "", key)
        if old is None and not new:
            text = body.removeprefix("\n")
        else:
            text = f"---\n{new}\n---{body}" if new else f"---\n---{body}"
        replace_text(full, text)
    return len(rows)


def check(notes: dict[str, Note]) -> dict:
    index = Index(notes)
    broken = []
    linked: set[str] = set()
    for note in notes.values():
        if note.path.startswith(SKIP):
            continue
        for key in ("up", "related"):
            for value in note.values(key) or []:
                try:
                    linked |= {note.path, index.resolve(value)}
                except LinkError as exc:
                    broken.append({"path": note.path, "error": str(exc)})
    scope = [n.path for n in notes.values() if is_scope(n)]
    return {
        "broken": broken,
        "scope": len(scope),
        "unlinked": len([p for p in scope if p not in linked]),
        "pending": {k: len(v) for k, v in pending(notes).items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path, default=VAULT)
    parser.add_argument("--log-dir", type=Path, default=LOG_DIR)
    parser.add_argument("--aliases", type=Path, default=ALIASES)
    sub = parser.add_subparsers(dest="command", required=True)
    find = sub.add_parser("pending", help="연결할 노트와 후보를 JSON으로 출력")
    find.add_argument("--chars", type=int, default=600)
    find.add_argument("--candidates", type=int, default=12)
    put = sub.add_parser("apply", help="제안 JSON을 검사하고 기록")
    put.add_argument("file", type=Path)
    put.add_argument("--write", action="store_true")
    look = sub.add_parser("audit", help="태그 현황과 검토할 태그를 출력")
    look.add_argument("file", type=Path, nargs="?", help="병합안을 미리 적용")
    look.add_argument(
        "--all",
        action="store_true",
        help="마지막 정리 뒤에 바뀌지 않은 노트도 검토",
    )
    tidy = sub.add_parser("retag", help="태그 병합과 제거를 검사하고 기록")
    tidy.add_argument("file", type=Path)
    tidy.add_argument("--write", action="store_true")
    keep = sub.add_parser("save-aliases", help="승인된 병합 규칙 저장")
    keep.add_argument("file", type=Path)
    back = sub.add_parser("undo", help="기록 파일로 되돌리기")
    back.add_argument("log", type=Path)
    sub.add_parser("check", help="끊어진 링크와 남은 노트 수")
    sub.add_parser("tags", help="기존 태그와 사용 횟수")
    args = parser.parse_args()
    if args.command == "pending":
        result = digest(load(args.vault), args.chars, args.candidates)
    elif args.command == "apply":
        items = json.loads(args.file.read_text(encoding="utf-8"))
        aliases = load_aliases(args.aliases)
        result = apply(args.vault, items, args.log_dir, args.write, aliases)
    elif args.command == "audit":
        proposal = json.loads(args.file.read_text("utf-8")) if args.file else {}
        aliases = load_aliases(args.aliases)
        result = audit(args.vault, proposal, aliases, args.log_dir, args.all)
    elif args.command == "save-aliases":
        proposal = json.loads(args.file.read_text(encoding="utf-8"))
        rules = save_aliases(args.aliases, proposal.get("merge", {}))
        result = {"rules": rules}
    elif args.command == "retag":
        proposal = json.loads(args.file.read_text(encoding="utf-8"))
        aliases = load_aliases(args.aliases)
        result = retag(args.vault, proposal, args.log_dir, args.write, aliases)
    elif args.command == "undo":
        result = {"restored": undo(args.log)}
    elif args.command == "tags":
        notes = load(args.vault).values()
        result = dict(
            Counter(
                t for n in notes for t in n.values("tags") or []
            ).most_common()
        )
    else:
        result = check(load(args.vault))
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
