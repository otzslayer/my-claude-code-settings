"""prescan.py 단위 테스트.

검사 대상은 산문 본문뿐이다. 코드 블록, 인라인 코드, URL, frontmatter는
마스킹되어 걸리지 않는다는 것이 이 스캐너의 정밀도를 지탱하는 조건이라
그 경계를 집중해서 검사한다.
"""

from __future__ import annotations

import prescan


def cats(text: str) -> list[str]:
    return [f.category for f in prescan.scan(text)]


def test_connective_ending_comma_is_flagged() -> None:
    assert "연결어미 뒤 쉼표" in cats("데이터를 정제하고, 모델을 학습시킨다.")
    assert "연결어미 뒤 쉼표" in cats("원문이 확정해 주므로, 되살릴 수 있다.")


def test_adverbial_lead_comma_is_flagged() -> None:
    assert "부사어 뒤 쉼표" in cats("따라서, 결과는 달라진다.")


def test_bare_list_comma_is_not_flagged() -> None:
    assert cats("취향, 뉘앙스, 소신이 갈린다.") == []


def test_em_dash_and_middle_dot_are_flagged() -> None:
    assert "줄표와 가운뎃점" in cats("완성된 산출물 — 코드와 문서 — 이 쌓인다.")
    assert "줄표와 가운뎃점" in cats("코드·문서·분석을 모은다.")


def test_double_particle_is_flagged() -> None:
    assert "이중 조사 결합" in cats("긴장으로부터의 해방을 말한다.")


def test_meta_entry_is_flagged() -> None:
    assert "메타 진입" in cats("이는 병목이 사람이라는 뜻이다.")


def test_meta_entry_needs_a_word_boundary() -> None:
    assert "메타 진입" not in cats("그 도구가 쓰이는 환경을 본다.")


def test_hedging_is_flagged() -> None:
    assert "hedging" in cats("지연이 줄어드는 것으로 보인다.")


def test_progressive_is_flagged() -> None:
    assert "진행형 자동 매핑" in cats("비용이 낮아지고 있다.")


def test_translationese_particle_is_flagged() -> None:
    assert "번역투 조사구" in cats("API를 통해 값을 읽는다.")


def test_lowercase_gloss_is_flagged() -> None:
    assert "영어 병기" in cats("사실(facts)만 남긴다.")


def test_proper_noun_gloss_is_not_flagged() -> None:
    assert "영어 병기" not in cats(
        "모델 컨텍스트 프로토콜(Model Context Protocol)이다."
    )


def test_inline_wikilink_without_alias_is_flagged() -> None:
    text = "그래서 [[#서버가 그려 보내는 사용자 인터페이스]]로 UI를 다룬다."
    assert "별칭 없는 위키링크" in cats(text)


def test_wikilink_with_alias_is_not_flagged() -> None:
    text = "그래서 [[#사용자 인터페이스 | MCP Apps]]로 UI를 다룬다."
    assert "별칭 없는 위키링크" not in cats(text)


def test_list_item_wikilink_is_not_flagged() -> None:
    assert "별칭 없는 위키링크" not in cats("- [[#사용자 인터페이스]]")


def test_code_fence_is_masked() -> None:
    text = "```python\n# 정제하고, 학습시킨다\nx = 1  # a — b\n```\n"
    assert cats(text) == []


def test_tilde_fence_is_masked() -> None:
    text = "~~~python\n# 정제하고, 학습시킨다\nx = 1  # a — b\n~~~\n"
    assert cats(text) == []


def test_fence_of_the_other_marker_does_not_close_the_block() -> None:
    text = "~~~\n정제하고, 학습한다\n```\n여전히 코드 안이다 — 그렇다\n~~~\n본문이다.\n"
    assert cats(text) == []


def test_inline_code_is_masked() -> None:
    assert cats("`정제하고, 학습한다`를 쓴다.") == []


def test_link_url_is_masked() -> None:
    assert cats("[문서](https://example.com/a—b·c)를 본다.") == []


