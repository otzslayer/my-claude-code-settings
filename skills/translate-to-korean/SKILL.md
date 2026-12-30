---
name: translate-to-korean
description: 영어 마크다운을 자연스러운 한국어로 옮긴다. 사용자가 `/translate-to-korean <input_file> [--output <path>] [말투]`로 명시적으로 부를 때만 연다.
disable-model-invocation: true
---

# translate-to-korean

영어 마크다운, 텍스트 문서를 한국어로 옮긴다. 번역은 이 세션의 **당신(Claude)**이 직접 하고 외부 API는 부르지 않는다. 파일을 받으면 묻지 않고 끝까지 번역한다. 한 폴더의 문서 여러 편을 맡았으면 `references/batch-mode.md`를 먼저 읽는다.

## 인자

- 첫 위치 인자 = **입력 파일 경로**(필수). 없거나 존재하지 않으면 멈추고 무엇이 빠졌는지 알린다.
- `--output <path>` / `-o <path>` = 출력 경로. 생략하면 **입력 파일을 제자리에서 덮어쓴다.** Obsidian Vault 밖이고 버전 관리도 되지 않는 파일이면 되돌릴 방법이 없다고 먼저 알린다.
- 나머지 말은 사용자가 바라는 **말투**다. 있으면 2단계의 판단보다 우선한다.

## 작업 흐름

`<skill>`은 이 파일이 있는 폴더, `<scratch>`는 scratchpad 아래 `translate-to-korean/<파일명>/`이다.

### 1. 읽기

한 응답에 함께 부른다.

- 입력 파일, `<skill>/references/principles.md`, `<skill>/references/terminology.md`를 `Read`
- 용어 후보 조회: `python3 ~/.claude/skills/translate-to-korean/assets/translation_memo.py lookup <input_file>`

`references/check.md`는 초벌을 저장한 뒤에 읽는다. 번역하는 동안에는 원칙과 글 갈래의 문서만 곁에 둔다.

조회 결과는 후보다. `terminology.md`의 "사용자 지정과 메모장"에 따라 채택하거나 버린다. 어형이 달라 놓친 표기는 `lookup --term <표기>`로 따로 묻는다.

### 2. 의뢰서 쓰기

원문을 끝까지 읽고 `<scratch>/brief.md`에 짧게 적는다.

- **독자와 목적**: 누가 왜 읽는 글인가
- **글 갈래**: `에세이`(저자가 겪은 일과 습관을 1인칭으로 말하는 글), `논객 글`(저자가 자기 의견을 내세워 독자를 설득하는 글), `그 밖의 글`(기술 글, 연구 글, 안내서, 참조 문서) 가운데 하나. 기술을 다뤄도 의견이나 경험이 중심이면 앞의 두 갈래이고, 1인칭이 나와도 방법이나 결과를 설명하는 글이면 `그 밖의 글`이다
- **말투**: 저자가 독자에게 어떻게 말하는지 보고 한 줄로 정한다(예: `독자에게 말을 거는 안내 글. 권하는 문장은 '-세요'`). 어휘의 격식도 여기에 맞춘다
- **효과가 걸린 대목**: 농담, 되풀이, 여운, 글 전체에 이어지는 비유, 독자에게 거는 말의 위치
- **용어**: 새로 정했거나 후보에서 고른 기술 용어와 개념어. 원문에 그 용어의 파생어(`un-`, `mis-`, `-ed`)가 나오면 `terminology.md`의 "설명하는 자리"대로 풀어 쓸 말도 함께 적는다(예: `grounding` 그라운딩, `ungrounded` 근거 없는)

번역하기 전에 글 갈래에 맞는 문서 하나를 `Read`한다. `에세이`와 `논객 글`은 `<skill>/references/essay.md`, `그 밖의 글`은 `<skill>/references/technical.md`다.

### 3. 번역하기

문장을 하나씩 옮기지 말고 문단의 생각을 파악한 뒤 한국어 문단으로 쓴다. 약 200,000자까지는 한 번에 번역하고, 더 길면 H2 단위로 나눠 용어와 말투를 이어 간다.

- 코드, URL, 마크다운 구조, 각주 표지, 위키링크 대상, frontmatter는 그대로 둔다. 본문의 제목은 모두 번역한다.
- `--output`이 없으면 원문을 먼저 `<scratch>/source.md`로 복사한다.
- `Write`로 출력 파일에 번역문만 저장하고 곧바로 `<scratch>/draft.md`로 복사한다.

### 4. 고쳐 쓰기

```bash
python3 <skill>/assets/prescan.py <출력경로> --source <원문경로>
```

`<원문경로>`는 입력 파일이다. 제자리에서 덮어썼으면 `<scratch>/source.md`를 쓴다. 스캐너를 돌리고 `<skill>/references/rewrite-worker.md`를 `Read`한 뒤 그 지침대로 워커에게 **한 번** 맡긴다.

### 5. 원문 대조

`<skill>/references/check.md`와 고친 번역문을 `Read`한다. check.md 2부대로 원문과 맞춰 보고 뜻이 어긋난 곳만 고친다. 워커의 "원문 대조 지적"도 함께 본다.

### 6. 메모장 기록

```bash
python3 ~/.claude/skills/translate-to-korean/assets/translation_memo.py record --doc <문서파일명> \
  '[{"term":"ReAct","ko":"ReAct","context":"LLM 에이전트의 추론-행동 반복 프롬프팅 기법"}]'
```

새로 정했거나 채택한 **기술 용어와 고유 명사**만 남긴다. 비유, 관용구, 일반 낱말, 저자의 개념어는 사용자가 지정했을 때만 남긴다. `context`에는 다음 글에서 같은 뜻인지 가릴 수 있게 이 글의 쓰임을 적는다. 남길 것이 없으면 건너뛴다.

### 7. 보고

번역문은 대화창에 출력하지 않는다.

```
✓ Translated → <output_path>
  · 말투: <2단계에서 정한 한 줄>
  · 고친 곳: 고쳐 쓰기 <n>, 원문 대조 <n>
  · 구조: <일치 | 어긋난 항목과 이유>
  · 메모장: 채택 <n>, 기록 <n>
```

바로 아래에 `terminology.md`의 "검토할 번역어"대로 표를 붙인다. 대안은 하나 이상 적는다. 올릴 것이 없으면 `검토할 번역어: 없음`이라고 적는다.

| 원문 | 번역어 | 고른 이유 | 대안 |
|---|---|---|---|
| held-out set | 홀드아웃 세트 | ML 실무에서 음차가 우세 | 비공개 평가 세트 |

사용자가 번역어를 바꾸면 본문을 고치고 `terminology.md`의 같은 절에 따라 메모장에 남긴다.

도중에 멈춰야 하면 어디까지 했고 무엇이 남았는지 알린다.
