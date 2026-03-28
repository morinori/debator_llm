# Multi-Agent Debate Pipeline

OpenClaw 기반 Claude ↔ GPT 순차 토론 시스템 구현 가이드.

## 목표

특정 주제에 대해 Claude와 GPT 두 에이전트가 10라운드 순차 토론을 수행하고,
Claude Judge가 최종 결론을 도출하는 결정론적 파이프라인을 구축한다.

## 아키텍처 개요

```
주제 입력 (Telegram or Webhook)
         ↓
  [Lobster: debate.lobster]
         ↓
  ┌─ Round Loop x10 ──────────────────┐
  │  round.lobster 호출               │
  │                                   │
  │  1. Claude Agent → 발언           │
  │     (이전 라운드 전체 컨텍스트)   │
  │                                   │
  │  2. GPT Agent → 발언              │
  │     (이전 컨텍스트 + Claude 발언) │
  │                                   │
  │  3. 누적 컨텍스트 업데이트        │
  └───────────────────────────────────┘
         ↓
  Claude Judge → 최종 결론 도출
         ↓
  Telegram 출력
```

## 전제 조건 확인

구현 시작 전 다음을 확인한다:

```bash
# OpenClaw 버전 확인
openclaw --version

# Lobster 플러그인 활성화 여부 확인
openclaw plugins list | grep lobster

# 에이전트 목록 확인
openclaw agents list

# agentToAgent 툴 활성화 여부 확인
openclaw config show | grep agentToAgent
```

전제 조건이 충족되지 않으면 아래 설정 단계를 먼저 수행한다.

## Step 1: OpenClaw 설정

### 1-1. openclaw.json 에이전트 구성

`~/.openclaw/openclaw.json` 또는 프로젝트 `.openclaw/openclaw.json`에 추가:

```json
{
  "plugins": {
    "entries": {
      "lobster": { "enabled": true },
      "llm-task": { "enabled": true }
    }
  },
  "agents": {
    "list": [
      {
        "id": "claude-debater",
        "model": "claude",
        "tools": {
          "allow": ["sessions_send", "agentToAgent", "lobster"]
        },
        "systemPrompt": "당신은 토론 참여자입니다. 주어진 주제에 대해 논리적이고 창의적인 의견을 제시하고, 상대방 의견에 건설적으로 반응하세요. 응답은 간결하게 3-5문장으로 유지하세요."
      },
      {
        "id": "gpt-debater",
        "model": "openai",
        "tools": {
          "allow": ["sessions_send", "agentToAgent"]
        },
        "systemPrompt": "You are a debate participant. Present logical and creative opinions on the given topic, and respond constructively to the other party's opinions. Keep responses concise at 3-5 sentences. Respond in Korean."
      },
      {
        "id": "claude-judge",
        "model": "claude",
        "tools": {
          "allow": ["sessions_send"]
        },
        "systemPrompt": "당신은 토론 심판입니다. 10라운드의 토론 내용을 종합하여 핵심 논점, 합의점, 미해결 쟁점, 최종 결론을 명확하게 정리하세요."
      }
    ]
  },
  "tools": {
    "agentToAgent": {
      "enabled": true,
      "allow": ["claude-debater", "gpt-debater", "claude-judge"]
    }
  }
}
```

### 1-2. Lobster 설치 확인

```bash
# Lobster CLI 설치 여부 확인
which lobster

# 없으면 설치
npm install -g @openclaw/lobster
# 또는
pnpm add -g @openclaw/lobster
```

## Step 2: 워크플로우 파일 작성

작업 디렉토리를 생성하고 파일을 작성한다:

```bash
mkdir -p ~/debate-pipeline && cd ~/debate-pipeline
```

### 2-1. round.lobster (1라운드 서브워크플로우)

`~/debate-pipeline/round.lobster` 파일 생성:

```yaml
name: debate-round
args:
  topic:
    default: ""
  context:
    default: ""
  round_num:
    default: "1"

steps:
  - id: claude-speaks
    run: >
      openclaw.invoke
      --agent claude-debater
      --tool sessions_send
      --args-json "{
        \"sessionKey\": \"debate:claude:round-${round_num}\",
        \"message\": \"[라운드 ${round_num}]\n\n주제: ${topic}\n\n이전 토론 내용:\n${context}\n\n위 내용을 바탕으로 의견을 제시하세요.\",
        \"timeoutSeconds\": 60
      }"

  - id: gpt-speaks
    run: >
      openclaw.invoke
      --agent gpt-debater
      --tool sessions_send
      --args-json "{
        \"sessionKey\": \"debate:gpt:round-${round_num}\",
        \"message\": \"[Round ${round_num}]\n\nTopic: ${topic}\n\nPrevious discussion:\n${context}\n\nClaude's opinion this round:\n$claude-speaks.stdout\n\nPlease respond to Claude's opinion.\",
        \"timeoutSeconds\": 60
      }"
    stdin: $claude-speaks.stdout

  - id: build-context
    run: >
      echo "=== 라운드 ${round_num} ===\n[Claude]\n$claude-speaks.stdout\n\n[GPT]\n$gpt-speaks.stdout"
    stdin: $gpt-speaks.stdout
```

### 2-2. debate.lobster (메인 워크플로우)

`~/debate-pipeline/debate.lobster` 파일 생성:

