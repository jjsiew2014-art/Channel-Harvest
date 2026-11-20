#!/usr/bin/env bash
set -euo pipefail

# Resolve script directory (works when double-clicked from Finder)
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "======================================================================"
echo "  Channel Harvest - macOS (Apple Silicon) Quick Test Launcher"
echo "======================================================================"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "[ERROR] This .command launcher is intended for macOS."
  exit 1
fi

ARCH="$(uname -m)"
if [[ "$ARCH" != "arm64" ]]; then
  echo "[WARNING] Detected architecture '$ARCH' (expected Apple Silicon 'arm64')."
fi

# Locate Python 3.10+ (prefer Apple Silicon Homebrew Python)
PYTHON_BIN=""
for cand in \
  /opt/homebrew/bin/python3.12 \
  /opt/homebrew/bin/python3.13 \
  /opt/homebrew/bin/python3.11 \
  /opt/homebrew/bin/python3.10 \
  /opt/homebrew/bin/python3 \
  /usr/local/bin/python3.12 \
  /usr/local/bin/python3 \
  "$(command -v python3 || true)"; do
  if [[ -n "$cand" && -x "$cand" ]]; then
    if "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
      PYTHON_BIN="$cand"
      break
    fi
  fi
done

if [[ -z "$PYTHON_BIN" ]]; then
  echo "[ERROR] Python 3.10+ not found. Install via Homebrew: brew install python@3.12"
  read -r -p "Press Enter to exit..."
  exit 1
fi

echo "[INFO] Using Python: $PYTHON_BIN ($($PYTHON_BIN --version))"

VENV_DIR="$SCRIPT_DIR/.venv_mac"
DEPS_STAMP="$VENV_DIR/.deps_installed"

if [[ ! -d "$VENV_DIR" ]]; then
  echo "[INFO] Creating macOS virtual environment at .venv_mac ..."
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

VENV_PY="$VENV_DIR/bin/python"
REQ_HASH="$(shasum -a 256 "$SCRIPT_DIR/requirements-mac.txt" "$SCRIPT_DIR/requirements.txt" | shasum -a 256 | awk '{print $1}')"

if [[ ! -f "$DEPS_STAMP" ]] || [[ "$(cat "$DEPS_STAMP" 2>/dev/null || true)" != "$REQ_HASH" ]]; then
  echo "[INFO] Installing / updating macOS dependencies (requirements-mac.txt)..."
  "$VENV_PY" -m pip install --upgrade pip
  "$VENV_PY" -m pip install -r "$SCRIPT_DIR/requirements-mac.txt"
  echo "$REQ_HASH" > "$DEPS_STAMP"
else
  echo "[INFO] Dependencies up to date."
fi

# Helpful runtime binary hints (non-blocking)
if ! command -v ffmpeg >/dev/null 2>&1 && [[ ! -x "$SCRIPT_DIR/runtime/ffmpeg" ]]; then
  echo "[TIP] ffmpeg not found in PATH or runtime/. Install via: brew install ffmpeg"
fi
if ! command -v deno >/dev/null 2>&1 && [[ ! -x "$SCRIPT_DIR/runtime/deno" ]]; then
  echo "[TIP] deno not found in PATH or runtime/. Install via: brew install deno"
fi

echo "[INFO] Launching Channel Harvest..."
set +e
"$VENV_PY" "$SCRIPT_DIR/app.py"
EXIT_CODE=$?
set -e

if [[ $EXIT_CODE -ne 0 ]]; then
  echo ""
  echo "[ERROR] Channel Harvest exited with code $EXIT_CODE."
  read -r -p "Press Enter to close..."
fi
exit $EXIT_CODE
