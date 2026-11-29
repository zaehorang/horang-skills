# 트리거 경계 (T1~T11) · 2026-11-29

방법: 새 에이전트(sonnet)에게 `mechanism-explainer`·`explorable-world`·`into` 의 frontmatter 5행만 주고 요청마다 켜질 스킬을 고르게 했다. **description 만 본 모의 판정이며 하네스의 실제 트리거를 돌린 것이 아니다.** 에이전트에게 기대값은 알려주지 않았다.

| # | 에이전트 판정 | 기대 | 결과 |
|---|---|---|---|
| T1 | mechanism-explainer | mechanism-explainer | 통과 |
| T2 | explorable-world | explorable-world | 통과 (이 스킬 안 켜짐) |
| T3 | 애매: explorable-world / 셋 다 아님 | explorable-world | **통과 아님** (규칙: 애매는 불통) — 단, mechanism-explainer 로는 가지 않음 |
| T4 | mechanism-explainer | mechanism-explainer | 통과 |
| T5 | 셋 다 아님 | 셋 다 아님 | 통과 |
| T6 | into | into | 통과 |
| T7 | 셋 다 아님 | 셋 다 아님 | 통과 |
| T8 | explorable-world | explorable-world | 통과 |
| T9 | mechanism-explainer | mechanism-explainer | 통과 |
| T10 | explorable-world | explorable-world | 통과 |
| T11 | mechanism-explainer | mechanism-explainer | 통과 |

요약: 10/11 통과. 이 스킬이 **잘못 켜진 경우는 0건**(T2·T3·T5~T8·T10 모두 안 켜짐). T3 의 애매함은 explorable-world 쪽 description 에 세계관·비유 언급이 없는 요청이 약하게 걸리는 것이라, 이 스킬이 아니라 `explorable-world` description 의 몫이다. 이 PR 에서는 고치지 않는다.