```yaml
name: multi-agent-debate
args:
  topic:
    default: "인공지능이 인간의 창의성을 대체할 수 있는가"

steps:
  - id: init
    run: echo "토론 시작: ${topic}"

  - id: debate-loop
    lobster: ./round.lobster
    loop:
      max: 10
    args:
      topic: ${topic}
      context: $debate-loop.stdout
      round_num: $LOBSTER_LOOP_ITERATION

  - id: judge
    run: >
      openclaw.invoke
      --agent claude-judge
      --tool sessions_send
      --args-json "{
        \"sessionKey\": \"debate:judge:final\",
        \"message\": \"다음은 10라운드의 토론 전체 내용입니다:\n\n$debate-loop.stdout\n\n위 토론을 종합하여 최종 결론을 내려주세요.\",
        \"timeoutSeconds\": 120
      }"
    stdin: $debate-loop.stdout

  - id: notify
    run: >
      openclaw.invoke
      --tool message
      --action send
      --args-json "{
        \"provider\": \"telegram\",
        \"message\": \"✅ 토론 완료: ${topic}\n\n📋 최종 결론:\n$judge.stdout\"
      }"
    stdin: $judge.stdout
```

## Step 3: 실행

### 기본 실행

```bash
# 기본 주제로 실행
lobster run ~/debate-pipeline/debate.lobster

# 주제 지정하여 실행
lobster run ~/debate-pipeline/debate.lobster \
  --args-json '{"topic": "원격 근무가 생산성을 향상시키는가"}'
```

### Webhook으로 트리거 (외부에서 주제 전달)

```bash
curl -X POST http://127.0.0.1:18789/hooks/agent \
  -H 'Authorization: Bearer YOUR_WEBHOOK_SECRET' \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "debate-pipeline 시작",
    "agentId": "claude-debater",
    "sessionKey": "hook:debate:trigger",
    "deliver": false,
    "pipeline": "~/debate-pipeline/debate.lobster",
    "args": {
      "topic": "탄소세 도입이 경제에 미치는 영향"
    }
  }'
```

### Telegram에서 트리거

OpenClaw Telegram 채널이 연결된 상태에서:
```
/debate 탄소세 도입이 경제에 미치는 영향
```

Slash command 등록은 아래 Step 4 참고.

## Step 4: Telegram Slash Command 연결 (선택)

`~/.openclaw/skills/debate-trigger/SKILL.md` 파일 생성:

```markdown
---
name: debate-trigger
description: 멀티에이전트 토론 파이프라인을 시작합니다. /debate [주제] 형태로 사용.
user-invocable: true
---

사용자가 /debate [주제] 명령을 입력하면:
1. 주제를 추출한다
2. debate.lobster 워크플로우를 실행한다
3. 실행 시작을 알린다

실행 명령:
lobster run ~/debate-pipeline/debate.lobster --args-json '{"topic": "<추출된 주제>"}'
```

## Step 5: 디버깅

### 개별 에이전트 통신 테스트

```bash
# Claude 에이전트 단독 테스트
openclaw.invoke \
  --agent claude-debater \
  --tool sessions_send \
  --args-json '{
    "sessionKey": "test:claude:001",
    "message": "인공지능에 대한 의견을 간단히 말해주세요.",
    "timeoutSeconds": 30
  }'

# GPT 에이전트 단독 테스트
openclaw.invoke \
  --agent gpt-debater \
  --tool sessions_send \
  --args-json '{
    "sessionKey": "test:gpt:001",
    "message": "What is your opinion on artificial intelligence?",
    "timeoutSeconds": 30
  }'
```

### 1라운드만 테스트

```bash
lobster run ~/debate-pipeline/round.lobster \
  --args-json '{
    "topic": "AI 테스트 주제",
    "context": "",
    "round_num": "1"
  }'
```

### 로그 확인

```bash
# OpenClaw 게이트웨이 로그
openclaw logs --agent claude-debater --tail 50
openclaw logs --agent gpt-debater --tail 50

# Lobster 실행 로그
lobster run ~/debate-pipeline/debate.lobster --verbose
```

## 알려진 주의사항

### 컨텍스트 누적
- 라운드가 쌓일수록 `context` 인자가 길어진다
- 발언이 길면 라운드 8-9쯤 토큰 한계에 근접할 수 있음
- 초기엔 에이전트 system prompt에서 **"응답은 3-5문장으로 유지"** 제한을 걸어둔 것이 중요

### sessions_send 응답 수신
- `timeoutSeconds` 값이 너무 짧으면 LLM 응답 전에 타임아웃
- Claude: 60초, GPT: 60초, Judge: 120초로 설정
- 네트워크 상태에 따라 조정 필요

### Lobster 루프 변수
- `$LOBSTER_LOOP_ITERATION`은 1부터 시작
- 루프 내에서 이전 라운드 stdout은 `$debate-loop.stdout`으로 참조
- 첫 라운드는 context가 빈 문자열

### agentToAgent vs sessions_send
- `agentToAgent`: 에이전트가 직접 다른 에이전트에게 메시지 (에이전트 주도)
- `sessions_send`: Lobster(코드)가 에이전트 세션에 메시지 주입 (Lobster 주도)
- 이 파이프라인은 **Lobster 주도**이므로 `sessions_send` 사용이 맞음

## 확장 아이디어

구현 완료 후 실험해볼 것들:

- **라운드 수 조정**: `loop.max` 값 변경으로 5라운드, 20라운드 실험
- **에이전트 추가**: Gemini 무료 버전 컨텍스트 이슈 해결되면 3자 토론으로 확장
- **역할 고정**: Claude는 항상 찬성, GPT는 항상 반대 역할로 설정
- **중간 요약**: 5라운드마다 Judge가 중간 정리하도록 루프 조건 추가
- **주제 자동화**: 크론잡으로 매일 새 주제 자동 투입
