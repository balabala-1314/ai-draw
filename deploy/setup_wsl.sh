#!/bin/sh
# One-time (and after requirements change) setup in B's WSL, as the `science` user:
#   sh /mnt/d/02_AI/Projects/ai-draw/deploy/setup_wsl.sh
set -e
REPO=/mnt/d/02_AI/Projects/ai-draw
ENV=$HOME/envs/figkit
[ -x "$ENV/bin/python" ] || python3 -m venv "$ENV"
"$ENV/bin/pip" install -q --upgrade pip
"$ENV/bin/pip" install -q -r "$REPO/requirements.txt"
mkdir -p "$HOME/bin"
cp "$REPO/deploy/figcall" "$HOME/bin/figcall"
chmod +x "$HOME/bin/figcall"
"$HOME/bin/figcall" presets >/dev/null && echo "figcall ready: $("$ENV/bin/python" -c 'import matplotlib;print("matplotlib",matplotlib.__version__)')"
