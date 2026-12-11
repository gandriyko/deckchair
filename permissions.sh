#!/bin/zsh
# Check and grant the macOS permissions Deckchair needs: Accessibility and Screen Recording.
#
# macOS grants them to the terminal app that runs the MCP server, not to Deckchair. This script
# finds that app (Herdr Core, Ghostty, kitty, iTerm, Terminal or any other), checks both
# permissions and opens System Settings at each one that is missing.
#
#   ./permissions.sh               interactive: open the missing panes one by one, then check
#   ./permissions.sh --check       check only: no windows, no prompts; exit 0 = all granted
#   ./permissions.sh --app NAME    use NAME as the app instead of detecting it

set -u

script=${0:A}  # in a function $0 is the function name

usage() { sed -n "8,10s/^# *//p" "$script"; }

mode=interactive
app=""
how=""
while (( $# )); do
  case $1 in
    --check) mode=check ;;
    --app)   (( $# > 1 )) || { usage >&2; exit 2; }; app=$2; how="given with --app"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done

# --- Which app gets the permissions -------------------------------------------------------------
# Walk up the process tree to the first app bundle: macOS asks about that app. The first match
# wins, so Herdr Core is found before a terminal that runs Herdr. $TERM_PROGRAM alone is wrong
# under Herdr: Herdr embeds Ghostty and sets TERM_PROGRAM=ghostty.
app_from_path() {
  case $1 in
    *"/Herdr Core.app/"*|*/herdr-core) print "Herdr Core" ;;
    */Ghostty.app/*)                   print "Ghostty" ;;
    */kitty.app/*)                     print "kitty" ;;
    */iTerm.app/*)                     print "iTerm" ;;
    */Terminal.app/*)                  print "Terminal" ;;
    *.app/Contents/MacOS/*)            print "${${1%%.app/Contents/MacOS/*}:t}" ;;
  esac
}

if [[ -z $app ]]; then
  pid=$$
  while (( pid > 1 )); do
    app=$(app_from_path "$(ps -o comm= -p $pid)")
    [[ -n $app ]] && { how="process tree"; break; }
    pid=$(ps -o ppid= -p $pid | tr -d ' ')
    [[ -n $pid ]] || break
  done
fi

# The tree breaks under tmux, screen or ssh: the server's parent is launchd. Fall back to the
# environment, which the terminal sets for its children.
if [[ -z $app ]]; then
  how="from the environment: no app in the process tree, tmux or ssh?"
  if   [[ -n ${HC_TERMINAL_ID:-} ]];  then app="Herdr Core"
  elif [[ -n ${KITTY_WINDOW_ID:-} ]]; then app="kitty"
  else
    case ${TERM_PROGRAM:-} in
      ghostty)        app="Ghostty" ;;
      iTerm.app)      app="iTerm" ;;
      Apple_Terminal) app="Terminal" ;;
      *)              app="your terminal app"; how="unknown" ;;
    esac
  fi
fi

# --- Check --------------------------------------------------------------------------------------
# Both calls only read the state: they never show a macOS prompt. They report on the app that
# started this script, so run it from the app that runs the agent. Prints "<accessibility> <screen>",
# 1 = granted.
check() {
  /usr/bin/python3 -I -c '
import ctypes
ax = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
cg = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
ax.AXIsProcessTrusted.restype = ctypes.c_bool
cg.CGPreflightScreenCaptureAccess.restype = ctypes.c_bool
print(int(ax.AXIsProcessTrusted()), int(cg.CGPreflightScreenCaptureAccess()))
'
}

status() { (( $1 )) && print "OK" || print "MISSING"; }

report() {
  local ax=$1 sr=$2
  print "App:               $app ($how)"
  print "Accessibility:     $(status $ax)"
  print "Screen Recording:  $(status $sr)"
}

read -r ax sr <<< "$(check)"

if [[ $mode == check ]]; then
  report $ax $sr
  (( ax && sr )) && exit 0
  print
  print "Ask the user to run, in $app: $script"
  exit 1
fi

# --- Interactive --------------------------------------------------------------------------------
report $ax $sr
if (( ax && sr )); then
  print
  print "All permissions are granted. Nothing to do."
  exit 0
fi

if [[ ! -t 0 ]]; then
  print -u2 "This mode waits for Enter. Run it in a terminal, or use --check."
  exit 2
fi

pane="x-apple.systempreferences:com.apple.preference.security"

grant() {
  local title=$1 anchor=$2
  print
  print "== $title =="
  print "Turn on: $app. If it is not in the list, click + and add it."
  open "$pane?$anchor"
  read -r "?Press Enter when done... "
}

(( ax )) || grant "Accessibility (mouse and keyboard)" "Privacy_Accessibility"
(( sr )) || grant "Screen Recording (screenshots and video)" "Privacy_ScreenCapture"

print
print "== Check =="
read -r ax sr <<< "$(check)"
report $ax $sr
print
if (( ax && sr )); then
  print "Done. Quit and reopen $app, then start a new agent session."
  exit 0
fi
print "Still missing. Screen Recording often shows only after a restart:"
print "quit and reopen $app, then run this again."
exit 1
