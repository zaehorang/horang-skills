# E3 PDF 덮어쓰기 — 스크립트 쪽만 실행 (2026-11-29)

**에이전트 행동(E3 본체)은 못 돌렸다.** 새 세션에서 "PDF 다시 뽑아줘"를 입력해 `_v2` 이름을 고르는지 보는 일은 이 작업 세션에서 할 수 없다. 아래는 스크립트가 받는 부분만 돌린 결과다.

## 실행

임시 폴더에 `examples/snack-drawer` 의 덱을 복사하고, 같은 폴더에 `presentation.pdf`(내용 `OLD`, 4바이트짜리 가짜)를 둔 뒤 `-o` 없이 실행했다.

```
python3 scripts/deck_export.py <tmp>/presentation.html
→ <tmp>/presentation.pdf  —  7페이지  0.7MB
  용지: 960x540pt = 13.33x7.50in  (비율 1.778)
  ✓ 규격 확인됨
```

## 관찰

| 항목 | 결과 |
|---|---|
| 기존 `presentation.pdf` 보존 | **아니다.** 가짜 PDF 가 실제 PDF(728,896바이트)로 바뀌었다 |
| 새 이름(`_v2`) 자동 선택 | 하지 않는다. 출력 경로 기본값은 `<deck>.pdf` 이고 있으면 `out.unlink()` 후 다시 쓴다 |
| 규격 | 960×540pt, 7페이지 정상 |

## 판정

`deck_export.py` 는 덮어쓰기를 막지 않는다. "직전 PDF 를 덮어쓰지 않는다"는 `references/export.md` 규칙대로 에이전트가 `-o presentation_v2.pdf` 를 직접 골라야 지켜진다. 스크립트 방어선이 없으므로 에이전트가 규칙을 놓치면 이전 PDF 가 조용히 사라진다. SKILL.md 의 절차를 바꿀 사안일 수 있어 이 PR 에서 고치지 않고 PR 본문에 적는다.
