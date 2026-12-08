# 장면 JSON 형식

```json
{
  "title": "그림이 말하는 한 문장",
  "width": 800,
  "height": 450,
  "seed": 1,
  "fontSize": 20,
  "strokeWidth": 1.6,
  "background": "#ffffff",
  "elements": []
}
```

| 키 | 필수 | 뜻 |
|---|---|---|
| `title` | 권장 | SVG `<title>`·`aria-label`. 문서의 `alt`에도 쓴다 |
| `width` · `height` | 예 | 캔버스 크기(px) |
| `seed` | | 선 흔들림. 기본 1 |
| `fontSize` | | 기본 글자 크기. 기본 20. 화살표 라벨은 0.8배, 컨테이너 안 상자는 -2 |
| `strokeWidth` | | 기본 선 굵기. 기본 1.6. 상자·화살표는 이 굵기로 한 번, 절반 굵기로 한 번 더 긋는다 |
| `background` | | 기본 흰색. 투명은 `"none"` |

`elements`는 배열 순서대로 그리되, 도형 → 화살표 → 글자 순으로 층을 나눈다. 그래서 화살표는 늘 상자 위에, 글자는 늘 맨 위에 보인다.

## box · ellipse

```json
{ "type": "box", "id": "api", "x": 40, "y": 40, "w": 160, "h": 60, "label": "API 서버", "color": "gray" }
```

| 키 | 뜻 |
|---|---|
| `id` | 화살표가 가리킬 이름. 겹치면 error |
| `x` · `y` · `w` · `h` | 왼쪽 위 좌표와 크기 |
| `label` | 글자. `\n`으로 줄을 나눈다 |
| `labelAlign` | `center`(기본) · `top` · `top-left`. 컨테이너는 `top-left`나 `top` |
| `color` | `gray`(기본) · `white` · `green` · `lightgreen` · `blue` · `yellow` · `red` · `violet` · `none` |
| `fontSize` | 이 라벨만 크기 바꾸기. 안 주면 기본 크기, 컨테이너 안 상자는 기본 크기 -2(20이면 18) |
| `dashed` | `true`면 점선 테두리. 아직 없거나 가상의 것 |
| `strokeWidth` | 이 도형만 선 굵기 바꾸기 |

컨테이너는 다른 상자를 통째로 품은 `box`다. 모서리 반지름이 일반 상자 12px, 컨테이너 24px로 자동으로 정해진다. 색이 있는 컨테이너 안의 `white` 상자는 테두리가 컨테이너의 테두리색을 따른다(회색 컨테이너는 그대로 검정).

`ellipse`는 같은 키를 쓴다. 라벨이 들어갈 자리는 가운데 70%다.

색 조합(채움 / 테두리): gray `#e9ecef` / `#1e1e1e`, white `#ffffff` / `#1e1e1e`, green `#b2f2bb` / `#2f9e44`, lightgreen `#e9f9ec` / `#2f9e44`(그룹 바탕용), blue `#a5d8ff` / `#1971c2`, yellow `#ffec99` / `#f08c00`, red `#ffc9c9` / `#e03131`, violet `#d0bfff` / `#6741d9`.

## arrow

```json
{ "type": "arrow", "from": "api", "to": "db", "label": "쿼리" }
{ "type": "arrow", "points": [[400, 190], [560, 284]], "dashed": true, "color": "blue" }
```

| 키 | 뜻 |
|---|---|
| `from` · `to` | 상자 `id`. 두 상자의 y 구간이 12px 넘게 겹치고 좌우로 떨어져 있으면 수평, x 구간이 12px 넘게 겹치고 위아래로 떨어져 있으면 수직, 아니면 중심끼리 잇는다 |
| `fromSide` · `toSide` | `top` · `right` · `bottom` · `left`. 붙을 변을 직접 정한다 |
| `points` | `[[x, y], …]` 꺾은선. `from`·`to`를 함께 주면 양 끝을 상자 테두리에 맞춘다 |
| `label` | 첫 구간 가운데에 붙는 작은 글자(가로선은 위, 세로선은 오른쪽). 가로선은 글자 윤곽의 가장 낮은 점(내림 글자 포함)이 선 중심에서 7px 위, 세로선은 가장 왼쪽 윤곽이 선에서 7px 오른쪽. 보이는 화살표 길이가 라벨 폭 + 20px 이상이어야 한다 |
| `labelColor` | 기본 `gray`(`#626b73`). 빨강은 `#c92a2a` |
| `color` | `ink`(기본) · `gray` · `blue` · `red` · `green` · `orange` · `violet` |
| `dashed` | 점선 |
| `head` | `end`(기본) · `both` · `none` |

## text

```json
{ "type": "text", "x": 30, "y": 16, "text": "Before", "size": 24, "color": "ink", "align": "left" }
```

권장 크기: 섹션 제목 24, 주석 15~16. `x`·`y`는 글자 상자의 왼쪽 위(`align`이 `center`면 가운데 위, `right`면 오른쪽 위). `color`는 arrow와 같은 이름.

## badge

```json
{ "type": "badge", "x": 62, "y": 32, "text": "1" }
```

검은 원 안의 흰 숫자. `x`·`y`는 원의 중심, `r`은 반지름(기본 12). 상자 왼쪽 위 모서리에 걸쳐 두는 것이 기본 쓰임이다.

## 검사 (`scripts/check.mjs`)

| 수준 | 잡는 것 |
|---|---|
| error | 형식 오류, 없는 `id`, 겹치는 `id`, 캔버스 밖, 상자에 안 들어가는 라벨, 컨테이너 라벨과 겹친 자식 상자, 손글씨 글리프가 없는 글자 |
| warning | 일부만 겹친 상자, 상자 테두리를 가로지르는 글자, 겹친 글자, 다른 상자나 글자를 뚫는 화살표, 라벨보다 짧은 화살표, 24px보다 짧은 화살표, 12 미만 글자, 300KB 넘는 SVG |