def test_frontmatter_is_masked() -> None:
    text = "---\ntitle: A — B\ntags: [x·y]\n---\n\n본문이다.\n"
    assert cats(text) == []


def test_finding_carries_line_number_and_excerpt() -> None:
    text = "첫 줄이다.\n둘째 줄을 정제하고, 학습시킨다.\n"
    (finding,) = [f for f in prescan.scan(text) if f.category == "연결어미 뒤 쉼표"]
    assert finding.line == 2
    assert "정제하고," in finding.excerpt


def test_comma_budget_compares_against_the_source() -> None:
    budget = prescan.comma_budget("가, 나, 다, 라", "a, b")
    assert budget == (3, 1)


def test_report_names_every_category_that_fired() -> None:
    report = prescan.report(
        "따라서, 값이 낮아지고 있다.", source="Therefore, it falls."
    )
    assert "부사어 뒤 쉼표" in report
    assert "진행형 자동 매핑" in report


def test_report_says_clean_when_nothing_fires() -> None:
    assert "걸린 자리 없음" in prescan.report("값이 낮아진다.", source="It falls.")


def test_polite_hedging_is_flagged() -> None:
    assert "hedging" in cats("지연이 줄어드는 것으로 보입니다.")
    assert "hedging" in cats("원인은 캐시인 듯합니다.")


def test_polite_progressive_is_flagged() -> None:
    assert "진행형 자동 매핑" in cats("작업을 실행하고 있습니다.")


def test_polite_double_passive_is_flagged() -> None:
    assert "번역투 조사구" in cats("파일이 생성되어집니다.")


def test_causal_marker_is_flagged() -> None:
    assert "인과 표지" in cats("캐시를 껐기 때문에 느려졌습니다.")


def test_nominal_ending_is_flagged() -> None:
    assert "것입니다 종결" in cats("핵심은 사람을 먼저 보는 것입니다.")


def test_light_verb_is_flagged() -> None:
    assert "수행, 진행 서술어" in cats("제거를 수행합니다.")


def test_manyak_is_flagged() -> None:
    assert "만약" in cats("만약 값이 비어 있으면 멈춥니다.")


def test_sentence_initial_connective_without_comma_is_flagged() -> None:
    assert "문장 앞 접속어" in cats("값을 읽습니다. 그러나 저장하지 않습니다.")
    assert "문장 앞 접속어" not in cats("값을 읽고 그러나 저장하지 않습니다.")


def test_structure_diff_reports_missing_parts() -> None:
    source = "# A\n\nOne [x](http://a.b).\n\n## B\n\nTwo.\n"
    translated = "# 가\n\n하나.\n\n둘.\n"
    diff = prescan.structure_diff(translated, source)
    assert diff == {"제목": (1, 2), "링크": (0, 1), "문단": (3, 4)}


def test_structure_diff_ignores_headings_inside_code() -> None:
    assert prescan.structure_diff("```\n# 주석\n```\n", "```\n# a\n# b\n```\n") == {}


def test_report_names_structure_mismatch() -> None:
    assert "제목 1/2" in prescan.report("# 가\n", source="# A\n\n# B\n")


def test_equation_sentence_is_flagged() -> None:
    assert "등식 문장" in cats("맡기는 세상은 소설이 많아지는 세상입니다.")
    assert "등식 문장" in cats("캐싱은 시점을 판단할 문제였습니다.")


def test_equation_sentence_skips_plain_endings() -> None:
    assert "등식 문장" not in cats("원인은 캐시입니다.")
    assert "등식 문장" not in cats("값이 큰 편입니다.")
    assert "등식 문장" not in cats("지금은 하나만 남았을 뿐입니다.")


def test_long_sentences_are_listed_without_counting_urls() -> None:
    long = "가" * 100 + "습니다."
    url = "[짧은 문장](http://example.com/" + "a" * 120 + ")입니다."
    assert [f.line for f in prescan.long_sentences(f"{url}\n\n{long}")] == [3]


def test_long_sentences_are_reported() -> None:
    assert "긴 문장 1건" in prescan.report("가" * 100 + "습니다.", source="A.")


