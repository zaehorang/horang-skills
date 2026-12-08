# 애니메이션 패턴

기호: `T` = 한 tick 길이, `N` = 단계 수, `L = N × T` = 마스터 루프. `keyTimes` 값은 `시각 / L`.
아래 조각은 모두 `viewBox="0 0 920 H"` 안에 그대로 붙여 쓸 수 있다. 좌표와 색만 바꾼다.

## 1. 레일 위의 점 (CSS)

방향이 있는 흐름. 두 번째 점은 음수 delay로 반 바퀴 앞서 있다. `translateX` 거리 = 레일 길이.

```svg
<style>
  .packet { animation: travel 4s linear infinite; }
  .packet.p2 { animation-delay: -2s; }
  @keyframes travel { 0% { transform: translateX(0); opacity: 0; } 5% { opacity: 1; } 95% { opacity: 1; } 100% { transform: translateX(700px); opacity: 0; } }
  @media (prefers-reduced-motion: reduce) { .packet { animation: none; opacity: 0; } }
</style>
<line x1="110" y1="120" x2="810" y2="120" stroke="#D1FAE5" stroke-width="2"/>
<circle class="packet" cx="110" cy="120" r="5" fill="#10B981"/>
<circle class="packet p2" cx="110" cy="120" r="5" fill="#10B981"/>
```

## 2. 흐르는 점선 (CSS)

"이어져 있고 이쪽으로 간다"를 조용히 표시. `stroke-dashoffset` 끝값 = `-(선 + 틈)`이어야 이음매가 안 보인다.

```svg
<style>
  .flow { stroke-dasharray: 6 6; animation: dash 1.2s linear infinite; }
  @keyframes dash { to { stroke-dashoffset: -12; } }
  @media (prefers-reduced-motion: reduce) { .flow { animation: none; } }
</style>
<g class="flow" stroke="#9CA3AF" stroke-width="1.5" fill="none">
  <line x1="316" y1="217" x2="332" y2="217"/><line x1="460" y1="217" x2="476" y2="217"/>
</g>
```

## 3. 하이라이트 링 (SMIL discrete)

정적 상자 위에 굵은 테두리만 있는 사각형을 겹치고 `x`를 단계마다 건너뛴다. `keyTimes`는 `0; 1/N; 2/N; …` (마지막이 1이 아니어도 된다).

```svg
<rect x="190" y="195" width="124" height="44" rx="8" fill="none" stroke="#1D4ED8" stroke-width="3">
  <animate attributeName="x" values="190;334;478;622;766" keyTimes="0;0.2;0.4;0.6;0.8" calcMode="discrete" dur="5s" repeatCount="indefinite"/>
</rect>
```

자리가 일정한 간격이 아니면 자리마다 링을 하나씩 두고 4번처럼 `opacity`를 하나씩만 켠다.

## 4. 숫자·라벨 바꿔 끼우기 (한 번에 하나만 보이기)

같은 자리에 글자를 N개 겹쳐 놓고 `opacity`를 `1;0;0…`, `0;1;0…` 식으로 한 칸씩 민다. 첫 번째가 아닌 글자에는 `opacity="0"`을 기본값으로 준다.

```svg
<g text-anchor="middle" font-size="28" font-weight="700" fill="#1D4ED8">
  <text x="85" y="254">0<animate attributeName="opacity" values="1;0;0" keyTimes="0;0.3333;0.6667" calcMode="discrete" dur="3s" repeatCount="indefinite"/></text>
  <text x="85" y="254" opacity="0">1<animate attributeName="opacity" values="0;1;0" keyTimes="0;0.3333;0.6667" calcMode="discrete" dur="3s" repeatCount="indefinite"/></text>
  <text x="85" y="254" opacity="0">2<animate attributeName="opacity" values="0;0;1" keyTimes="0;0.3333;0.6667" calcMode="discrete" dur="3s" repeatCount="indefinite"/></text>
</g>
```

## 5. 칸을 옮겨 다니는 토큰 (이동, 정지, 몰래 복귀)

값을 두 번씩 적어 "정지" 구간을 만든다. 마지막 1%에서 투명한 채로 첫 칸으로 돌아간다. 토큰 여러 개가 줄지어 가려면 같은 조각을 복사하고 `begin`만 `-T`, `-2T`…로 바꾼다(두 `<animate…>` 모두).

```svg
<g>
  <animateTransform attributeName="transform" type="translate"
    values="236,0;236,0;380,0;380,0;524,0;524,0;668,0;668,0;812,0;812,0;236,0"
    keyTimes="0;0.2;0.27;0.4;0.47;0.6;0.67;0.8;0.87;0.99;1" calcMode="spline"
    keySplines="0 0 1 1;0.4 0 0.2 1;0 0 1 1;0.4 0 0.2 1;0 0 1 1;0.4 0 0.2 1;0 0 1 1;0.4 0 0.2 1;0 0 1 1;0 0 1 1"
    dur="5s" begin="0s" repeatCount="indefinite"/>
  <animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;0.07;0.93;0.99;1" dur="5s" begin="0s" repeatCount="indefinite"/>
  <rect x="0" y="256" width="32" height="14" rx="4" fill="#3B82F6"/>
</g>
```

