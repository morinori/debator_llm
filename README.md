# Debator

Debator is a multi-agent debate pipeline built on OpenClaw.  
Given a topic, `claude-debater` and `gpt-debater` argue in alternating rounds, and `claude-judge` produces the final summary.

## Files

- `skills/debate/scripts/debate.py`: main debate runner
- `skills/debate/SKILL.md`: skill behavior and trigger rules
- `openclaw.json`: example agent registration
- `workspace/debate-agents/`: agent workspace templates

## Flow

1. Accept a topic.
2. Let Claude speak first.
3. Let GPT respond to Claude.
4. Repeat for the configured number of rounds.
5. Ask the judge to produce the final conclusion.

The script writes progress logs to `stderr` and prints the final result to `stdout` between these markers:

```text
===DEBATE_RESULT===
...
===END===
```

## Requirements

- `python3`
- `openclaw` CLI
- A working `openclaw agent` environment
- `BRAVE_API_KEY` if you want keyword-based web search before debate execution
- Three registered agents in `openclaw.json`
  - `claude-debater`
  - `gpt-debater`
  - `claude-judge`

## Setup

1. Install and verify `openclaw`.

```bash
openclaw --version
```

2. Make sure the agent workspaces exist under your OpenClaw workspace.

```bash
mkdir -p <OPENCLAW_HOME>/workspace/debate-agents
cp -R workspace/debate-agents/claude-debater <OPENCLAW_HOME>/workspace/debate-agents/
cp -R workspace/debate-agents/gpt-debater <OPENCLAW_HOME>/workspace/debate-agents/
cp -R workspace/debate-agents/claude-judge <OPENCLAW_HOME>/workspace/debate-agents/
```

3. Configure the web search key if you want OpenClaw to enrich certain topics with live search results.

Example:

```json
{
  "env": {
    "vars": {
      "BRAVE_API_KEY": "YOUR_BRAVE_API_KEY"
    }
  }
}
```

Without `BRAVE_API_KEY`, the core debate pipeline still works, but keyword-triggered web search should be considered unavailable.

4. Register the agents in your OpenClaw config.

Example:

```json
{
  "env": {
    "vars": {
      "BRAVE_API_KEY": "YOUR_BRAVE_API_KEY"
    }
  },
  "agents": {
    "list": [
      {
        "id": "claude-debater",
        "name": "claude-debater",
        "workspace": "<OPENCLAW_HOME>/workspace/debate-agents/claude-debater",
        "model": "anthropic/claude-opus-4-5-20251101"
      },
      {
        "id": "gpt-debater",
        "name": "gpt-debater",
        "workspace": "<OPENCLAW_HOME>/workspace/debate-agents/gpt-debater",
        "model": "openai-codex/gpt-5.2"
      },
      {
        "id": "claude-judge",
        "name": "claude-judge",
        "workspace": "<OPENCLAW_HOME>/workspace/debate-agents/claude-judge",
        "model": "openai-codex/gpt-5.2"
      }
    ]
  }
}
```

5. Verify that the agents are available.

```bash
openclaw agents list
```

## Usage

In OpenClaw, this project is intended to be used through chat triggers rather than calling the script manually.

Chat trigger:

```text
/debate Can AI replace human creativity?
```

Extended output / full transcript trigger:

```text
/debate-full Can AI replace human creativity?
```

Typical behavior:

- `/debate`: run the standard debate flow and return the final judged summary
- `/debate-full`: run the same debate flow, save the transcript, and send the full `.md` file as an attachment

Script entrypoint:

```bash
python3 skills/debate/scripts/debate.py "Can AI replace human creativity?"
```

Set the number of rounds:

```bash
python3 skills/debate/scripts/debate.py "Does remote work improve team productivity?" --rounds 5
```

Save the full transcript:

```bash
python3 skills/debate/scripts/debate.py "Does open source weaken corporate competitiveness?" \
  --rounds 3 \
  --save-transcript transcript.md
```

## Output Format

The judge is prompted to return a final summary with these sections:

- `Core Issues`
- `Points of Agreement`
- `Unresolved Questions`
- `Final Conclusion`

## OpenClaw Behavior

The current OpenClaw workspace rules define these command behaviors:

- `/debate` and `/debate-full` both parse the topic and optional round count such as `3라운드`
- default round count is `10`
- topics containing market or macro keywords may trigger a web search first and append a short fact card to the debate prompt
- that web search flow requires `BRAVE_API_KEY` to be configured in OpenClaw
- the pipeline sends a short status notice before execution
- `/debate-full` saves the transcript under `<OPENCLAW_HOME>/workspace/tmp/debate/`

## Note

In this repository, `<OPENCLAW_HOME>` is a placeholder for your actual OpenClaw home directory.  
If your runtime does not expand `~` inside JSON values, prefer an explicit absolute path in the real config while keeping placeholders in shared documentation.
Agent definitions, workspace layout, and model selection are intentionally left configurable in the real OpenClaw deployment.
