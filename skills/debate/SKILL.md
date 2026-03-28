---
name: debate
description: >
  Claude와 GPT가 순차적으로 토론하고 Claude Judge가 최종 결론을 도출하는 멀티에이전트 토론 파이프라인.
  트리거: "/debate [주제]", "/debate-full [주제]", "토론해줘 [주제]", "debate [주제]" 패턴.
  예: "/debate 인공지능이 창의성을 대체할 수 있는가"
---

# Debate Skill - 멀티에이전트 토론 파이프라인

Claude ↔ GPT가 N라운드 순차 토론을 수행하고, Claude Judge가 최종 결론을 도출한다.

## 구조

```
사용자 → /debate [주제] 또는 /debate-full [주제]
            ↓
    [debate.py 실행]
            ↓
    ┌─ Round Loop x10 ─────────────┐
    │  1. claude-debater 발언       │
    │  2. gpt-debater 반응          │
    │  3. 컨텍스트 누적             │
    └──────────────────────────────┘
            ↓
    claude-judge → 최종 결론
            ↓
    에이전트 → Telegram 전달
```

## 에이전트 구성

| 에이전트 | 모델 | 역할 |
|---------|------|------|
| claude-debater | anthropic/claude-opus-4-5-20251101 | Claude 토론 참여자 |
| gpt-debater | openai-codex/gpt-5.2 | GPT 토론 참여자 |
| claude-judge | openai-codex/gpt-5.2 | 최종 결론 도출 |

## 실행 방법

사용자가 `/debate [주제]` 또는 `/debate-full [주제]`를 입력하면:

1. 주제를 추출한다
2. 라운드 수 표현이 있으면 `--rounds N`으로 변환한다. 없으면 기본값은 10이다.
3. 주제에 아래 키워드가 포함되면 웹 검색을 먼저 수행한다.
   - `시황`, `세계`, `정세`, `전쟁`, `관세`, `금리`, `유가`, `환율`, `CPI`, `FOMC`, `실적`, `전망`, `가이던스`, `공급망`
4. 웹 검색이 수행된 경우 검색 결과를 짧은 팩트카드로 정리해 토론 프롬프트에 덧붙인다.
5. 실행 전에 라운드 수, 예상 시간, 웹 검색 여부를 포함한 짧은 안내 메시지를 먼저 보낸다.
6. `/debate-full` 이면 transcript 저장 경로를 만든 뒤 다음 명령을 실행한다:
   ```bash
   python3 skills/debate/scripts/debate.py "[주제(+팩트카드)]" --rounds N --save-transcript <OPENCLAW_HOME>/workspace/tmp/debate/debate_<YYYYMMDD_HHMMSS>.md
   ```
7. `/debate` 이면 다음 명령을 실행한다:
   ```bash
   python3 skills/debate/scripts/debate.py "[주제(+팩트카드)]" --rounds N
   ```
8. `===DEBATE_RESULT===` ~ `===END===` 사이의 내용을 추출한다.
9. Judge 결과를 사용자에게 전달한다.
10. `/debate-full` 이면 transcript `.md` 파일도 함께 전달한다.

## 라운드 수 조정

사용자가 라운드 수를 지정하면 `--rounds N` 옵션을 추가한다.
- "/debate 주제 3라운드" → `--rounds 3`
- "/debate 주제 5라운드로" → `--rounds 5`
- "/debate-full 주제 7라운드" → `--rounds 7`
- 미지정 시 기본값 10라운드

## 출력 모드

- `/debate`: Judge의 최종 결론만 전달한다.
- `/debate-full`: Judge의 최종 결론과 전체 transcript 파일을 함께 전달한다.

## 웹 검색 규칙

다음 주제는 최신 정보 반영이 중요하므로 토론 전에 검색을 수행한다.

- `시황`
- `세계`
- `정세`
- `전쟁`
- `관세`
- `금리`
- `유가`
- `환율`
- `CPI`
- `FOMC`
- `실적`
- `전망`
- `가이던스`
- `공급망`

검색 시에는 최대 5개 결과를 사용해 짧은 팩트카드를 만들고, 토론 주제 아래에 붙여 토론 참여자와 Judge가 근거로 활용할 수 있게 한다.

## 주의사항

- 스크립트의 stdout은 결과 추출용이므로 진행 로그는 stderr로만 출력한다.
- 실행은 라운드 수에 따라 1~10분 걸릴 수 있다. (에이전트가 시작 안내 메시지를 먼저 보내는 것을 권장)
- `/debate-full` 결과는 `<OPENCLAW_HOME>/workspace/tmp/debate/` 아래에 transcript를 저장하는 흐름을 전제로 한다.
- 실행이 실패하거나 타임아웃되면 짧은 오류 메시지와 함께 더 적은 라운드 수를 제안하는 것이 좋다.

## 워크스페이스

스크립트 경로: `skills/debate/scripts/debate.py`
(워크스페이스 루트 기준 상대 경로)