def frames(text: str) -> list[str]:
    return [f.category for f in prescan.source_frames(text)]


def test_hypothetical_frame_spans_the_whole_sentence() -> None:
    found = frames(
        "Suppose you're worried about AI because you think this gives power, "
        "not (like me) because you find it unpleasant."
    )
    assert found == ["가정, 인식 동사, 부정과 초점"]


def test_stance_verb_is_listed() -> None:
    assert frames("In particular, I think that the question is about power.") == [
        "인식 동사"
    ]


def test_attribution_verb_with_that_clause_is_listed() -> None:
    assert frames(
        "Note that this plan does not involve convincing your manager that "
        "you need projects."
    ) == ["귀속"]


def test_mid_sentence_colon_and_degree_adverb_are_listed() -> None:
    assert frames(
        "The contrary view is this, which I find woefully unconvincing: "
        "Pangram does report false positives."
    ) == ["정도 부사, 쌍점"]


def test_each_sentence_is_one_finding() -> None:
    text = "You should love it if you hate AI. Probably not. The cache works."
    found = prescan.source_frames(text)
    assert [f.category for f in found] == ["조건", "추측 부사"]


def test_sentence_initial_condition_is_not_listed() -> None:
    # 문장 앞 조건절은 한국어에서도 앞에 남아 나눠도 잘리지 않는다.
    assert frames("If you hate AI, shouldn't you love a tool that unmasks it?") == []


def test_hypothetical_needs_to_open_the_sentence() -> None:
    assert frames("It's hard to imagine anything else.") == []
    assert frames("Imagine you run a team of ten.") == ["가정"]


def test_headings_have_no_frame() -> None:
    assert frames("# Who gets to decide if something is written by AI?") == []


def test_plain_sentence_has_no_frame() -> None:
    assert frames("The cache stores embeddings for later queries.") == []


def test_source_frames_skip_code() -> None:
    assert frames("```\nif ready:\n    suppose()\n```\n") == []


def test_report_lists_source_frames_for_the_fidelity_check() -> None:
    report = prescan.report("값이 낮아진다.", source="I think it falls.")
    assert "원문의 틀 1문장" in report
    assert "원문 L1" in report


def intensifiers(text: str) -> list[str]:
    return [f.excerpt for f in prescan.intensifiers(text)]


def test_intensifier_is_listed_once_per_line() -> None:
    hits = prescan.intensifiers("잘되길 바라고 있을 뿐입니다. 정말 곤란합니다.\n")
    assert [(f.category, f.line) for f in hits] == [("강조어", 1), ("강조어", 1)]


def test_each_intensifier_word_is_caught() -> None:
    text = (
        "확인할 필요조차 느끼지 않습니다.\n"
        "절대로 하지 않습니다.\n"
        "결코 쉽지 않습니다.\n"
        "한 번도 읽지 않았습니다.\n"
        "충분히 빠릅니다.\n"
    )
    assert len(intensifiers(text)) == 5


def test_not_only_is_not_an_intensifier() -> None:
    assert intensifiers("속도뿐만 아니라 비용도 줄었습니다.\n") == []


def test_intensifiers_skip_code() -> None:
    assert intensifiers("```\n정말 = 1\n```\n`뿐`을 씁니다.\n") == []


def test_report_lists_intensifiers_for_the_fidelity_check() -> None:
    out = prescan.report("이것뿐입니다.\n", "That's all.\n")
    assert "번역문의 강조어 1곳" in out
    assert "L1" in out


def test_hamurosseo_is_not_a_candidate() -> None:
    assert cats("정렬함으로써 빨라집니다.") == []


def test_repeated_gloss_is_flagged_from_the_second_time() -> None:
    text = "정상 경로(happy path)를 봅니다.\n\n정상 경로(happy path)는 짧습니다.\n"
    hits = [f for f in prescan.scan(text) if f.category == "되풀이한 영어 병기"]
    assert [f.line for f in hits] == [3]


