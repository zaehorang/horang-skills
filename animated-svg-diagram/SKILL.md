---
name: animated-svg-diagram
description: "블로그 글·문서·발표 자료에 넣을 '계속 움직이는 다이어그램'을 JS 없는 애니메이션 SVG 파일 하나로 만든다. 처리 흐름, 단계 전환, 타이밍 차이, 전후 비교처럼 시간에 따라 변하는 개념을 그림으로 설명할 때 사용. '움직이는 다이어그램 만들어줘', '애니메이션 SVG', '인프랩 기술 블로그 같은 그림', 'gif 말고 계속 움직이는 설명 그림' 같은 요청."
---

# Animated SVG Diagram

결과물은 **`.svg` 파일 하나**. `<img>`나 마크다운 이미지로 넣기만 해도 끝없이 반복 재생된다. 움직임은 파일 안의 CSS `@keyframes`와 SMIL(`<animate>`, `<animateTransform>`)만으로 만든다. GIF, mp4, canvas, JS 라이브러리는 쓰지 않는다.

## 1. 그리기 전에 정할 것

- **그림 한 장 = 주장 한 문장.** 그 문장을 그림 제목으로 쓴다. 주장이 둘이면 ①, ② 섹션으로 나누거나 그림을 두 장으로 나눈다.
- **멈춰 있어도 읽혀야 한다.** 상자·화살표·라벨만으로 내용이 전달되는 정적 그림을 먼저 완성하고, 애니메이션은 그 위에 얹는 오버레이로만 쓴다.
- **시간에 따라 변하는 것만 움직인다.** 장식용 움직임은 넣지 않는다. 한 그림에 움직임 종류는 2~3개까지.

| 설명하려는 것 | 패턴 (`references/patterns.md`) |
|---|---|
| 데이터가 한 방향으로 계속 흐른다 | 1. 레일 위의 점, 2. 흐르는 점선 |
| 지금 몇 번째 단계인지 | 3. 하이라이트 링, 4. 숫자·라벨 바꿔 끼우기 |
| 항목 하나가 상태를 차례로 거친다 | 5. 칸을 옮겨 다니는 토큰 |
| 쌓인 카드·큐가 한 칸씩 밀린다 | 6. 카드 스택 |
| 언제 무슨 일이 일어나는지 (타임라인) | 7. 재생 헤드와 켜지는 점 |
| 바뀌기 전과 후 | 8. 교차 페이드 |
| 여러 개가 목적지로 나뉘어 들어간다 | 9. 목적지로 날아가기 |

## 2. `<img>` 속 SVG의 제약

- `<script>`, 이벤트 속성, hover 같은 인터랙션은 동작하지 않는다.
- 외부 폰트·이미지·CSS는 불러오지 못한다. 글꼴은 시스템 폰트 스택, 그림은 전부 파일 안의 도형으로.
- 루트에 `xmlns`와 `viewBox`가 반드시 있어야 한다. `xlink:href`를 쓰면 `xmlns:xlink`도 선언한다.
- 글자는 `<text>`만 쓴다. 자동 줄바꿈이 없으므로 긴 문장은 `<text>` 여러 줄로 직접 나눈다.

## 3. 스타일

`assets/template.svg`의 값을 그대로 쓴다.

- 캔버스: `viewBox="0 0 920 H"` (H는 300~440), 맨 아래에 흰 배경 `<rect>`. 바깥 여백 20.
- 글자: 기본 14, 섹션 제목 15 굵게 `#111827`, 상자 제목 600, 상자 부제 12 `#4B5563`, 설명 문장 12~13 `#6B7280`. 10 미만은 쓰지 않는다.
- 상자: `rx="8"`, 테두리 `#374151` 1.5. 화살표·연결선 `#4B5563` 1.5. 비어 있거나 가상의 자리는 `stroke-dasharray="5 4"`.
- 색은 뜻으로만 쓴다. 옅은 채움 + 진한 테두리/글자 조합.

| 뜻 | 채움 | 강조 | 글자 |
|---|---|---|---|
| 중립 | `#F9FAFB` `#F3F4F6` `#E5E7EB` | `#9CA3AF` | `#111827` |
| 정상·해결·완료 | `#ECFDF5` `#D1FAE5` | `#10B981` | `#065F46` |
| 현재 위치·활성 | `#EFF6FF` `#DBEAFE` | `#3B82F6` | `#1D4ED8` |
| 대기·주의 | `#FFFBEB` `#FEF3C7` | `#F59E0B` | `#B45309` |
| 문제·수정 전 | `#FEF2F2` `#FEE2E2` | `#DC2626` | `#991B1B` |
| 항목 구분용 | `#DDD6FE` `#FBCFE8` | `#8B5CF6` `#EC4899` | |

