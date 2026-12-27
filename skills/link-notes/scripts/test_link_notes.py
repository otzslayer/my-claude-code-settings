import json
import os
from pathlib import Path

import pytest

import link_notes as ln


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    files = {
        "a.md": "---\ntitle: A\ntags:\n  - x\nstatus: 🏁 완독\nurl: http://a\n---\n\n본문\n---\n끝  ",
        "b.md": "본문만 있음\n",
        "c.md": "---\nurl: http://c\nstatus: \n---\nC\n",
        "d.md": "",
        "e.md": "---\n---\n빈 속성",
        "f.md": '---\nup: "[[b]]"\ntags: [x, y]\n---\nF',
        "g.md": "---\n닫히지 않은 구분선\n",
        "h.md": "---\ndesc: |-\n  첫 줄\n\n  up: 가짜\ntitle: H\n---\nH",
        "p/dup.md": "1",
        "q/dup.md": "2",
        "5. Maps/T.md": "",
        "0. Inbox/Reading Queue/z.md": "Z",
    }
    for name, text in files.items():
        path = tmp_path / "v" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        os.utime(path, (1000, 1000))
    return tmp_path / "v"


def run(vault: Path, *items: dict, write: bool = True) -> dict:
    return ln.apply(vault, list(items), vault.parent / "log", write)


@pytest.mark.parametrize("name", ["a", "b", "d", "e", "g", "h"])
def test_apply_keeps_body_and_undo_restores_bytes(
    vault: Path, name: str
) -> None:
    path = vault / f"{name}.md"
    before = path.read_bytes()
    report = run(vault, {"path": f"{name}.md", "up": ["T"], "related": ["f"]})
    assert report["errors"] == []
    after = path.read_text()
    body = ln.split_front(before.decode())[1]
    assert after.endswith(body)
    assert '  - "[[T]]"' in after
    assert path.stat().st_mtime == 1000
    assert ln.load(vault)[f"{name}.md"].values("up") == ["[[T]]"]
    ln.undo(Path(report["log"]))
    assert path.read_bytes() == before


def test_other_properties_are_untouched(vault: Path) -> None:
    run(vault, {"path": "a.md", "up": ["T"]})
    text = (vault / "a.md").read_text()
    assert "title: A\ntags:\n  - x\nstatus: 🏁 완독\nurl: http://a\n" in text


def test_existing_up_is_merged(vault: Path) -> None:
    run(vault, {"path": "f.md", "up": ["T"]})
    assert ln.load(vault)["f.md"].values("up") == ["[[b]]", "[[T]]"]


def test_duplicate_name_needs_path(vault: Path) -> None:
    report = run(vault, {"path": "b.md", "up": ["dup"]})
    assert "여럿" in report["errors"][0]["error"]
    run(vault, {"path": "b.md", "up": ["p/dup.md"]})
    assert ln.load(vault)["b.md"].values("up") == ["[[p/dup|dup]]"]


@pytest.mark.parametrize(
    "item",
    [
        {"path": "a.md", "up": ["없는 노트"]},
        {"path": "a.md", "up": ["a"]},
        {"path": "a.md", "up": ["T", "b", "f"]},
        {"path": "c.md", "related": ["b"]},
        {"path": "0. Inbox/Reading Queue/z.md", "related": ["b"]},
        {"path": "b.md", "tags": ["처음 보는 태그"]},
    ],
)
def test_bad_items_are_rejected(vault: Path, item: dict) -> None:
    report = run(vault, item)
    assert report["changes"] == 0
    assert len(report["errors"]) == 1


def test_dry_run_writes_nothing(vault: Path) -> None:
    before = (vault / "b.md").read_bytes()
    assert (
        run(vault, {"path": "b.md", "up": ["T"]}, write=False)["changes"] == 1
    )
    assert (vault / "b.md").read_bytes() == before


def test_empty_related_marks_note_as_reviewed(vault: Path) -> None:
    assert "b.md" in ln.pending(ln.load(vault))["related"]
    run(vault, {"path": "b.md", "related": []})
    assert "b.md" not in ln.pending(ln.load(vault))["related"]


def test_unread_note_is_not_pending_for_related(vault: Path) -> None:
    todo = ln.pending(ln.load(vault))
    assert "c.md" not in todo["related"]
    assert "c.md" in todo["up"]
    assert "a.md" in todo["related"]


def test_check_reports_broken_link(vault: Path) -> None:
    (vault / "b.md").write_text('---\nup: "[[사라짐]]"\n---\n')
    assert len(ln.check(ln.load(vault))["broken"]) == 1


def test_digest_is_json_serialisable(vault: Path) -> None:
    assert json.dumps(ln.digest(ln.load(vault), 100, 3))


def test_undo_keeps_later_edits_to_other_properties(vault: Path) -> None:
    report = run(vault, {"path": "a.md", "up": ["T"]})
    path = vault / "a.md"
    edited = path.read_text().replace("  - x\n", "  - z\n")
    path.write_text(edited.replace("title: A", "title: 새 제목"))
    ln.undo(Path(report["log"]))
    note = ln.load(vault)["a.md"]
    assert note.values("up") is None
    assert note.values("tags") == ["z"]
    assert note.values("title") == ["새 제목"]


