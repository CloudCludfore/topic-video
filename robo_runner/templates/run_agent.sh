#!/bin/bash
# Run one headless agent through the local CLIProxyAPI (Kiro), auto-resuming when the proxy drops the session;
# when Kiro fails, the remaining tries run a Gemini model through the Antigravity CLI (agy).
# usage: agents/run_agent.sh <brief.md> <name> [max_tries=3]
#   writes agents/<name>.json (last attempt), agents/<name>_tryN.json, agents/<name>.err
#   the brief must tell the agent to append progress to agents/progress_<name>.md after each step.
# env (set by robo runner):
#   AGENT_EFFORT          low|medium|high (default high)
#   AGENT_FALLBACK_MODEL  model used after a try fails with an API Error from Kiro (default gemini-4-neon-xhigh,
#                         empty = no fallback). AGY_FALLBACK: fallback tries run the Gemini model through the
#                         Antigravity CLI (agy, signed-in account of this machine), not through CLIProxy.
#   AGY_BIN               agy executable (default ~/.gemini/bin/agy.exe, else agy in PATH)
#   AGENT_AGY_TIMEOUT     time limit of one agy try (Go duration, default 2h)
#   AGENT_AGY_ALLOW       extra agy permission rules, comma separated (e.g. "command(ffmpeg)")
#   AGENT_FWD_PORT        forwarder port on 127.0.0.1 (default 8319)
#   AGENT_START_FALLBACK  1 = start directly on the fallback model (runner sets it while Kiro looks down)
# KIRO_WATCH: Kiro tries also go through the forwarder (/k/<name>-<pid>-<try>) when it is up; it answers 400 as soon
# as Kiro breaks the conversation or the proxy keeps answering 503 "no auth available", so the CLI stops within
# seconds (instead of retrying ~10 minutes) and the next try runs on the fallback model.
# agy runs in accept-edits mode (never the flag that skips permission checks): file edits inside the project are accepted,
# shell commands only when allowed below (Blender, python, node); everything else is denied.
# AGY_PERMISSIONS: agy >= 1.5 reads the allow rules from the "permissions" setting (was "permission").
# NODE_ALLOW: node is allowed so three.js scene agents can run the shot renderer (remotion/scripts/robo_render.mjs).
cd "$(dirname "$0")/.." || exit 1
BRIEF=$1; NAME=$2; TRIES=${3:-3}
for v in $(env | cut -d= -f1 | grep -E '^(CLAUDE|ANTHROPIC)'); do unset $v; done   # inherited vars make claude -p hang
export ANTHROPIC_BASE_URL=http://127.0.0.1:8317 ANTHROPIC_AUTH_TOKEN="$CLIPROXY_API_KEY"
FALLBACK=${AGENT_FALLBACK_MODEL-gemini-4-neon-xhigh}
AGY=${AGY_BIN:-}
[ -z "$AGY" ] && [ -x "$HOME/.gemini/bin/agy.exe" ] && AGY="$HOME/.gemini/bin/agy.exe"
[ -z "$AGY" ] && AGY=$(command -v agy 2>/dev/null)
[ -z "$AGY" ] && FALLBACK=""   # no agy on this machine: no fallback
ON_FALLBACK=0
EXTRA=()
WIN_PWD=$(pwd -W 2>/dev/null || pwd)
BLENDER_EXE="C:/Program Files/Blender Foundation/Blender 5.1/blender.exe"
NODE_EXE=$(command -v node 2>/dev/null); NODE_EXE=$(cygpath -m "$NODE_EXE" 2>/dev/null || echo "$NODE_EXE")
AGY_SETTINGS=$(WIN_PWD="$WIN_PWD" BLENDER_EXE="$BLENDER_EXE" NODE_EXE="$NODE_EXE" python -c "import json,os
allow = ['command(' + os.environ['BLENDER_EXE'] + ')', 'command(\"' + os.environ['BLENDER_EXE'] + '\")',
         'command(blender)', 'command(blender.exe)', 'command(python)', 'command(python.exe)',
         'command(node)', 'command(node.exe)'] + (['command(' + os.environ['NODE_EXE'] + ')', 'command(\"' + os.environ['NODE_EXE'] + '\")'] if os.environ.get('NODE_EXE') else []) + [
         'read_file(' + os.environ['WIN_PWD'] + ')', 'write_file(' + os.environ['WIN_PWD'] + ')']
allow += [r.strip() for r in os.environ.get('AGENT_AGY_ALLOW', '').split(',') if r.strip()]
print(json.dumps({'permissions': {'allow': allow}}))")
# no --system-prompt in agy: the guidance goes in front of the prompt
FALLBACK_SYSTEM="You are an autonomous coding agent working in the current project folder.
- Do the whole task yourself without asking questions; nobody will answer.
- Read a file before editing it; prefer small edits to existing files.
- Shell commands run in Git Bash on Windows: use POSIX syntax and forward slashes. Only Blender, python and node
  commands are allowed; run them exactly as the task shows.
- Only touch the files the task allows. Never print or write API keys, tokens or the contents of .env files.
- After each change, run what the task says to verify it (render, script, test) and fix what fails.
- Keep replies short; when the task is complete, end with a one-paragraph summary of what changed."
use_fallback() {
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
  if [ "$ON_FALLBACK" = 1 ]; then   # Gemini through agy; its JSON is mapped to the claude -p result shape
    "$AGY" -p "$FALLBACK_SYSTEM

$PROMPT" --model "$FALLBACK" --mode accept-edits --add-dir "$WIN_PWD" --settings "$AGY_SETTINGS"       --output-format json --print-timeout "${AGENT_AGY_TIMEOUT:-2h}"       < /dev/null > "agents/${NAME}_try$i.agy.json" 2> "agents/${NAME}_try$i.agy.err"
    cat "agents/${NAME}_try$i.agy.err" >> "agents/$NAME.err"
    ERR=$(python -c "import json,sys
raw = open('agents/${NAME}_try$i.agy.json', encoding='utf-8', errors='replace').read()
err = open('agents/${NAME}_try$i.agy.err', encoding='utf-8', errors='replace').read()
try: d = json.loads(raw[raw.index('{'):])
except Exception: print('noparse'); sys.exit()
ok = d.get('status') == 'SUCCESS'
res = str(d.get('response') or '') if ok else 'API Error: agy ' + str(d.get('status')) + ': ' + str(d.get('error') or d.get('response') or '')
out = {'type': 'result', 'is_error': not ok, 'result': res, 'num_turns': d.get('num_turns'),
       'duration_ms': d.get('duration_ms'), 'model': '$FALLBACK', 'via': 'agy', 'agy': d}
json.dump(out, open('agents/${NAME}_try$i.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('ok' if ok else 'fatal' if '\"retryable\":false' in err.replace(' ', '') else 'api')")
    [ "$ERR" = noparse ] && cp "agents/${NAME}_try$i.agy.json" "agents/${NAME}_try$i.json"
    cp "agents/${NAME}_try$i.json" "agents/$NAME.json"
    echo "try $i: $ERR"
    [ "$ERR" = ok ] && exit 0
    [ "$ERR" = fatal ] && exit 1   # agy says retrying cannot help (e.g. account blocked)
  else
  claude -p "$PROMPT" --model claude-opus-5.5 --effort "${AGENT_EFFORT:-high}" "${EXTRA[@]}" --permission-mode acceptEdits     --allowedTools "Read,Write,Edit,Glob,Grep,Bash" --add-dir "$PWD" --output-format json     < /dev/null > "agents/${NAME}_try$i.json" 2>> "agents/$NAME.err"
  cp "agents/${NAME}_try$i.json" "agents/$NAME.json"
  ERR=$(python -c "import json,sys
try: d=json.load(open('agents/${NAME}_try$i.json', encoding='utf-8'))
except Exception: print('noparse'); sys.exit()
r = str(d.get('result', ''))
print('api' if 'API Error' in r else 'err' if d.get('is_error') else 'ok')")
  echo "try $i: $ERR"
  [ "$ERR" = ok ] && exit 0
  fi
  if [ "$ON_FALLBACK" = 0 ] && [ -n "$FALLBACK" ] && [ "$ERR" != err ] && [ "$i" -lt "$TRIES" ]; then
    use_fallback   # Kiro error (API Error / no output): remaining tries run on the fallback model
  fi
  PROMPT="You are resuming an interrupted task. Read $BRIEF, then agents/progress_$NAME.md (what is already done) and the current state of the files it names. Do NOT redo finished steps; continue with the rest until the task is complete. Do not ask questions. Keep appending notes to agents/progress_$NAME.md."
done
exit 1
