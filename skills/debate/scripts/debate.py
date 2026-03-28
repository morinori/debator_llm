#!/usr/bin/env python3
"""Multi-Agent Debate Pipeline

Claude ↔ GPT 순차 토론 → Claude Judge 최종 결론

- This script should be *transport-agnostic* (no direct Telegram sends).
- Progress logs go to STDERR.
- Final result is printed to STDOUT between markers for easy extraction.

Usage:
  python3 debate.py "토론 주제" [--rounds N] [--save-transcript PATH]
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime


def call_agent(agent_id: str, session_id: str, message: str, timeout: int = 120) -> str:
    """Call an OpenClaw agent and return its text response."""

    cmd = [
        "openclaw",
        "agent",
        "--agent",
        agent_id,
        "--session-id",
        session_id,
        "--message",
        message,
        "--json",
        "--timeout",
        str(timeout),
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout + 30,
        )
        if result.returncode != 0:
            return f"[{agent_id} 응답 실패: {result.stderr[:200]}]"

        data = json.loads(result.stdout)
        payloads = data.get("result", {}).get("payloads", [])
        if payloads and payloads[0].get("text"):
            return payloads[0]["text"].strip()
        return str(data)

    except subprocess.TimeoutExpired:
        return f"[{agent_id} 타임아웃]"
    except json.JSONDecodeError:
        return result.stdout.strip() or "[JSON 파싱 오류]"
    except Exception as e:
        return f"[오류: {e}]"


def run_debate(topic: str, rounds: int = 10) -> dict:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_base = f"debate:{ts}"

    context_parts: list[str] = []
    full_context = ""

    for round_num in range(1, rounds + 1):
        print(f"\n--- 라운드 {round_num}/{rounds} ---", file=sys.stderr, flush=True)

        claude_prompt = f"[라운드 {round_num}]\n주제: {topic}\n"
        if full_context:
            claude_prompt += f"\n이전 토론:\n{full_context}\n"
        claude_prompt += "\n의견을 제시하세요."

        print("Claude 발언 중...", end=" ", file=sys.stderr, flush=True)
        claude_response = call_agent("claude-debater", f"{session_base}:claude", claude_prompt)
        print("완료", file=sys.stderr)

        gpt_prompt = f"[라운드 {round_num}]\n주제: {topic}\n"
        if full_context:
            gpt_prompt += f"\n이전 토론:\n{full_context}\n"
        gpt_prompt += f"\nClaude 발언:\n{claude_response}\n\nClaude에 반응하세요."

        print("GPT 발언 중...", end=" ", file=sys.stderr, flush=True)
        gpt_response = call_agent("gpt-debater", f"{session_base}:gpt", gpt_prompt)
        print("완료", file=sys.stderr)

        round_text = (
            f"=== 라운드 {round_num} ===\n"
            f"[Claude]\n{claude_response}\n\n"
            f"[GPT]\n{gpt_response}"
        )
        context_parts.append(round_text)
        full_context = "\n\n".join(context_parts)

        if round_num < rounds:
            time.sleep(1)

    print("\nJudge 결론 도출 중...", end=" ", file=sys.stderr, flush=True)
    judge_prompt = (
        f"주제: '{topic}'\n\n"
        f"전체 토론 ({rounds}라운드):\n\n{full_context}\n\n"
        "다음 형식으로 최종 결론을 내려주세요:\n\n"
        "## 핵심 논점\n## 합의점\n## 미해결 쟁점\n## 최종 결론"
    )
    judgment = call_agent("claude-judge", f"{session_base}:judge", judge_prompt, timeout=180)
    print("완료", file=sys.stderr)

    return {
        "topic": topic,
        "rounds": rounds,
        "session": session_base,
        "debate": full_context,
        "judgment": judgment,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Claude ↔ GPT 멀티에이전트 토론 파이프라인")
    parser.add_argument("topic", help="토론 주제")
    parser.add_argument("--rounds", "-r", type=int, default=10, help="라운드 수 (기본 10)")
    parser.add_argument(
        "--save-transcript",
        default="",
        help="If set, write full transcript markdown to this path.",
    )
    args = parser.parse_args()

    print(f"토론 시작: {args.topic} ({args.rounds}라운드)", file=sys.stderr)
    result = run_debate(topic=args.topic, rounds=args.rounds)

    if args.save_transcript:
        try:
            md = []
            md.append(f"# Debate Transcript\n")
            md.append(f"- 주제: {result['topic']}\n")
            md.append(f"- 라운드: {result['rounds']}\n")
            md.append(f"- 세션: {result['session']}\n\n")
            md.append("## 토론 원문\n\n")
            md.append(result["debate"] + "\n\n")
            md.append("## Judge 결론\n\n")
            md.append(result["judgment"].strip() + "\n")
            with open(args.save_transcript, "w", encoding="utf-8") as f:
                f.write("".join(md))
        except Exception as e:
            print(f"[warn] failed to save transcript: {e}", file=sys.stderr)

    print("\n===DEBATE_RESULT===")
    print(f"주제: {result['topic']}")
    print(f"\n{result['judgment']}")
    print("===END===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
