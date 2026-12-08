# sketch-diagram

블로그 글 · 문서 · 발표 자료에 넣을 **손그림(화이트보드) 스타일 다이어그램**을 `.svg` 파일 하나로 만든다. 한글도 손글씨로 그린다.

![배포 전후 비교: 검토는 사람이, 실행은 파이프라인이 맡는다](examples/before-after.svg)

## 왜 만들었나

손그림 스타일 그림은 "대략 이런 구조"라는 느낌을 주고 글과 잘 어울린다. 이런 그림은 보통 Excalidraw로 직접 그리거나, CLI와 헤드리스 브라우저로 변환해서 만든다. 하지만 에이전트가 쓰기에는 둘 다 무겁다. 패키지를 설치하고 브라우저를 띄워야 하며, 한글 손글씨 글꼴은 첫 실행 때 네트워크에서 받아 온다.

이 스킬은 그 과정을 스킬 안의 Node 스크립트 하나로 대신한다. 장면을 JSON으로 적으면 흔들린 선과 손글씨 글자로 SVG를 그린다. 외부 패키지, 브라우저, 네트워크가 필요 없다.

## 무엇을 해주나

- 상자 · 타원 · 화살표 · 글자 · 번호 배지를 장면 JSON으로 적는다 → [references/scene-format.md](references/scene-format.md)
- 영문은 Excalifont, 한글은 Gaegu Bold(KS X 1001 2,350자)로 쓴다. 글자는 윤곽선(path)으로 들어가므로 SVG를 어디에 올려도 똑같이 보인다.
- 선은 rough.js와 같은 방식으로 흔든다. seed를 고정하므로 같은 장면은 언제나 같은 SVG가 된다.
- 넘친 라벨 · 캔버스 밖 · 겹친 상자 · 상자를 뚫는 화살표 · 글리프가 없는 글자를 스크립트가 먼저 잡는다.

예시: 전후 비교 [한글](examples/before-after.json) · [English](examples/before-after-en.json), 번호 단계 [한글](examples/numbered-flow.json) · [English](examples/numbered-flow-en.json)

![Before and after: people review, the pipeline runs](examples/before-after-en.svg)

![주문이 들어와 출고되기까지](examples/numbered-flow.svg)

## 어떻게 쓰나

`npx skills add zaehorang/horang-skills --skill sketch-diagram` → [설치](../docs/install.md)

> 이 아키텍처를 손그림 스타일 다이어그램으로 그려줘
> 배포 방식 바뀐 걸 before/after 그림으로, Excalidraw 느낌으로

절차는 [SKILL.md](SKILL.md)에 있다.

## 설계에서 정한 것

- **의존성 없음.** TrueType · WOFF2 읽기, 글자 → 윤곽선 변환, 흔들린 선을 모두 `scripts/`에 직접 구현했다(Node 표준 라이브러리의 zlib만 씀).
- **글꼴이 아니라 윤곽선을 넣는다.** 글꼴을 SVG에 심으면 잘라 내는(subset) 도구가 필요하다. 쓰인 글자의 윤곽선만 `<defs>`에 한 번씩 넣고 `<use>`로 재사용한다.
- **좌표는 사람이(에이전트가) 정한다.** 자동 배치는 깔끔하지만 "강조할 것을 어디에 둘지"를 정하지 못한다. 대신 검사가 겹침과 넘침을 잡는다.
- **한글은 2,350자.** Gaegu가 KS X 1001 범위만 담고 있다. 드문 글자는 검사가 error로 알린다.

## 한계

- 한글이 많을수록 파일이 커진다. 한글 예시는 100~130KB, 영문 예시는 50~60KB다. Excalidraw의 글꼴 subset 방식(20~40KB)보다 크다.
- 곡선 화살표, 손글씨 채움(빗금)은 아직 없다. 채움은 단색만 된다.
- 움직이는 그림은 [`animated-svg-diagram`](https://github.com/zaehorang/horang-skills/pull/58)의 몫이다.

## 테스트 돌리는 법

```bash
node tests/run_tests.mjs
```

같은 장면이 같은 SVG를 내는지, 커밋된 예시 SVG가 지금 스크립트의 결과와 같은지, 글꼴에서 한글 · 라틴 윤곽선을 읽는지 확인한다. template에 변형을 가해 검사가 넘친 라벨 · 캔버스 밖 · 없는 id · 글리프 없는 글자 같은 error와 겹침 · 뚫는 화살표 같은 warning을 잡는지도 본다. Node 표준 라이브러리만 쓴다.

## 글꼴 라이선스

Excalifont와 Gaegu는 모두 SIL Open Font License 1.1이다 → [assets/fonts/README.md](assets/fonts/README.md)
