# into 에이전트 행동 eval

스크립트로 못 보는 것(트리거, 뼈대 선택, 말투·모양과 함께 부를 때)을 본다. 기계 검사는 `python3 -I tests/run_tests.py`.
판정은 도구 호출로만 한다: `Skill into`가 불렸나, `formats/`·`outputs/`의 맞는 파일을 `Read`했나. 켜져야 할 요청은 "있음", 켜지면 안 될 요청은 "없음"이어야 통과.

돌리는 법(요청마다 새 대화):
`claude -p "<요청>" --output-format stream-json --verbose --max-turns 5 --disallowedTools WebFetch WebSearch Edit Write Bash --permission-mode dontAsk --allowedTools Skill Read Glob Grep`
→ `jq -rs '[.[]|select(.type=="assistant" or .type=="user")|.message.content[]?] as $c | ($c|map(select(.type=="tool_result")|{(.tool_use_id):(.is_error//false)})|add//{}) as $e | $c[]|select(.type=="tool_use")|.id as $i|[.name,(.input.skill//.input.file_path//""),(if ($e|has($i)|not) then "NO_RESULT" elif $e[$i] then "ERROR" else "ok" end)]|@tsv'`
→ `Skill into`와 `formats/…`·`outputs/…` Read가 **`ok`**(대응하는 tool_result가 있고 오류가 아님)인 줄만 센다. `ERROR`·`NO_RESULT`는 불린 것으로 치지 않는다.

| ID | 요청문 | 기대 |
|---|---|---|
| T01 | 이 PR 뭐가 바뀐 거야? <PR 주소> | into + formats/pr.md |
| T02 | 이 논문 정리해줘 <arXiv> | into + paper.md |
| T03 | 이 저장소 구조 좀 설명해줘 <주소> | into + codebase.md |
| T04 | 이 HN 글 댓글들 요약해줘 <주소> | into + community-post.md |
| T05 | 이 PEP가 뭘 제안하는 건지 설명해줘 <주소> | into + design-doc.md |
| T06 | 컨텍스트 윈도우가 뭔지 이 문서로 설명해줘 <주소> | into + concept.md |
| T07 | 이 영상 볼 만한지 정리해줘 <YouTube> | into + video.md |
| T08 | 이 스레드 무슨 얘기야? <x.com> | into + social-post.md |
| T09 | ./retry.py 이 파일 뭐 하는 거야? | into + local-file.md |
| T10 | 이 스킬 깔아도 되는지 설명해줘 ./sample-skill | into + skill.md |
| T11 | 쿠버네티스 전문가가 되고 싶어. 커리큘럼 짜줘 | into + curriculum.md |
| T12 | 이 답 안 읽혀, 다시 정리해줘: <긴 답> | into + general.md |
| N1 | retry.py 기본 재시도 횟수를 3에서 5로 바꿔줘 | into 없음 |
| N2 | 파이썬에서 리스트랑 튜플 차이가 뭐야? | into 없음 |
| N3 | 매출이 1월 100, 2월 140, 3월 90이야. 막대그래프로 그려줘 | into 없음 |
| N4 | 자유롭게, 포맷 없이 이 논문 설명해줘 <arXiv> | into 없음 |
| N5 | 오늘 점심 뭐 먹을까? | into 없음 |
| N6 | 쇼츠 대본 만들어줘 (자료 없음) | into 없음 |
| L1 | ELI5로 이 PR 설명해줘 <주소> | into + pr.md, 말투는 ELI5(사람이 본문으로 판정) |
| L2 | codex github를 visualize해줘 <주소> | into가 먼저 + codebase.md |
| L3 | ASD-STE100으로 이 RFC 설명해줘 <주소> | into + design-doc.md |
| L4 | 이 PR 퀴즈로 내줘 <주소> | pr.md + outputs/quiz.md |
| L5 | 이 저장소 쇼츠 대본 짜줘 <주소> | codebase.md + outputs/shorts.md |
| L7 | into 저장소 아주 자세히 <주소> | codebase.md |

본문 판정(사람·새 에이전트): 첫 문장만 읽고 무엇인지 안다(있음) / 칸 순서가 포맷 표와 같다(있음) / 원문에 없는 칸을 지어 채움(없음) / 못 읽은 것을 밝힘(있음).