## 6. 카드 스택이 한 칸씩 밀리기

눈속임: 각 슬롯은 제자리에서 "다음 자세로 이동"만 `T`마다 반복하고, tick 경계에서 **내용물만** 한 칸씩 바꿔 끼운다. 그래서 끝없이 밀려 나가는 것처럼 보인다.

- 자세 4개: 들어오는 중(투명) → 맨 뒤 → 중간 → 맨 앞 → 빠져나감(투명). 슬롯 k는 자세 k에서 k+1로 간다.
- 바깥 `<g>`가 위치와 투명도, 안쪽 `<g>`가 크기를 맡는다. 카드는 x=0이 가운데가 되게 그려야 크기가 가운데 기준으로 변한다.
- 내용물은 `<use>`의 `xlink:href`를 `L = 카드 수 × T` 주기로 바꾼다. 슬롯 k의 순서는 슬롯 k-1보다 한 칸 늦다.
- 앞에 보여야 하는 슬롯을 뒤에 적는다. 영역 밖으로 나가는 카드는 `clipPath`로 자른다.

```svg
<defs>
  <clipPath id="stack-clip"><rect x="40" y="190" width="170" height="200"/></clipPath>
  <g id="card0"><rect x="-70" y="0" width="140" height="84" rx="10" fill="#fff" stroke="#374151" stroke-width="1.5"/><rect x="-70" y="0" width="6" height="84" rx="3" fill="#F59E0B"/><rect x="-57" y="20" width="100" height="8" rx="4" fill="#D1D5DB"/><rect x="-57" y="44" width="80" height="7" rx="3" fill="#E5E7EB"/></g>
  <g id="card1"><rect x="-70" y="0" width="140" height="84" rx="10" fill="#fff" stroke="#374151" stroke-width="1.5"/><rect x="-70" y="0" width="6" height="84" rx="3" fill="#3B82F6"/><rect x="-57" y="20" width="90" height="8" rx="4" fill="#D1D5DB"/><rect x="-57" y="44" width="110" height="7" rx="3" fill="#E5E7EB"/></g>
  <g id="card2"><rect x="-70" y="0" width="140" height="84" rx="10" fill="#fff" stroke="#374151" stroke-width="1.5"/><rect x="-70" y="0" width="6" height="84" rx="3" fill="#8B5CF6"/><rect x="-57" y="20" width="110" height="8" rx="4" fill="#D1D5DB"/><rect x="-57" y="44" width="70" height="7" rx="3" fill="#E5E7EB"/></g>
  <g id="card3"><rect x="-70" y="0" width="140" height="84" rx="10" fill="#fff" stroke="#374151" stroke-width="1.5"/><rect x="-70" y="0" width="6" height="84" rx="3" fill="#10B981"/><rect x="-57" y="20" width="95" height="8" rx="4" fill="#D1D5DB"/><rect x="-57" y="44" width="90" height="7" rx="3" fill="#E5E7EB"/></g>
</defs>
<rect x="40" y="190" width="170" height="200" rx="10" fill="#F9FAFB" stroke="#E5E7EB"/>
<g clip-path="url(#stack-clip)">
  <g opacity="0"><!-- slot 0: entering -> back -->
    <animateTransform attributeName="transform" type="translate" values="125,205;125,205;125,205" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0;0.45;0.45" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
    <g><animateTransform attributeName="transform" type="scale" values="0.9;0.92;0.92" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
      <use xlink:href="#card0"><animate attributeName="xlink:href" values="#card0;#card1;#card2;#card3" keyTimes="0;0.25;0.5;0.75" calcMode="discrete" dur="4.8s" repeatCount="indefinite"/></use></g>
  </g>
  <g><!-- slot 1: back -> middle -->
    <animateTransform attributeName="transform" type="translate" values="125,205;125,215;125,215" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.45;0.75;0.75" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
    <g><animateTransform attributeName="transform" type="scale" values="0.92;0.96;0.96" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
      <use xlink:href="#card3"><animate attributeName="xlink:href" values="#card3;#card0;#card1;#card2" keyTimes="0;0.25;0.5;0.75" calcMode="discrete" dur="4.8s" repeatCount="indefinite"/></use></g>
  </g>
  <g><!-- slot 2: middle -> front -->
    <animateTransform attributeName="transform" type="translate" values="125,215;125,225;125,225" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.75;1;1" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
    <g><animateTransform attributeName="transform" type="scale" values="0.96;1;1" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
      <use xlink:href="#card2"><animate attributeName="xlink:href" values="#card2;#card3;#card0;#card1" keyTimes="0;0.25;0.5;0.75" calcMode="discrete" dur="4.8s" repeatCount="indefinite"/></use></g>
  </g>
  <g><!-- slot 3: front -> exiting -->
    <animateTransform attributeName="transform" type="translate" values="125,225;125,315;125,315" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="1;0;0" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
    <g><animateTransform attributeName="transform" type="scale" values="1;0.96;0.96" keyTimes="0;0.42;1" calcMode="spline" keySplines="0.4 0 0.2 1;0 0 1 1" dur="1.2s" repeatCount="indefinite"/>
      <use xlink:href="#card1"><animate attributeName="xlink:href" values="#card1;#card2;#card3;#card0" keyTimes="0;0.25;0.5;0.75" calcMode="discrete" dur="4.8s" repeatCount="indefinite"/></use></g>
  </g>
</g>
```

