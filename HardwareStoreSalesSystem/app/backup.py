"""
開程式時自動備份資料庫（shop.db）。

每次開程式、還沒動到資料庫之前，先複製一份到 local/backup/，
檔名是備份的時間，例如 shop_20261210_143005.db；超過 7 天的備份自動刪掉。

要還原：先關掉程式，把想要的備份複製回 HardwareStoreSalesSystem/local/，改名成 shop.db 蓋掉原本的。

備份檔是 .db，.gitignore 已經忽略 *.db，不會被上傳到 GitHub。
"""

import os
import sqlite3
from datetime import datetime, timedelta

from app.paths import BACKUP_DIR, DB_PATH

KEEP_DAYS = 7                       # 保留幾天內的備份
_PREFIX = "shop_"
_SUFFIX = ".db"
_TIME_FORMAT = "%Y%m%d_%H%M%S"      # 檔名裡的時間格式：20261210_143005


def backup_database():
    """
    把 shop.db 備份一份到 local/backup/，再刪掉超過 KEEP_DAYS 天的舊備份。
    輸出: 新備份的路徑；還沒有 shop.db（第一次開程式）就不用備份，回傳 None
    備份失敗（例如硬碟滿了）不會讓程式打不開，只會在終端機印出原因。
    """
    print('backup.py backup_database()')
    if not os.path.exists(DB_PATH):
        return None

    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        stamp = datetime.now().strftime(_TIME_FORMAT)
        out_path = os.path.join(BACKUP_DIR, f"{_PREFIX}{stamp}{_SUFFIX}")

        # 用 SQLite 自己的 backup 功能複製，而不是直接複製檔案：
        # 就算資料庫剛好有東西寫到一半，備份出來的也一定是完整、能開的
        src = sqlite3.connect(DB_PATH)
        dst = sqlite3.connect(out_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
    except (OSError, sqlite3.Error) as e:
        print(f"資料庫備份失敗：{e}")
        return None

    remove_old_backups()
    return out_path


def remove_old_backups(now=None):
    """
    刪掉超過 KEEP_DAYS 天的備份。看的是檔名裡的時間，不是檔案的修改時間（複製檔案時修改時間可能會變）。
    檔名不是 shop_時間.db 格式的檔案不會動。
    輸入: now 是「現在」的時間，測試用；不給就是真的現在
    輸出: 刪掉的檔名 list
    """
    print('backup.py remove_old_backups()')
    if not os.path.isdir(BACKUP_DIR):
        return []
    limit = (now or datetime.now()) - timedelta(days=KEEP_DAYS)

    removed = []
    for name in os.listdir(BACKUP_DIR):
        if not (name.startswith(_PREFIX) and name.endswith(_SUFFIX)):
            continue
        try:
            made = datetime.strptime(name[len(_PREFIX):-len(_SUFFIX)], _TIME_FORMAT)
        except ValueError:
            continue
        if made < limit:
            try:
                os.remove(os.path.join(BACKUP_DIR, name))
                removed.append(name)
            except OSError as e:
                print(f"刪除舊備份失敗：{name}：{e}")
    return removed


if __name__ == "__main__":
    # 在 HardwareStoreSalesSystem/ 底下用  python -m app.backup  手動備份一次
    print(backup_database())
