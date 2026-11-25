#!/bin/bash
# Run one headless agent through the local CLIProxyAPI, auto-resuming when the proxy drops the session.
# usage: agents/run_agent.sh <brief.md> <name> [max_tries=3]
#   writes agents/<name>.json (last attempt), agents/<name>_tryN.json, agents/<name>.err
#   the brief must tell the agent to append progress to agents/progress_<name>.md after each step.
# env (set by robo runner):
#   AGENT_EFFORT          low|medium|high (default high)
#   AGENT_FALLBACK_MODEL  model used after a try fails with an API Error from Kiro (default gemini-4-neon-xhigh,
#                         empty = no fallback). Claude CLI only accepts Claude model names, so fallback tries keep
#                         --model claude-opus-5.5 and go through the runner's forwarder, which renames the model.
#   AGENT_FWD_PORT        forwarder port on 127.0.0.1 (default 8319)
#   AGENT_START_FALLBACK  1 = start directly on the fallback model (runner sets it while Kiro looks down)
# KIRO_WATCH: Kiro tries also go through the forwarder (/k/<name>-<pid>-<try>) when it is up; it answers 400 as soon
# as Kiro breaks the conversation or the proxy keeps answering 503 "no auth available", so the CLI stops within
# seconds (instead of retrying ~10 minutes) and the next try runs on the fallback model.
cd "$(dirname "$0")/.." || exit 1
BRIEF=$1; NAME=$2; TRIES=${3:-3}
for v in $(env | cut -d= -f1 | grep -E '^(CLAUDE|ANTHROPIC)'); do unset $v; done   # inherited vars make claude -p hang
export ANTHROPIC_BASE_URL=http://127.0.0.1:8317 ANTHROPIC_AUTH_TOKEN="$CLIPROXY_API_KEY"
FALLBACK=${AGENT_FALLBACK_MODEL-gemini-4-neon-xhigh}
ON_FALLBACK=0
EXTRA=()
# FALLBACK_SYSTEM: the Gemini upstream answers 429 "Resource has been exhausted" to requests carrying the CLI's
# default system prompt, so fallback tries replace it (the forwarder also drops the SDK identity line).
FALLBACK_SYSTEM="You are an autonomous coding agent working in the current project folder through the tools Read, Write, Edit, Glob, Grep and Bash.
- Do the whole task yourself without asking questions; nobody will answer.
- Read a file before editing it; prefer Edit for small changes and Write for new files.
- Bash runs Git Bash on Windows: use POSIX syntax and forward slashes. Run long commands with a timeout.
- Only touch the files the task allows. Never print or write API keys, tokens or the contents of .env files.
- After each change, run what the task says to verify it (render, script, test) and fix what fails.
- Keep replies short; when the task is complete, end with a one-paragraph summary of what changed."
use_fallback() {   # --settings beats ~/.claude/settings.json, which may pin ANTHROPIC_BASE_URL
  EXTRA=(--settings "{\"env\":{\"ANTHROPIC_BASE_URL\":\"http://127.0.0.1:${AGENT_FWD_PORT:-8319}/m/$FALLBACK\"}}"
         --system-prompt "$FALLBACK_SYSTEM")
  ON_FALLBACK=1
  echo "model: $FALLBACK"
}
[ -n "$FALLBACK" ] && [ "${AGENT_START_FALLBACK:-0}" = 1 ] && use_fallback
FWD_UP=0
curl -s -o /dev/null -m 2 "http://127.0.0.1:${AGENT_FWD_PORT:-8319}/" && FWD_UP=1
PROMPT="Read $BRIEF and carry out the task fully and autonomously: you must EDIT the files it names, render, inspect and iterate until done. Do not stop after analysis. Do not ask questions. Append a 1-3 line note to agents/progress_$NAME.md after each finished step."
for i in $(seq 1 "$TRIES"); do
  if [ "$ON_FALLBACK" = 0 ] && [ "$FWD_UP" = 1 ]; then
    EXTRA=(--settings "{\"env\":{\"ANTHROPIC_BASE_URL\":\"http://127.0.0.1:${AGENT_FWD_PORT:-8319}/k/$NAME-$$-$i\"}}")
  fi
  claude -p "$PROMPT" --model claude-opus-5.5 --effort "${AGENT_EFFORT:-high}" "${EXTRA[@]}" --permission-mode acceptEdits \
    --allowedTools "Read,Write,Edit,Glob,Grep,Bash" --add-dir "$PWD" --output-format json \
    < /dev/null > "agents/${NAME}_try$i.json" 2>> "agents/$NAME.err"
  cp "agents/${NAME}_try$i.json" "agents/$NAME.json"
  ERR=$(python -c "import json,sys
try: d=json.load(open('agents/${NAME}_try$i.json', encoding='utf-8'))
except Exception: print('noparse'); sys.exit()
r = str(d.get('result', ''))
print('api' if 'API Error' in r else 'err' if d.get('is_error') else 'ok')")
  echo "try $i: $ERR"
  [ "$ERR" = ok ] && exit 0
  if [ "$ON_FALLBACK" = 0 ] && [ -n "$FALLBACK" ] && [ "$ERR" != err ] && [ "$i" -lt "$TRIES" ]; then
    use_fallback   # Kiro error (API Error / no output): remaining tries run on the fallback model
  fi
  PROMPT="You are resuming an interrupted task. Read $BRIEF, then agents/progress_$NAME.md (what is already done) and the current state of the files it names. Do NOT redo finished steps; continue with the rest until the task is complete. Do not ask questions. Keep appending notes to agents/progress_$NAME.md."
done
exit 1
