# 설치

두 가지 방법이 있다. 둘 다 같은 파일을 쓴다.

## npx로 (권장)

[`skills`](https://github.com/vercel-labs/skills) CLI가 이 저장소에서 `SKILL.md`가 있는 폴더를 찾아 에이전트의 스킬 디렉터리에 넣는다. Node.js가 필요하다.

```bash
npx skills add zaehorang/horang-skills --list                   # 설치할 수 있는 스킬 보기
npx skills add zaehorang/horang-skills                          # 목록에서 골라 설치
npx skills add zaehorang/horang-skills --skill into             # 하나만
npx skills add zaehorang/horang-skills --skill report --skill presentation   # 여러 개
```

| 옵션 | 뜻 |
|---|---|
| `-g` | 모든 프로젝트에서 쓰도록 사용자 디렉터리(`~/.claude/skills/` 등)에 넣는다. 없으면 현재 프로젝트에 넣는다 |
| `-a <agent>` | 넣을 에이전트를 고른다. `-a claude-code -a codex`. 없으면 설치된 에이전트를 감지해 고르게 한다 |
| `--copy` | symlink 대신 복사한다. 에이전트 여러 곳에 넣을 때 기본은 원본 한 벌 + symlink다 |

### 갱신

자동 업데이트는 없다. 직접 돌린다.

```bash
npx skills check           # 새 버전이 있는 스킬만 확인
npx skills update          # 전부
npx skills update into     # 하나만
```

`main` 브랜치에서 그 스킬 폴더의 내용이 바뀌었을 때만 새 버전으로 잡힌다.

## 폴더 복사로

스킬 폴더를 통째로 스킬 디렉터리에 복사(또는 symlink)하면 끝이다.

| 에이전트 | 개인 스킬 | 프로젝트 스킬 |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex CLI | `~/.agents/skills/` | `.agents/skills/` |
| Cursor · Gemini CLI 등 | 각 도구 문서 참고 | |

```bash
git clone https://github.com/zaehorang/horang-skills.git
cp -R horang-skills/mechanism-explainer ~/.claude/skills/
```

에이전트에게 시켜도 된다.

> `https://github.com/zaehorang/horang-skills` 의 `mechanism-explainer` 폴더를 내 스킬 디렉터리에 복사해줘

설치 후 에이전트를 재시작해야 목록에 뜬다.
