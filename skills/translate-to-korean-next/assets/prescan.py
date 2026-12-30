#!/usr/bin/env python3
"""번역본에서 기계로 셀 수 있는 번역투 후보를 뽑는다.

번역한 세션이 자기 글을 다시 읽으면 표면 패턴과 누락을 놓친다. 이 스캐너는
정규식으로 셀 수 있는 것만 맡는다. 원문과 구조 개수도 비교한다.

**결과는 후보일 뿐 판정이 아니다.** 특히 쉼표는 어문 규범이 요구하는 자리
(references/check.md의 "쉼표")가 있어 걸린 것을 그대로 지우면 문장이 잘못
읽힌다. 지울지는 원문과 문맥을 든 번역자가 정한다.

검사 대상은 산문 본문뿐이다. frontmatter, 코드 블록, 인라인 코드, URL은
마스킹되어 걸리지 않는다.

사용법:
    python3 prescan.py <translated_file> --source <source_file>
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

EXCERPT_PAD = 18


@dataclass(frozen=True)
class Finding:
    """걸린 자리 하나. `line`은 1부터 센다."""

    category: str
    line: int
    excerpt: str


# 문장 첫머리에서 쉼표를 달고 나오는 접속부사와 부사어.
ADVERBIALS = (
    "그러나|하지만|따라서|그래서|또한|그리고|즉|물론|사실|실제로|다만|반면"
    "|한편|결국|먼저|우선|특히|예를 들어|다시 말해|무엇보다|오히려|게다가"
    "|심지어|대신|반대로|이때|그러면|그런데|어쨌든|솔직히|분명히|확실히"
)

# 받침이 ㄴ이나 ㄹ인 음절. 관형사형 어미(-는, -던, -ㄹ)의 끝소리다.
# '은'은 대부분 보조사(`원인은 캐시입니다`)라서 뺀다.
ADNOMINAL = "".join(
    chr(code)
    for code in range(0xAC00, 0xD7A4)
    if (code - 0xAC00) % 28 in (4, 8) and chr(code) != "은"
)

# 순서가 곧 우선순위다. 구간이 겹치면 앞선 항목만 남는다.
PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("부사어 뒤 쉼표", re.compile(rf"(?:^|(?<=[.!?]\s))(?:{ADVERBIALS}),")),
    (
        "연결어미 뒤 쉼표",
        re.compile(r"[가-힣](?:고|며|지만|면서|아서|어서|는데|므로|자),"),
    ),
    ("줄표와 가운뎃점", re.compile(r"[—–·]")),
    (
        "이중 조사 결합",
        re.compile(r"(?:에서의|에로의|으로의|에의|으로부터의|로부터의)"),
    ),
    (
        "메타 진입",
        # 어절 첫머리에서만 본다. `쓰이는 환경`의 꼬리가 `이는 `으로 걸린다.
        re.compile(r"(?<![가-힣])(?:이는 |이 점에서|이 관점에서 보면|이 말은 )"),
    ),
    (
        "hedging",
        re.compile(
            r"(?:로 보(?:인다|입니다)|[가-힣] 듯(?:하다|합니다)"
            r"|로 판단(?:된다|됩니다)|수 있을 것으로|보여[질집진]|가능성이 있을)"
        ),
    ),
    ("진행형 자동 매핑", re.compile(r"[가-힣]고 있(?:다|는|었|어|으며|습니다)")),
    (
        "번역투 조사구",
        re.compile(
            r"(?:를 통해|을 통해|에 대해|에 대한|에 의해|되어[지집진졌]"
            r"|에 있어|에 기반하여|와 관련하여|과 관련하여)"
        ),
    ),
    ("별칭 없는 위키링크", re.compile(r"(?<=[^\s\-*+])\s*\[\[#[^\]|]+\]\]")),
    ("인과 표지", re.compile(r"기 때문|(?:^|(?<=[.!?]\s))(?:따라서|그래서) ")),
    ("것입니다 종결", re.compile(r"것(?:입니다|이다)")),
    (
        "등식 문장",
        # `~하는 세상입니다`처럼 동작을 관형절에 넣고 명사로 끝낸 문장.
        re.compile(
            rf"[{ADNOMINAL}] (?!(?:편|셈|뿐|때문|정도|덕분|가지)(?:입|이|였))"
            r"[가-힣]{1,6}?(?:입니다|이었습니다|였습니다)"
        ),
    ),
    ("수행, 진행 서술어", re.compile(r"[을를] (?:수행|진행)(?:하|합|했)")),
    ("-게 되다", re.compile(r"[가-힣]게 (?:됩니다|된다|되었|됐|되죠)")),
    ("만약", re.compile(r"(?<![가-힣])만약")),
    (
        "문장 앞 접속어",
        re.compile(r"(?:^|(?<=[.!?]\s))(?:그러나|하지만|그리고|또한|한편|결국|즉) "),
    ),
    ("영어 병기", re.compile(r"[가-힣]\([a-z][A-Za-z ]*\)")),
    (
        "문장 뒤 쌍점과 쌍반점",
        re.compile(r"(?:니다|[세네해어아예]요|죠|까)(?:\*\*)?:(?=\s|$)|(?<=[가-힣]);"),
    ),
    ("한글 없는 제목", re.compile(r"^#{1,6} (?=[^가-힣]*[A-Za-z])[^가-힣]*$")),
)

LONG_SENTENCE = 90
INLINE_MASKED = re.compile(r"`[^`]*`|\]\([^)]*\)|https?://\S+")


def _blank(match: re.Match[str]) -> str:
    """길이를 보존한 채 지운다. 행과 열 번호가 원문과 그대로 맞아야 한다."""
    return " " * len(match.group())


def _fence_marker(line: str) -> str | None:
    """이 줄이 코드 펜스를 여닫는가. 여는 문자를 그대로 돌려준다."""
    stripped = line.lstrip()
    return next((m for m in ("```", "~~~") if stripped.startswith(m)), None)


def mask(text: str, *, inline: bool = True) -> str:
    """산문이 아닌 구간을 공백으로 덮는다. 글자 수는 그대로 둔다.

    `inline`을 끄면 인라인 코드와 URL은 남긴다. 링크 개수를 셀 때 쓴다.

    네 칸 들여쓴 코드 블록은 마스킹하지 않는다. 목록 항목의 이어지는 줄과
    구별되지 않아 산문을 덮을 위험이 크다. 번역 대상 문서는 펜스를 쓴다.
    """
    masked: list[str] = []
    fence: str | None = None
    in_frontmatter = False

    for index, line in enumerate(text.split("\n")):
        blanked = " " * len(line)
        marker = _fence_marker(line)
        if index == 0 and line.strip() == "---":
            in_frontmatter = True
            masked.append(blanked)
        elif in_frontmatter:
            in_frontmatter = line.strip() != "---"
            masked.append(blanked)
        elif fence is not None:
            fence = None if marker == fence else fence
            masked.append(blanked)
        elif marker is not None:
            fence = marker
            masked.append(blanked)
        else:
            masked.append(INLINE_MASKED.sub(_blank, line) if inline else line)

    return "\n".join(masked)


def _excerpt(line: str, start: int, end: int) -> str:
    left = max(0, start - EXCERPT_PAD)
    right = min(len(line), end + EXCERPT_PAD)
    head = "…" if left > 0 else ""
    tail = "…" if right < len(line) else ""
    return f"{head}{line[left:right].strip()}{tail}"


def _scan_line(number: int, raw: str, masked: str) -> list[Finding]:
    findings: list[Finding] = []
    taken: list[range] = []

    for category, pattern in PATTERNS:
        for match in pattern.finditer(masked):
            span = range(match.start(), match.end())
            if any(span.start < seen.stop and seen.start < span.stop for seen in taken):
                continue
            taken.append(span)
            findings.append(
                Finding(category, number, _excerpt(raw, match.start(), match.end()))
            )

    return findings


# 병기는 처음 나올 때 한 번만 한다(references/terminology.md). 대소문자를 가리지
# 않고 같은 원어가 두 번째로 나온 곳부터 잡는다.
GLOSS = re.compile(r"[가-힣A-Za-z*]\(([A-Za-z][A-Za-z0-9 .-]+)\)")
REPEATED_GLOSS = "되풀이한 영어 병기"


def _repeated_glosses(raw_lines: list[str], masked_lines: list[str]) -> list[Finding]:
    seen: set[str] = set()
    findings: list[Finding] = []
    for number, (raw, masked) in enumerate(zip(raw_lines, masked_lines), start=1):
        for match in GLOSS.finditer(masked):
            gloss = match.group(1).lower()
            if gloss in seen:
                excerpt = _excerpt(raw, match.start(), match.end())
                findings.append(Finding(REPEATED_GLOSS, number, excerpt))
            seen.add(gloss)
    return findings


def scan(text: str) -> list[Finding]:
    """산문 본문에서 후보를 뽑는다.

    `PATTERNS`끼리 겹치는 자리는 우선순위가 높은 하나만 남는다. 되풀이한 병기는
    문서 전체를 봐야 알 수 있어 따로 세므로 `영어 병기`와 함께 나올 수 있다.
    """
    raw_lines = text.split("\n")
    masked_lines = mask(text).split("\n")
    findings = [
        finding
        for number, (raw, masked) in enumerate(zip(raw_lines, masked_lines), start=1)
        for finding in _scan_line(number, raw, masked)
    ]
    return findings + _repeated_glosses(raw_lines, masked_lines)


def long_sentences(text: str) -> list[Finding]:
    """영어 어순이 남기 쉬운 긴 문장. 가려진 URL은 길이에 넣지 않는다."""
    findings: list[Finding] = []
    for number, masked in enumerate(mask(text).split("\n"), start=1):
        if masked.lstrip().startswith("|"):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", masked):
            plain = " ".join(sentence.split())
            if len(plain) >= LONG_SENTENCE:
                findings.append(Finding("긴 문장", number, f"{plain[:40]}…"))
    return findings


# 원문에서 여러 절에 걸치는 틀. 번역에서 문장을 나누거나 합치면 틀이 한쪽
# 문장에만 남거나 넓어져 확신의 정도와 말한 사람이 바뀐다.
# 낱말 목록이 아니라 문장 목록을 내는 까닭은 원문 대조에서 그 문장의 번역
# 전체를 보게 하려는 데 있다.
FRAMES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "가정",
        # 문장을 여는 명령형만 가정이다. "hard to imagine"은 가정이 아니다.
        re.compile(
            r"^\W*(?:suppose|supposing|imagine|let(?:'s| us) say|pretend|what if)\b"
            r"|\bhypothetically\b",
            re.IGNORECASE,
        ),
    ),
    ("조건", re.compile(r"\b(?:if|unless|provided that|assuming)\b", re.IGNORECASE)),
    (
        "인식 동사",
        re.compile(
            r"\b(?:I|we|you|they|people|he|she)(?:'d| would| do)?\s+"
            r"(?:think|thought|believe|suspect|guess|expect|expected|assume|feel"
            r"|argue|doubt|reckon)\b|\bin my view\b|\bas far as I can (?:see|tell)\b"
            # 주어가 명사여도 남의 믿음이다. 놓치면 저자의 서술로 바뀐다.
            r"|(?<!\bto )\b(?:thinks?|believe[sd]?|assume[sd]?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "귀속",
        re.compile(
            r"\b(?:according to|on (?:this|that|their|his|her|my) view"
            r"|in (?:their|his|her) view|as \w+ puts it)\b"
            r"|\b(?:argu|claim|convinc|persuad|insist|contend)\w*\b[^.;:]{0,80}?\bthat\b",
            re.IGNORECASE,
        ),
    ),
    (
        "추측 부사",
        re.compile(
            r"\b(?:probably|presumably|perhaps|maybe|likely|arguably|apparently"
            r"|seemingly|supposedly|possibly)\b",
            re.IGNORECASE,
        ),
    ),
    # 이 두 묶음은 LLM 평가자가 자주 놓친 약한 변화("듯하다", "때로는")를 잡는다.
    (
        "가능성",
        re.compile(
            r"\b(?:may(?! \d)|might|could(?:n['’]t)?|seems?|seemed"
            r"|appears? (?:to|that)|appeared (?:to|that)"
            r"|tends? to|tended to|suggests?|suggested)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "빈도와 범위",
        re.compile(
            r"\b(?:sometimes|often|usually|typically|generally|rarely|seldom"
            r"|most|only|at least|at most|roughly|approximately|up to)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "정도 부사",
        re.compile(
            r"\b(?:woefully|entirely|fairly|somewhat|slightly|heavily|mostly"
            r"|largely|barely|hardly|almost|nearly|quite)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "부정과 초점",
        re.compile(
            r"\bnot\b[^.;:]{0,60}?\bbecause\b|\b(?:not|n't) (?:just|only|merely|simply)\b",
            re.IGNORECASE,
        ),
    ),
)
# 문장 안의 쌍점은 뒤 절이 앞 절의 이유나 내용이라는 관계를 담는다.
# 줄 첫머리의 라벨(`Cost: ...`)은 관계가 아니므로 앞에 낱말이 넉넉할 때만 센다.
# 문장 앞 조건절은 한국어에서도 앞에 남아 문장을 나눠도 잘리지 않는다.
# 그래서 조건은 문장 중간에 나올 때만 센다.
LEADING_CONDITION = re.compile(
    r"^\W*(?:even\s+)?(?:if|unless|provided that|assuming)\b", re.IGNORECASE
)
MID_COLON = re.compile(r"(?<=[A-Za-z)\"'”’]): (?=\S)")
COLON_MIN_LEAD = 25


def _has_frame(name: str, pattern: re.Pattern[str], sentence: str) -> bool:
    if name != "조건":
        return pattern.search(sentence) is not None
    lead = LEADING_CONDITION.match(sentence)
    return pattern.search(sentence, lead.end() if lead else 0) is not None


def source_frames(text: str) -> list[Finding]:
    """원문에서 틀이 걸린 문장. 문장 하나가 한 건이고 걸린 틀을 모두 적는다."""
    findings: list[Finding] = []
    for number, masked in enumerate(mask(text).split("\n"), start=1):
        if masked.lstrip().startswith("#"):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", masked):
            found = [
                name for name, pattern in FRAMES if _has_frame(name, pattern, sentence)
            ]
            colon = MID_COLON.search(sentence)
            if colon and len(sentence[: colon.start()].strip()) >= COLON_MIN_LEAD:
                found.append("쌍점")
            if found:
                plain = " ".join(sentence.split())
                excerpt = plain if len(plain) <= 70 else f"{plain[:70]}…"
                findings.append(Finding(", ".join(found), number, excerpt))
    return findings


# 원문에 대응하는 말 없이 번역에서 붙기 쉬운 강조어. 원문 대조에서 쓴다.
# '뿐만'(not only)은 원문의 구조에서 오는 경우가 많아 뺀다.
INTENSIFIER = re.compile(r"뿐(?!만)|정말|조차|절대로|결코|한 번도|충분히")


def intensifiers(text: str) -> list[Finding]:
    """번역문에서 강조어가 나온 자리. 원문에 대응하는 말이 있는지는 사람이 본다."""
    raw_lines = text.split("\n")
    masked_lines = mask(text).split("\n")
    return [
        Finding("강조어", number, _excerpt(raw, match.start(), match.end()))
        for number, (raw, masked) in enumerate(zip(raw_lines, masked_lines), start=1)
        for match in INTENSIFIER.finditer(masked)
    ]


def comma_budget(translated: str, source: str) -> tuple[int, int]:
    """번역본과 원문의 쉼표 수를 센다. 번역본이 더 많으면 다시 살필 신호다."""
    return mask(translated).count(","), mask(source).count(",")


# 문단이 통째로 빠지는 누락은 문장을 다시 읽어도 눈에 띄지 않아 개수로 잡는다.
STRUCTURE: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("제목", re.compile(r"^#{1,6} ", re.MULTILINE)),
    ("목록 항목", re.compile(r"^\s*(?:[-*+]|\d+[.)]) ", re.MULTILINE)),
    ("표 행", re.compile(r"^\s*\|", re.MULTILINE)),
    ("이미지", re.compile(r"!\[")),
    ("링크", re.compile(r"(?<!!)\[[^\[\]]*\]\(")),
    ("각주 표시", re.compile(r"\[\^[^\]]+\]")),
    ("문단", re.compile(r"(?:^|\n[ \t]*\n)(?=[ \t]*\S)")),
)
FENCE_LINE = re.compile(r"^\s*(?:```|~~~)", re.MULTILINE)


def structure_diff(translated: str, source: str) -> dict[str, tuple[int, int]]:
    """개수가 어긋난 구조만 (번역, 원문)으로 돌려준다."""
    target, origin = mask(translated, inline=False), mask(source, inline=False)
    counts = {
        name: (len(pattern.findall(target)), len(pattern.findall(origin)))
        for name, pattern in STRUCTURE
    }
    counts["코드 펜스"] = (
        len(FENCE_LINE.findall(translated)),
        len(FENCE_LINE.findall(source)),
    )
    return {name: pair for name, pair in counts.items() if pair[0] != pair[1]}


def report(translated: str, source: str) -> str:
    """사람이 읽을 후보 목록. 카테고리별로 묶고 건수를 앞세운다."""
    used, allowed = comma_budget(translated, source)
    verdict = "초과" if used > allowed else "이내"
    gaps = structure_diff(translated, source)
    structure = ", ".join(f"{name} {a}/{b}" for name, (a, b) in gaps.items())
    lines = [
        f"쉼표: 번역 {used} / 원문 {allowed} ({verdict})",
        f"구조(번역/원문): {structure or '일치'}",
        "",
    ]

    findings = scan(translated) + long_sentences(translated)
    if not findings:
        lines.append("걸린 자리 없음")
    else:
        for category in (*(name for name, _ in PATTERNS), REPEATED_GLOSS, "긴 문장"):
            hits = [f for f in findings if f.category == category]
            if not hits:
                continue
            lines.append(f"{category} {len(hits)}건")
            lines.extend(f"  L{f.line}  {f.excerpt}" for f in hits)
            lines.append("")
        lines.append(
            "모두 후보다. 원문과 함께 보고 고칠지 정한다. 건수는 품질 점수가 아니다."
        )

    frames = source_frames(source)
    if frames:
        lines += [
            "",
            f"원문의 틀 {len(frames)}문장 (원문 대조 목록. 번역문에서 고칠 후보가 아니다)",
        ]
        lines.extend(f"  원문 L{f.line}  [{f.category}] {f.excerpt}" for f in frames)

    boosts = intensifiers(translated)
    if boosts:
        lines += [
            "",
            f"번역문의 강조어 {len(boosts)}곳 (원문 대조 목록. 원문에 대응하는 말이 없으면 뺀다)",
        ]
        lines.extend(f"  L{f.line}  {f.excerpt}" for f in boosts)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("translated_file", type=Path, help="번역본 경로")
    parser.add_argument("--source", type=Path, required=True, help="영어 원문 경로")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    print(
        report(
            args.translated_file.read_text(encoding="utf-8"),
            args.source.read_text(encoding="utf-8"),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