def test_undo_restores_previous_value(vault: Path) -> None:
    before = (vault / "f.md").read_bytes()
    report = run(vault, {"path": "f.md", "up": ["T"]})
    ln.undo(Path(report["log"]))
    assert (vault / "f.md").read_bytes() == before


def test_apply_writes_surviving_tag_for_old_tag(vault: Path) -> None:
    aliases = {"ys": "y", "xs": "x"}
    items = [
        {"path": "b.md", "tags": ["ys"]},
        # 이미 있던 태그와 같은 뜻이면 하나만 남는다
        {"path": "a.md", "tags": ["xs", "y"]},
    ]
    report = ln.apply(vault, items, vault.parent / "log", True, aliases)
    assert report["errors"] == []
    notes = ln.load(vault)
    assert notes["b.md"].values("tags") == ["y"]
    assert notes["a.md"].values("tags") == ["x", "y"]


@pytest.mark.parametrize(
    ("tag", "line"),
    [
        ("2023", '  - "2023"'),
        ("c#", '  - "c#"'),
        ("a: b", '  - "a: b"'),
        ("null", '  - "null"'),
        ("python-3.12", "  - python-3.12"),
        ("여행-계획", "  - 여행-계획"),
        ("ai/agent", "  - ai/agent"),
    ],
)
def test_tags_are_quoted_only_when_yaml_needs_it(
    vault: Path, tag: str, line: str
) -> None:
    run(vault, {"path": "b.md", "tags": [tag], "new_tags": [tag]})
    assert line in (vault / "b.md").read_text().split("\n")
    assert ln.load(vault)["b.md"].values("tags") == [tag]


@pytest.fixture
def tagged(tmp_path: Path) -> Path:
    files = {
        "a.md": "---\ntitle: A\ntags:\n  - agents\n  - rare\n  - agent\nup: x\n---\n\n#agents 본문  ",
        "b.md": "---\ntags: [agent, 2023, odd]\n---\nB",
        "c.md": "---\ntags:\n  - only\n---\nC",
        "4. Archive/Leetcode/l.md": "---\ntags:\n  - agents\n---\nL",
        "armarium/m.md": "---\ntags:\n  - agents\n---\nM",
        "TaskNotes/t.md": "---\ntags:\n  - task\n  - agents\n---\nT",
        "9. Templates/n.md": "---\ntags:\n  - agents\n---\nN",
        "_mdbase/o.md": "---\ntags:\n  - agents\n---\nO",
        "none.md": "태그 없음",
    }
    for name, text in files.items():
        path = tmp_path / "v" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        os.utime(path, (1000, 1000))
    return tmp_path / "v"


def snapshot(vault: Path) -> dict[str, tuple[bytes, float]]:
    return {
        str(p.relative_to(vault)): (p.read_bytes(), p.stat().st_mtime)
        for p in vault.rglob("*.md")
    }


def retag(
    vault: Path, plan: dict, aliases: dict | None = None, write: bool = True
) -> dict:
    return ln.retag(vault, plan, vault.parent / "log", write, aliases or {})


def test_retag_changes_only_tags_and_undo_restores(tagged: Path) -> None:
    before = snapshot(tagged)
    plan = {
        "merge": {"agents": "agent"},
        "remove": {"a.md": ["rare"], "b.md": ["odd"]},
    }
    report = retag(tagged, plan)
    assert report["errors"] == []
    assert report["mismatches"] == []
    after = snapshot(tagged)
    assert after["a.md"][0].decode() == (
        "---\ntitle: A\ntags:\n  - agent\nup: x\n---\n\n#agents 본문  "
    )
    assert after["b.md"][0].decode() == (
        '---\ntags:\n  - agent\n  - "2023"\n---\nB'
    )
    changed = {p for p in before if before[p] != after[p]}
    assert changed == {
        "a.md",
        "b.md",
        "4. Archive/Leetcode/l.md",
        "armarium/m.md",
    }
    assert {mtime for _, mtime in after.values()} == {1000}
    ln.undo(Path(report["log"]))
    assert snapshot(tagged) == before


def test_retag_dry_run_reports_without_writing(tagged: Path) -> None:
    before = snapshot(tagged)
    report = retag(tagged, {"merge": {"agents": "agent"}}, write=False)
    assert report["changes"] == 3
    assert report["merged"] == {"agents": 3}
    assert report["log"] is None
    assert snapshot(tagged) == before
    assert not (tagged.parent / "log").exists()


def test_retag_also_applies_saved_aliases(tagged: Path) -> None:
    # 저장된 규칙의 남길 태그가 새 규칙에서 옛 태그가 되면 끝까지 따라간다
    plan = {"merge": {"agent": "only"}}
    assert retag(tagged, plan, {"agents": "agent"})["errors"] == []
    notes = ln.load(tagged)
    assert notes["a.md"].values("tags") == ["only", "rare"]
    assert notes["armarium/m.md"].values("tags") == ["only"]


