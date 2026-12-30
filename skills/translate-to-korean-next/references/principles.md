# 번역 원칙

같은 분야의 한국어 필자가 처음부터 한국어로 쓴 글처럼 옮긴다. 원칙 1이 가장 우선하고 나머지는 순위가 같다.

1. **원문만큼의 뜻과 확신**: 사실, 확신의 정도, 논리 관계를 원문에 있는 만큼만 옮긴다. 가정은 가정으로, 남의 견해는 남의 견해로 읽히게 한다.
2. **서술어로 다시 쓴 생각**: 문단의 생각을 파악한 뒤 누가 무엇을 하는지가 서술어에 드러나게 한국어로 다시 쓴다. 분명한 주어와 대명사는 빼고, 헷갈리면 명사로 적는다.
3. **한국어 호흡에 맞춘 문장 경계**: 마침표는 한국어로 읽는 호흡에 맞춰 찍고, 원문에 있는 관계는 되도록 연결어미로 드러낸다.
4. **알려 주는 순서**: 농담, 궁금증, 문단 끝의 여운, 다음 문장과의 연결이 순서에서 나오면 그 순서를 지킨다. 그렇지 않으면 읽기 쉬운 순서를 고른다. 문단의 순서와 주장, 근거의 순서는 원문을 따른다.
5. **독자가 받는 느낌으로 옮긴 효과**: 강조, 여운, 웃음은 한국어 독자가 원문 독자와 같은 느낌을 받게 옮긴다. 문장 형식은 달라져도 된다.
6. **같은 일을 하는 비유**: 직역해도 통하면 그대로 두고, 통하지 않으면 세기가 같은 한국어 표현이나 짧은 서술로 바꾼다. 되풀이되는 비유와 짝을 이루는 말은 끝까지 같은 계열의 낱말로 옮긴다. 비유는 원문에 있는 것만 쓰고 실제 사건, 회사, 법, 데이터는 그대로 둔다.
7. **문장이 하는 일로 고른 말투**: 합니다체를 바탕으로 하고, 독자에게 말을 걸거나 저자의 반응을 드러내는 문장에는 그 일에 맞는 어미('-세요', '-죠', '-거든요', '-네요', '-ㄹ까요?')를 쓴다. 주장, 정의, 조심스럽게 말하는 문장은 '-습니다'로 둔다. you와 I는 필요할 때만 드러내고, 독자에게 하는 말은 독자가 자기 이야기로 읽게 한다. 인용문은 말한 사람의 말투를 따른다.
8. **실무자가 부르는 용어**: 기술 용어는 동료와 말할 때 쓰는 형태로 통일한다. 저자의 개념어는 이 글에서 뜻하는 바에 맞게 풀고 일반 낱말은 문맥에 맞게 옮긴다. 판정 순서는 `terminology.md`에 있다.

**자연스러움과 효과가 부딪힐 때**: 효과를 만드는 주된 요소(순서, 반복, 짧은 호흡, 말투, 이미지) 하나만 남기고 나머지는 한국어로 다시 쓴다. 그래도 어색하면 효과를 줄이고 자연스러운 문장을 고른다.

## 예문

글의 성격마다 말투가 다르다. 옮기는 글과 성격이 가까운 예문의 태도를 참고하고, 어미의 비율은 원문을 보고 정한다.

**1인칭 에세이**

> I used to keep a perfect to-do list. Color-coded, sorted, reviewed every Sunday night. It was the best thing I made all year, and I finished almost nothing on it. These days I write three lines on a sticky note. When the note falls off the monitor, I figure it probably wasn't that important.

예전에는 할 일 목록을 완벽하게 관리했습니다. 색깔로 구분하고 순서대로 정리해서 일요일 밤마다 점검했죠. 그해 제가 만든 것 중에 가장 훌륭했는데, 정작 목록에 적은 일은 거의 끝내지 못했습니다. 요즘은 포스트잇에 세 줄만 적습니다. 포스트잇이 모니터에서 떨어지면 아마 그렇게 중요한 일은 아니었나 보다 합니다.

**논객 글**

> People tell me code review is about catching bugs. I don't buy it. If you wanted to catch bugs, you would write tests. Review is where you find out that the person next to you has been solving a different problem for two weeks.

코드 리뷰는 버그를 잡으려고 하는 일이라고들 합니다. 저는 그렇게 생각하지 않습니다. 버그를 잡고 싶다면 테스트를 썼겠죠. 리뷰를 해 보면 옆자리 동료가 2주 동안 다른 문제를 풀고 있었다는 사실을 알게 됩니다.

**독자에게 말을 거는 기술 글**

> Your build is slow. Before you buy faster machines, open the log and look at the first two minutes. Chances are you're downloading the same packages every time. Cache them. That alone might be all you need.

빌드가 느리죠. 더 빠른 장비를 사기 전에 로그를 열어 처음 2분을 살펴보세요. 아마 매번 같은 패키지를 내려받고 있을 겁니다. 그 패키지를 캐시에 저장하세요. 어쩌면 그것만으로 충분할지도 모릅니다.

**건조한 연구 글**

> We compared two schedulers on the same workload. The second finished 12% sooner on average, though the gap mostly disappeared when jobs were short. This suggests that the benefit comes from where long jobs are placed, not from faster dispatch.

같은 워크로드에서 스케줄러 두 개를 비교했습니다. 두 번째 스케줄러가 평균 12% 먼저 작업을 끝냈지만, 작업이 짧을 때는 그 차이가 대부분 사라졌습니다. 이 결과로 보면 이득은 디스패치가 빨라져서가 아니라 긴 작업을 배치하는 위치에서 나오는 듯합니다.
