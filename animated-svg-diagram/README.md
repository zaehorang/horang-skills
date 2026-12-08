# animated-svg-diagram

블로그 글 · 문서 · 발표 자료에 넣을 **계속 움직이는 다이어그램**을 JS 없는 `.svg` 파일 하나로 만든다.

**예시:** [OSI 7계층](https://zaehorang.github.io/horang-skills/animated-svg-diagram/examples/osi-7-layer.svg) — 보낼 때 헤더가 붙고, 받을 때 역순으로 빠진다 · [기본 템플릿](https://zaehorang.github.io/horang-skills/animated-svg-diagram/assets/template.svg)

![OSI 7계층 — 보낼 때 헤더가 붙고, 받을 때 역순으로 빠진다](examples/osi-7-layer.svg)

## 왜 만들었나

처리 흐름 · 단계 전환 · 타이밍처럼 시간에 따라 바뀌는 개념은 정적인 그림 한 장으로는 잘 전달되지 않는다. GIF는 화질이 깨지고 용량이 크며, 영상은 글 속에 자연스럽게 들어가지 않는다. 인터랙티브 페이지는 블로그 본문에 넣을 수 없다. SVG는 `<img>` 태그나 마크다운 이미지로 넣기만 해도 선명하게, 끝없이 반복 재생된다.

## 무엇을 해주나

- 그림 한 장에 주장 한 문장. 그 문장이 그림 제목과 `alt`가 된다.
- 멈춰 있어도 읽히는 정적 그림을 먼저 그리고, 시간에 따라 변하는 것만 그 위에서 움직인다.
- 흐름 · 단계 · 토큰 이동 · 카드 스택 · 타임라인 · 전후 비교 · 분배, 이렇게 9가지 애니메이션 패턴을 바로 붙여 쓸 수 있는 조각으로 둔다 → [references/patterns.md](references/patterns.md)
- 색은 뜻(중립 · 완료 · 현재 · 주의 · 문제)으로만 쓰고, 템플릿 하나로 톤을 맞춘다 → [assets/template.svg](assets/template.svg)

## 어떻게 쓰나

`npx skills add zaehorang/horang-skills --skill animated-svg-diagram` → [설치](../docs/install.md)

> TCP 3-way handshake를 움직이는 다이어그램으로 만들어줘
> gif 말고 블로그에 넣을 계속 움직이는 설명 그림

절차는 [SKILL.md](SKILL.md)에 있다.

## 설계에서 정한 것

- **`<img>` 안에서 도는 것만 쓴다.** CSS `@keyframes`와 SMIL만 쓴다. `<img>` 속 SVG에서는 script · hover · 외부 폰트가 동작하지 않으므로 처음부터 쓰지 않는다.
- **마스터 루프 하나.** 서로 맞물려야 하는 움직임은 모두 한 주기의 약수로 맞춘다. 그래야 몇 바퀴를 돌아도 어긋나지 않는다.
- **읽을 시간을 준다.** 한 바퀴는 4–10초가 기본이고, 단계가 10개 이상이면 14초까지 늘린다. 단계 캡션은 한 줄 6단어 이하로 쓰고, 단계마다 단어 수 × 0.25초 이상(최소 0.8초, 핵심 단계는 1.5초 이상) 머문다. 긴 설명은 그림이 아니라 본문 글로 옮긴다.
- **휴대폰 폭에서도 읽힌다.** 폭 920짜리 그림은 390px 화면에서 0.42배로 줄어든다. 읽어야 하는 글자는 390px에서 11px 이상, 곧 SVG 단위 26 이상으로 둔다. 다 담기지 않으면 세부 설명을 본문으로 옮기거나, 좁은 폭용 그림을 따로 만들거나, 그림을 둘로 나눈다.
- **조용히 깨지는 것은 스크립트로 잡는다.** SMIL은 `values`와 `keyTimes` 개수가 하나만 틀려도 에러 없이 그 애니메이션만 멈춘다. `scripts/check-svg.mjs`가 이런 실수와 `<img>`에서 동작하지 않는 요소를 먼저 잡고, 그다음 브라우저로 렌더를 확인한다.
- **움직임은 줄일 수 있게 한다.** 움직이는 오버레이는 모두 `.motion` 그룹에 넣고, `prefers-reduced-motion`이 켜지면 통째로 숨긴다. 정적 그림만으로 방향과 변화 요약이 읽힌다.

## 한계

- 클릭이나 hover로 조작하는 그림은 만들 수 없다. 조작이 필요하면 [`mechanism-explainer`](../mechanism-explainer)를 쓴다.
- SVG를 PNG로 바꿔 버리는 플랫폼에 올리면 움직임이 사라진다. 그런 곳에는 화면을 녹화한 mp4를 쓴다.
- 좌표는 손으로 잡는다. 자동 레이아웃은 없다.

## 테스트 돌리는 법

```bash
node tests/run_tests.mjs
```

`assets/template.svg`와 `references/patterns.md`의 조각(공통 규칙 1개 + 패턴 9개)이 통과하는지 확인한다. template에 변형을 가해 `scripts/check-svg.mjs`가 잡아야 할 것(xmlns · viewBox 누락, values · keyTimes · keySplines 개수 불일치, script · 외부 리소스, 깨진 XML)을 잡는지, 경고만 할 것(루프와 어긋난 dur, reduced-motion 누락 · `.motion` 밖의 SMIL · CSS 애니메이션, 14 미만 글자)은 통과시키는지 본다. Node 표준 라이브러리만 쓴다. XML 검사는 `xmllint`가 있을 때만 돈다.
