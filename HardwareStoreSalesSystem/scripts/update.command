#!/bin/bash
# ============================================================
# update.command - double-click this file to update the program.
# (macOS version of update.bat + update.ps1)
# Needs an internet connection. Close the program before updating.
#
# NOTE: the .command files live in the "scripts" folder. To use one, copy it
# next to main.py first (see note_bat.py section 14).
#
# Like update.bat, it replaces everything in the program folder:
#   1. downloads the latest program (a ZIP from GitHub) to a temp folder
#   2. deletes the old "previous" folder
#   3. moves everything in the program folder into "previous"
#      (except ".venv": setup.command made it, and a moved venv stops working)
#   4. puts the new version in the program folder
#   5. copies the whole "local" folder back from "previous"
#   6. puts the .command files that were next to main.py back there
#      (the new version only has them in "scripts")
#   7. runs pip install -r requirements.txt with the .venv Python
# If anything fails in steps 3-6, the old version is put back.
#
# Keep this file pure ASCII (English only), and LF line endings.
# macOS ships bash 3.2: no associative arrays, no ${var,,}.
#
# Test switches (not used by a normal double-click):
#   --zip FILE   use a local zip instead of downloading
#   --zip-url U  download from this address instead of GitHub
#   --yes        do not ask for confirmation
#   --no-pause   do not wait for a key at the end
#   --skip-pip   do not run pip
#   --allow-no-db   do not ask when local/shop.db is missing
# ============================================================

ZIP_URL='https://github.com/hungjenjan-coding/Python_HardwareStore_SalesRecordSystem_FinalProject/archive/refs/heads/main.zip'

# ---------- run from a temp copy ----------
# bash reads a script while it runs, and this file is moved away during the update.
if [ -z "$HW_UPDATE_COPY" ]; then
    APP_DIR="$(cd "$(dirname "$0")" && pwd -P)" || exit 1
    SELF="$(mktemp "${TMPDIR:-/tmp}/hw_update.XXXXXX")" || exit 1
    cp "$0" "$SELF" || exit 1
    HW_UPDATE_COPY=1 HW_APP_DIR="$APP_DIR" exec bash "$SELF" "$@"
fi
APP_DIR="$HW_APP_DIR"
WORK=""
trap 'rm -f "$0"; [ -n "$WORK" ] && rm -rf "$WORK"' EXIT   # $0 is the temp copy here

ZIP_PATH=""; YES=0; NOPAUSE=0; SKIPPIP=0; ALLOW_NO_DB=0
while [ $# -gt 0 ]; do
    case "$1" in
        --zip) ZIP_PATH="$2"; shift ;;
        --zip-url) ZIP_URL="$2"; shift ;;
        --yes) YES=1 ;;
        --no-pause) NOPAUSE=1 ;;
        --skip-pip) SKIPPIP=1 ;;
        --allow-no-db) ALLOW_NO_DB=1 ;;
    esac
    shift
done

wait_end() {
    if [ "$NOPAUSE" -eq 0 ]; then
        echo
        read -n 1 -s -r -p "Press any key to close this window..."
        echo
    fi
}

fail() {
    echo
    echo "$1"
    wait_end
    exit 1
}

# ---------- 0. checks ----------
[ -f "$APP_DIR/main.py" ] || fail "main.py was not found in $APP_DIR. Put this file in the same folder as main.py."

if [ "$YES" -eq 0 ]; then
    echo "This replaces the program with the latest version."
    echo "Your data (the \"local\" folder: shop.db, backups, settings) is kept."
    echo "The current version is saved in the \"previous\" folder."
    read -r -p "Continue? (Y/N) " answer
    case "$answer" in
        [Yy]*) ;;
        *) echo "Cancelled. Nothing was changed."; wait_end; exit 0 ;;
    esac
fi

# The data must be in local/shop.db. If it is somewhere else, the update would leave the new
# version with an EMPTY database (the old one stays in "previous" until the next update).
if [ ! -f "$APP_DIR/local/shop.db" ] && [ "$ALLOW_NO_DB" -eq 0 ]; then
    echo
    echo "WARNING: local/shop.db was not found."
    echo "If you have used the program on this computer, your data is somewhere else,"
    echo "and after the update the program will start with an EMPTY database."
    echo "If you have never opened the program here, it is safe to continue."
    read -r -p "Continue anyway? (Y/N) " answer
    case "$answer" in
        [Yy]*) ;;
        *) echo "Cancelled. Nothing was changed."; wait_end; exit 0 ;;
    esac
fi

# macOS has no file lock like Windows, so look for a running main.py started in this folder.
if command -v pgrep >/dev/null 2>&1 && command -v lsof >/dev/null 2>&1; then
    for pid in $(pgrep -f 'main\.py' 2>/dev/null); do
        cwd="$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')"
        if [ "$cwd" = "$APP_DIR" ]; then
            fail "The program is still running. Please close it first, then run update.command again."
        fi
    done
fi