@pytest.mark.parametrize(
    ("plan", "message"),
    [
        ({"remove": {"c.md": ["only"]}}, "모두 사라진다"),
        ({"remove": {"c.md": ["rare"]}}, "노트에 없는 태그"),
        ({"remove": {"없음.md": ["rare"]}}, "대상이 없음"),
        ({"remove": {"TaskNotes/t.md": ["agents"]}}, "건드리지 않는 폴더"),
        ({"merge": {"rare": "처음"}}, "없는 태그"),
        ({"merge": {"오타": "agent"}}, "없는 태그"),
        ({"merge": {"rare": "odd", "odd": "rare"}}, "서로"),
        ({"merge": {"rare": "task"}}, "task"),
        ({"merge": {"task": "agent"}}, "task"),
    ],
)
def test_retag_writes_nothing_when_any_error(
    tagged: Path, plan: dict, message: str
) -> None:
    before = snapshot(tagged)
    merge = {"agents": "agent"} | plan.get("merge", {})
    report = retag(tagged, {**plan, "merge": merge})
    assert message in json.dumps(report["errors"], ensure_ascii=False)
    assert report["log"] is None
    assert snapshot(tagged) == before


def test_retag_accepts_declared_new_tag(tagged: Path) -> None:
    plan = {"merge": {"rare": "처음"}, "new_tags": ["처음"]}
    assert retag(tagged, plan)["errors"] == []
    assert "처음" in (ln.load(tagged)["a.md"].values("tags") or [])


def test_retag_rejects_rule_that_contradicts_saved_one(tagged: Path) -> None:
    report = retag(tagged, {"merge": {"rare": "odd"}}, {"rare": "agent"})
    assert "저장된 규칙" in report["errors"][0]["error"]


@pytest.mark.parametrize(
    "block",
    ["tags: [agents,\n  keep]", "tags:\n  - agents # 메모", "tags: agents, b"],
)
def test_retag_skips_and_reports_tag_block_it_cannot_read(
    tagged: Path, block: str
) -> None:
    text = f"---\n{block}\n---\n"
    (tagged / "odd.md").write_text(text)
    plan = {"merge": {"agents": "agent"}}
    report = retag(tagged, plan)
    assert report["errors"] == []
    assert report["changes"] == 3
    assert report["unreadable"] == ["odd.md"]
    assert (tagged / "odd.md").read_text() == text
    report = retag(tagged, {"remove": {"odd.md": ["agents"]}})
    assert "읽을 수 없는" in report["errors"][0]["error"]


def audit(vault: Path, everything: bool = False, **plan: object) -> dict:
    return ln.audit(
        vault, plan, {"old": "agent"}, vault.parent / "log", everything
    )


def test_audit_measures_and_groups_spelling_variants(tagged: Path) -> None:
    (tagged / "d.md").write_text("---\ntags: [old, a-gent]\n---\n")
    report = audit(tagged)
    assert report["stale"] == {"old": 1}
    # agents와 agent, a-gent는 표기만 다르고 old는 이미 규칙이 있다
    assert [set(g) for g in report["similar"]] == [
        {"agent", "agents", "a-gent"}
    ]
    assert report["kinds"] == 9


def test_audit_reviews_tags_used_once_after_merge(tagged: Path) -> None:
    review = audit(tagged, merge={"agents": "agent", "odd": "rare"})["review"]
    # rare는 odd가 합쳐져 두 번 쓰이게 되므로 묻지 않는다
    assert {r["path"]: r["once"] for r in review} == {
        "b.md": ["2023"],
        "c.md": ["only"],
    }
    assert review[0]["shared"] == ["agent", "rare"]


def test_audit_skips_notes_untouched_since_last_retag(tagged: Path) -> None:
    retag(tagged, {"merge": {"agents": "agent"}})
    assert audit(tagged)["review"] == []
    os.utime(tagged / "c.md", (4e9, 4e9))
    assert [r["path"] for r in audit(tagged)["review"]] == ["c.md"]
    assert len(audit(tagged, everything=True)["review"]) == 3


def test_save_aliases_flattens_old_rules(tmp_path: Path) -> None:
    path = tmp_path / "aliases.json"
    path.write_text('{"agents": "agent"}')
    ln.save_aliases(path, {"agent": "ai-agent", "비": "rain"})
    assert json.loads(path.read_text()) == {
        "agent": "ai-agent",
        "agents": "ai-agent",
        "비": "rain",
    }
    assert "비" in path.read_text()


def test_save_aliases_keeps_file_when_rule_is_bad(tmp_path: Path) -> None:
    path = tmp_path / "aliases.json"
    path.write_text('{"agents": "agent"}')
    with pytest.raises(ln.LinkError):
        ln.save_aliases(path, {"agent": "agents"})
    assert path.read_text() == '{"agents": "agent"}'


def test_shared_alias_file_is_flat() -> None:
    aliases = ln.load_aliases(ln.ALIASES)
    assert ln.combine_aliases(aliases, {}) == aliases
