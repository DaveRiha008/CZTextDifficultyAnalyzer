#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "==================================================="
echo "  CZTextAnalyzer - First-Time Setup (macOS)"
echo "==================================================="
echo "  The MacOS version has not been tested - in case of issues, please contact riha.david008@gmail.com"
echo "==================================================="
echo ""

find_python() {
    PYTHON_BIN=""
    for candidate in         "python3.12"         "/opt/homebrew/bin/python3.12"         "/usr/local/bin/python3.12"         "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12"; do
        if command -v "$candidate" >/dev/null 2>&1; then
            PYTHON_BIN="$(command -v "$candidate")"
            return 0
        elif [ -x "$candidate" ]; then
            PYTHON_BIN="$candidate"
            return 0
        fi
    done
    return 1
}

# 1. Check if Python 3.12 is already installed; if not, install automatically
if ! find_python; then
    echo "[0/3] Python 3.12 was not found. Installing automatically..."
    echo ""

    # Attempt 1: Install via Homebrew if available
    BREW_BIN=""
    for b in "brew" "/opt/homebrew/bin/brew" "/usr/local/bin/brew"; do
        if command -v "$b" >/dev/null 2>&1; then
            BREW_BIN="$(command -v "$b")"
            break
        elif [ -x "$b" ]; then
            BREW_BIN="$b"
            break
        fi
    done

    if [ -n "$BREW_BIN" ]; then
        echo "Attempting installation via Homebrew..."
        "$BREW_BIN" install python@3.12 || true
        find_python || true
    fi

    # Attempt 2: Fallback to official python.org universal2 .pkg installer
    if [ -z "$PYTHON_BIN" ]; then
        echo "Downloading official Python 3.12.8 macOS installer from python.org..."
        PKG_PATH="/tmp/python-3.12.8-macos11.pkg"
        curl -fSL -o "$PKG_PATH" "https://www.python.org/ftp/python/3.12.8/python-3.12.8-macos11.pkg"
        echo "Installing Python 3.12.8 (administrator password may be required)..."
        sudo installer -pkg "$PKG_PATH" -target /
        rm -f "$PKG_PATH"
        find_python || true
    fi

    if [ -z "$PYTHON_BIN" ]; then
        echo "[ERROR] Could not locate Python 3.12 after installation."
        echo "Please install Python 3.12 manually from https://www.python.org/downloads/macos/ and re-run setup.sh."
        exit 1
    fi
fi

echo "Found Python 3.12: $PYTHON_BIN"
echo ""

# 2. Create virtual environment
if [ ! -f ".venv/bin/python" ]; then
    echo "[1/3] Creating Python 3.12 virtual environment..."
    "$PYTHON_BIN" -m venv .venv
else
    echo "[1/3] Virtual environment already exists."
fi

# 3. Install dependencies
echo "[2/3] Installing NLP packages (ufal.udpipe, ufal.nametag)..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install ufal.udpipe ufal.nametag

# 4. Ensure executable permissions, directories, and model files
echo "[3/3] Verifying project directories and model files..."
chmod +x run.sh src/*.py 2>/dev/null || true
mkdir -p data/game_texts output

MISSING=0
for req_file in     "data/models/czech-pdt-ud-2.5-191206.udpipe"     "data/models/czech-cnec2.0-140304.ner"     "data/cnk_freq_list.tsv"; do
    if [ ! -f "$req_file" ]; then
        echo "[WARNING] Missing required file: $req_file"
        MISSING=1
    fi
done

echo ""
if [ "$MISSING" -eq 1 ]; then
    echo "Setup finished, but one or more files in data/ are missing."
    echo "Add them before running ./run.sh."
else
    echo "[SUCCESS] Setup complete! You can now run ./run.sh (or bash run.sh) to analyze texts."
fi