def test_repeated_uppercase_gloss_is_flagged() -> None:
    text = "서비스 수준 목표(SLO)를 정합니다. 서비스 수준 목표(SLO)를 봅니다.\n"
    assert "되풀이한 영어 병기" in cats(text)


def test_different_glosses_are_not_repeats() -> None:
    text = "정상 경로(happy path)와 기준 저장소(system of record)입니다.\n"
    assert "되풀이한 영어 병기" not in cats(text)


def test_report_lists_repeated_glosses() -> None:
    text = "정상 경로(happy path)입니다. 정상 경로(happy path)입니다.\n"
    assert "되풀이한 영어 병기 1건" in prescan.report(text, source="A.")


def test_untranslated_heading_is_flagged() -> None:
    text = "# 시작\n\n## The Decision Tree\n\n본문입니다.\n"
    hits = [f for f in prescan.scan(text) if f.category == "한글 없는 제목"]
    assert [(f.line, f.excerpt) for f in hits] == [(3, "## The Decision Tree")]


def test_code_comment_is_not_an_untranslated_heading() -> None:
    assert "한글 없는 제목" not in cats("```bash\n# install first\n```\n")


def test_colon_after_a_sentence_ending_is_flagged() -> None:
    assert "문장 뒤 쌍점과 쌍반점" in cats("이유는 단순합니다: 캐시가 없습니다.")


def test_semicolon_is_flagged() -> None:
    assert "문장 뒤 쌍점과 쌍반점" in cats("값은 큽니다; 비용도 큽니다.")


def test_label_colon_is_not_flagged() -> None:
    assert cats("- **비용**: 요청마다 냅니다.\n- 비용: 요청마다 냅니다.") == []


def test_weak_certainty_words_are_listed() -> None:
    assert frames("The cache may help.") == ["가능성"]
    assert frames("Latency seems to drop.") == ["가능성"]
    assert frames("Small teams tend to skip this.") == ["가능성"]


def test_frequency_and_scope_words_are_listed() -> None:
    assert frames("The job sometimes stalls.") == ["빈도와 범위"]
    assert frames("Only two teams use it.") == ["빈도와 범위"]
    assert frames("The gap was at least 3%.") == ["빈도와 범위"]


def test_noun_label_ending_like_a_sentence_is_not_flagged() -> None:
    assert cats("- 필요: 토큰\n- 중요: 먼저 읽습니다.\n개요:\n") == []


def test_colon_after_a_bold_sentence_is_flagged() -> None:
    assert "문장 뒤 쌍점과 쌍반점" in cats("**이유는 단순합니다**: 캐시가 없습니다.")


def test_repeated_gloss_after_latin_bold_or_with_digits_is_flagged() -> None:
    for gloss in (
        "SLO(Service Level Objective)",
        "**경로**(happy path)",
        "모델(GPT-4)",
    ):
        assert "되풀이한 영어 병기" in cats(f"{gloss}입니다. {gloss}입니다.")


def test_function_call_is_not_a_gloss() -> None:
    assert "되풀이한 영어 병기" not in cats("값(x)입니다. 값(x)입니다.")


def test_month_of_may_is_not_a_certainty_word() -> None:
    assert frames("We shipped it in May 2024.") == []


def test_negated_and_impersonal_certainty_words_are_listed() -> None:
    assert frames("It appears that the cache is cold.") == ["가능성"]
    assert frames("We couldn't reproduce it.") == ["가능성"]


def test_belief_of_someone_else_is_listed() -> None:
    assert frames("The auditor believed two things about the log.") == ["인식 동사"]
    assert frames("Our tools assume the disk is empty.") == ["인식 동사"]
    assert frames("Some change that reviewers think is risky.") == ["인식 동사"]


def test_become_ending_is_flagged() -> None:
    assert "-게 되다" in cats("아침마다 로그를 열어 보게 됩니다.")
    assert "-게 되다" in cats("그때부터 테스트를 쓰게 됐습니다.")
    assert "-게 되다" not in cats("그렇게 되돌리면 안전합니다.")
