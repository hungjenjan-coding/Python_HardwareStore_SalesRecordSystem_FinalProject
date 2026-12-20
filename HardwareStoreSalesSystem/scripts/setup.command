#!/bin/bash
# ============================================================
# setup.command - run this once on a new Mac.
# Installs Python if it is missing, then the packages listed in
# requirements.txt. After that, use start.command to open the program.
# (macOS version of setup.bat)
#
# NOTE: the .command files are kept in the "scripts" folder (the owner uses Windows).
# To use them on a Mac, copy them next to main.py first.
#
# First time only: make the .command files runnable, in Terminal:
#   chmod +x setup.command start.command update.command
# If macOS says the file is from an unidentified developer:
#   right-click the file -> Open -> Open.
# ============================================================

pause() {
    echo
    read -n 1 -s -r -p "Press any key to close this window..."
    echo
}

# Go to the folder this file is in, so requirements.txt is found
# no matter where the file was double-clicked from.
cd "$(dirname "$0")" || exit 1

# These files are kept in the "scripts" folder. They only work when copied next to main.py.
if [ ! -f main.py ]; then
    echo "This file must be in the same folder as main.py."
    echo "Copy it next to main.py (not the scripts folder), then double-click it again."
    pause
    exit 1
fi

# ---------- Step 1: find Python 3 ----------
# Try "python3" first, then plain "python" (must be version 3).
PY=""
if python3 --version >/dev/null 2>&1; then
    PY="python3"
elif python --version 2>&1 | grep -q "Python 3"; then
    PY="python"
fi

# ---------- No Python: install it with Homebrew ----------
if [ -z "$PY" ]; then
    echo "Python was not found. Installing Python 3.12..."
    echo
    if command -v brew >/dev/null 2>&1; then
        if brew install python@3.12; then
            echo
            echo "Python is installed."
            echo "Please close this window and double-click setup.command again to install the packages."
            echo "(A newly installed Python is only visible in a new window.)"
            pause
            exit 0
        fi
    fi
    echo
    echo "Automatic Python installation failed (or Homebrew is not installed)."
    echo "Please install Python 3 from python.org (or install Homebrew from brew.sh),"
    echo "then double-click setup.command again."
    pause
    exit 1
fi

# ---------- Step 2: install the packages ----------
# The packages go into a private folder (.venv) next to this file.
# Newer Homebrew Python refuses to install packages system-wide, and this
# keeps the program's packages separate from everything else on the Mac.
echo "Installing packages, please wait..."
echo
if ! "$PY" -m venv .venv || ! .venv/bin/python -m pip install -r requirements.txt; then
    echo
    echo "Package installation failed. Check the internet connection and run setup.command again."
    pause
    exit 1
fi

echo
echo "Setup complete. From now on, just double-click start.command to open the program."
pause
exit 0