## 4. 타이밍 규칙

- **마스터 루프 하나**(4~10초)를 정하고, 서로 맞물려야 하는 애니메이션의 `dur`은 모두 그 약수로 둔다. 예: tick 1.2초 × 5단계 = 6초.
- 한 tick 안에서 **이동 약 40%, 정지 약 60%**. 이동 구간 easing은 `keySplines="0.4 0 0.2 1"`, 정지 구간은 `0 0 1 1`.
- 단계가 딱 바뀌는 것(링, 숫자, 색)은 `calcMode="discrete"`, 위치 이동은 `calcMode="spline"`.
- 같은 동작을 여러 개가 엇갈려 하려면 `begin="-1.2s"`, `animation-delay: -2s`처럼 **음수 시작값**을 쓴다. 로드 순간부터 이미 돌고 있는 상태가 된다.
- 루프 이음매: 처음 값과 끝 값을 같게 하거나, `opacity`가 0인 동안 시작 위치로 순간이동시킨다.
- 실제보다 빠르게 돌리면 그림 안에 `데모용으로 빠르게 재생 (실제 주기는 5초)` 같은 라벨을 붙인다.
- CSS는 단순 반복(점 흐름, 점선)에 쓰고 `@media (prefers-reduced-motion: reduce)`로 끈다. 속성값(`x`, `r`, `fill`)을 바꾸거나 멈춤이 섞인 다단계 동작은 SMIL로 쓴다. CSS `transform`은 `translate`만 쓰고, 확대·축소는 6번 패턴처럼 중심이 x=0인 도형을 SMIL `scale`로 감싼다.
- SMIL은 틀려도 에러 없이 그 애니메이션만 멈춘다. `values` 개수 = `keyTimes` 개수, `keySplines` 개수 = 그보다 1 적게, `keyTimes`는 0에서 시작하고 `discrete`가 아니면 1로 끝난다.

## 5. 작업 순서

1. `assets/template.svg`를 산출물을 둘 폴더에 `<주제>.svg`로 복사해 시작한다. 좌표는 손으로 계산해 정수로 맞춘다.
2. 같은 모양이 3개 넘게 반복되면 손으로 쓰지 말고 짧은 스크립트(JS 템플릿 문자열 등)로 생성한다. `keyTimes`는 `(시각 / 루프).toFixed(4)`.
3. `node scripts/check-svg.mjs <파일>` 실행. error는 모두 고친다.
4. 브라우저로 실제 렌더를 확인한다. 빈 페이지에 아래 코드를 실행해 SVG를 `<img>`(실제로 쓰일 모습)와 인라인(크기 측정용) 두 방식으로 띄운다. `svg`에는 파일 내용을 문자열로 넣는다.

```js
document.body.innerHTML = '<img id="as-img" style="display:block"><div id="inline" style="position:absolute;left:0;top:0;visibility:hidden"></div>';
document.body.style.cssText = 'margin:0;background:#fff';
document.getElementById('as-img').src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
document.getElementById('inline').innerHTML = svg;
```

0.5초 뒤 아래 코드로 검사한다. `loaded`가 true, `outside`가 빈 배열이어야 한다.

```js
const root = document.querySelector('#inline svg');
const [, , W, H] = root.getAttribute('viewBox').split(/\s+/).map(Number);
const outside = [...root.querySelectorAll('text')].filter((t) => { const b = t.getBBox(); return b.x < 0 || b.y < 0 || b.x + b.width > W || b.y + b.height > H; }).map((t) => t.textContent.trim());
({ loaded: document.getElementById('as-img').naturalWidth > 0, outside });
```

그다음 `#as-img`를 약 1.3초 간격으로 두 번 캡처한다. 두 프레임이 달라야 움직이는 것이다. 두 프레임을 직접 보고 글자 겹침·잘림·어긋난 정렬을 고친다. 브라우저를 쓸 수 없으면 이 단계를 건너뛰었다고 사용자에게 말한다.

5. 전달: `.svg` 경로를 알려 준다. 대화 화면이 SVG나 HTML 미리보기를 보여 줄 수 있으면 마크업을 그대로 넣어(`svg { width: 100%; height: auto; }`) 바로 움직이는 걸 보게 한다. 넣는 방법은 `<img src="그림.svg" alt="그림이 말하는 내용">` 또는 `![설명](그림.svg)`. `alt`에는 그림의 주장 문장을 쓴다. 올린 곳이 SVG를 PNG로 바꿔 버리면 움직임이 사라지므로, 그런 곳에는 화면 녹화한 mp4를 쓴다고 안내한다.
