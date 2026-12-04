#!/usr/bin/env bash
# Optional portable Ollama for this Ubuntu x86-64 / WSL2 lab only.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
lab=${DCIM_LAB:-$HOME/.local/share/dcim-assistant-lab}
[[ $lab = /* && $EUID != 0 && $(uname -m) = x86_64 ]] || exit 1
mkdir -p "$lab"
[[ -O $lab && ! -L $lab && $(stat -c %a "$lab") = 700 ]] || {
  echo 'Use a private directory owned by this user (mode 700).' >&2; exit 1;
}
mkdir -p "$lab/ollama"
cd "$lab/ollama"
export HOME="$PWD" OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1
export OLLAMA_MODELS="$PWD/.ollama/models" OLLAMA_CONTEXT_LENGTH=8192
export DCIM_LLM_MODEL=${DCIM_LLM_MODEL:-qwen3:4b}
case "${1:-help}" in
 install)
  digest=cd138f8e33433ad7d5c227859e7dc04f6333e69fb1ad1729da5d972602064d7b
  check() { echo "$digest  ollama.tar.zst" | sha256sum -c -; }
  if ! check 2>/dev/null; then
    curl -fL --retry 3 -C - -o ollama.tar.zst \
      https://github.com/ollama/ollama/releases/download/v0.40.21/ollama-linux-amd64.tar.zst
    check
  fi
  export PATH="$PWD/pkg/usr/bin:$PATH"
  if ! command -v zstd >/dev/null; then
    apt download zstd
    for f in zstd_*.deb; do dpkg-deb -x "$f" pkg; done
  fi
  tar --zstd -xf ollama.tar.zst
  ;;
 serve) exec bin/ollama serve ;;
 pull) exec bin/ollama pull "$DCIM_LLM_MODEL" ;;
 check)
  python3 "$here/check_ollama.py"
  bin/ollama ps
  ;;
 unload) exec bin/ollama stop "$DCIM_LLM_MODEL" ;;
 *) echo 'Usage: bash runtime/ollama.sh install | serve | pull | check | unload' ;;
esac