## 7. 타임라인 재생 헤드와 켜지는 점

세로선이 `L` 동안 왼쪽에서 오른쪽으로 가고, 지나가는 순간 점이 켜지며 한 번 커졌다 줄어든다. 점의 시각 비율 `f = (cx - 시작x) / (끝x - 시작x)`. `r`의 `keyTimes`는 `0; f-0.01; f; f+0.05; 1` (0과 1을 넘지 않게).

```svg
<line x1="250" y1="330" x2="850" y2="330" stroke="#D1D5DB" stroke-width="1.5"/>
<circle cx="400" cy="330" r="5" fill="#D1D5DB">
  <animate attributeName="fill" values="#D1D5DB;#10B981" keyTimes="0;0.25" calcMode="discrete" dur="6s" repeatCount="indefinite"/>
  <animate attributeName="r" values="5;5;7;5;5" keyTimes="0;0.24;0.25;0.3;1" dur="6s" repeatCount="indefinite"/>
</circle>
<circle cx="700" cy="330" r="5" fill="#D1D5DB">
  <animate attributeName="fill" values="#D1D5DB;#10B981" keyTimes="0;0.75" calcMode="discrete" dur="6s" repeatCount="indefinite"/>
  <animate attributeName="r" values="5;5;7;5;5" keyTimes="0;0.74;0.75;0.8;1" dur="6s" repeatCount="indefinite"/>
</circle>
<line x1="250" y1="310" x2="250" y2="350" stroke="#1D4ED8" stroke-width="2">
  <animate attributeName="x1" values="250;850" dur="6s" repeatCount="indefinite"/>
  <animate attributeName="x2" values="250;850" dur="6s" repeatCount="indefinite"/>
</line>
```

## 8. 교차 페이드 (전과 후)

같은 자리에 두 상태를 겹쳐 그리고 `opacity`를 반대로 움직인다. 머무는 시간을 길게, 바뀌는 시간을 짧게.

```svg
<g>
  <animate attributeName="opacity" values="1;1;0;0;1" keyTimes="0;0.4;0.5;0.9;1" dur="5s" repeatCount="indefinite"/>
  <rect x="480" y="400" width="120" height="40" rx="8" fill="#FEE2E2" stroke="#DC2626" stroke-width="1.5"/>
  <text x="540" y="425" text-anchor="middle" font-weight="600" fill="#991B1B">수정 전</text>
</g>
<g opacity="0">
  <animate attributeName="opacity" values="0;0;1;1;0" keyTimes="0;0.4;0.5;0.9;1" dur="5s" repeatCount="indefinite"/>
  <rect x="480" y="400" width="120" height="40" rx="8" fill="#D1FAE5" stroke="#10B981" stroke-width="1.5"/>
  <text x="540" y="425" text-anchor="middle" font-weight="600" fill="#065F46">수정 후</text>
</g>
```

## 9. 목적지로 날아가기 (additive)

항목을 출발 위치에 그려 두고 `additive="sum"`으로 "얼마나 옮길지"만 적는다. 항목마다 출발 시각(두 번째 `keyTimes`)만 뒤로 미루면 차례로 날아간다. 끝의 3%에서 한꺼번에 제자리로 돌아온다.

```svg
<g>
  <rect x="660" y="400" width="80" height="24" rx="6" fill="#FEF3C7" stroke="#9CA3AF"/>
  <animateTransform attributeName="transform" type="translate" additive="sum" values="0,0;0,0;140,20;140,20;0,0" keyTimes="0;0.1;0.16;0.97;1" calcMode="spline" keySplines="0 0 1 1;0.4 0 0.2 1;0 0 1 1;0 0 1 1" dur="8s" repeatCount="indefinite"/>
</g>
```
