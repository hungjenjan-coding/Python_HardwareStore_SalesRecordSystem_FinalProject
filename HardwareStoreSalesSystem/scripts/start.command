#!/bin/bash
# ============================================================
# start.command - double-click this file to open the program.
# First time on a new Mac: run setup.command first.
# (macOS version of start.bat)
#
# NOTE: the .command files are kept in the "scripts" folder (the owner uses Windows).
# To use them on a Mac, copy them next to main.py first.
# ============================================================

pause() {
    echo
    read -n 1 -s -r -p "Press any key to close this window..."
    echo
}

# Go to the folder this file is in, so main.py is found
# no matter where the file was double-clicked from.
cd "$(dirname "$0")" || exit 1

# These files are kept in the "scripts" folder. They only work when copied next to main.py.
if [ ! -f main.py ]; then
    echo "This file must be in the same folder as main.py."
    echo "Copy it next to main.py (not the scripts folder), then double-click it again."
    pause
    exit 1
fi

# Use the Python that setup.command prepared (.venv).
PY=".venv/bin/python"

# Check that Python and the packages are installed (setup.command installs them).
if [ ! -x "$PY" ] || ! "$PY" -c "import PyQt6, docx, docxtpl" >/dev/null 2>&1; then
    echo "Setup has not been completed yet."
    echo "Please double-click setup.command first, then double-click start.command again."
    pause
    exit 1
fi

# Run the program. This line waits until the window is closed.
"$PY" main.py
code=$?

# If the program crashed (exit code not 0), keep the console open
# so the error message can be read.
if [ $code -ne 0 ]; then
    pause
fi
exit $code