# ---------- 1. download and unzip into a temp folder ----------
WORK="$(mktemp -d "${TMPDIR:-/tmp}/hw_update_dir.XXXXXX")" || fail "Could not create a temp folder."
ZIP="$WORK/src.zip"
if [ -n "$ZIP_PATH" ]; then
    echo "Using local file $ZIP_PATH"
    cp "$ZIP_PATH" "$ZIP" || fail "Update did not finish: cannot read $ZIP_PATH"
else
    echo "Downloading the latest version..."
    curl -fL --retry 2 -# -o "$ZIP" "$ZIP_URL" || fail "Update did not finish: download failed. Check the internet connection."
fi

echo "Unpacking..."
EXTRACT="$WORK/x"
mkdir -p "$EXTRACT"
# ditto (macOS) reads Chinese file names correctly; unzip is the fallback
if command -v ditto >/dev/null 2>&1; then
    ditto -x -k "$ZIP" "$EXTRACT" || fail "Update did not finish: cannot unpack the download."
else
    # -o: never ask about overwriting (a question would wait forever). Exit code 1 only means
    # "finished with warnings", so only 2 and above are failures.
    unzip -q -o "$ZIP" -d "$EXTRACT" < /dev/null
    [ $? -le 1 ] || fail "Update did not finish: cannot unpack the download."
fi

# The zip holds one top folder (<repo>-main); the program is in its HardwareStoreSalesSystem subfolder.
SRC=""
for d in "$EXTRACT"/*/; do
    if [ -f "${d}HardwareStoreSalesSystem/main.py" ]; then
        SRC="${d}HardwareStoreSalesSystem"
        break
    fi
done
[ -n "$SRC" ] || fail "Update did not finish: the download does not look like this program (main.py not found)."

# If the new version had no updater, the user could never update again. Refuse.
[ -f "$SRC/scripts/update.command" ] || fail "Update did not finish: the new version has no scripts/update.command, so updating would remove the updater. Nothing was changed."

# ---------- 2-6. swap the versions ----------
PREV="$APP_DIR/previous"
rm -rf "$PREV"
mkdir "$PREV" || fail "Update did not finish: cannot create the previous folder."

# every item in the program folder except "previous" and ".venv" (dot files included)
move_old_out() {
    for item in "$APP_DIR"/* "$APP_DIR"/.[!.]*; do
        [ -e "$item" ] || [ -L "$item" ] || continue
        name="$(basename "$item")"
        case "$name" in previous|.venv) continue ;; esac
        mv "$item" "$PREV/" || return 1
    done
}

install_new() {
    cp -Rp "$SRC"/. "$APP_DIR"/
}

restore_data() {
    if [ -d "$PREV/local" ]; then
        mkdir -p "$APP_DIR/local" || return 1
        cp -Rp "$PREV/local"/. "$APP_DIR/local"/ || return 1
    fi
    # the .command files the user had next to main.py: the new version keeps them in scripts/
    for f in "$PREV"/*.command; do
        [ -f "$f" ] || continue
        n="$(basename "$f")"
        if [ -f "$APP_DIR/scripts/$n" ]; then
            cp -p "$APP_DIR/scripts/$n" "$APP_DIR/$n" || return 1
        else
            cp -p "$f" "$APP_DIR/$n" || return 1
        fi
        chmod +x "$APP_DIR/$n"
    done
}

rollback() {
    echo "Update failed. Putting the old version back..."
    if [ "$PHASE" = "copy" ]; then
        # every original item is already inside "previous"; clear out the half-installed new files
        for item in "$APP_DIR"/* "$APP_DIR"/.[!.]*; do
            [ -e "$item" ] || [ -L "$item" ] || continue
            name="$(basename "$item")"
            case "$name" in previous|.venv) continue ;; esac
            rm -rf "$item"
        done
    fi
    for item in "$PREV"/* "$PREV"/.[!.]*; do
        [ -e "$item" ] || [ -L "$item" ] || continue
        mv "$item" "$APP_DIR/"
    done
    rm -rf "$PREV"
}

echo "Saving the current version to \"previous\"..."
PHASE="move"
OK=1
move_old_out || OK=0
if [ "$OK" -eq 1 ]; then
    echo "Installing the new version..."
    PHASE="copy"
    install_new || OK=0
fi
if [ "$OK" -eq 1 ]; then
    echo "Restoring your data..."
    restore_data || OK=0
fi
if [ "$OK" -eq 0 ]; then
    rollback
    fail "Update did not finish. The old version was put back."
fi
echo "Program files updated."

# ---------- 7. packages ----------
if [ "$SKIPPIP" -eq 0 ]; then
    PY="$APP_DIR/.venv/bin/python"
    if [ -x "$PY" ]; then
        echo "Checking packages..."
        "$PY" -m pip install -r "$APP_DIR/requirements.txt" || echo "Package install failed. Check the internet connection, then run setup.command."
    else
        echo "No .venv found. Please run setup.command."
    fi
fi

echo
echo "Update complete. Double-click start.command to open the program."
echo "The old version is in the \"previous\" folder (it is replaced at the next update)."
wait_end
exit 0
