# ---------- 修改 / 刪除 ----------

def update_company(company):
    """
    修改一家公司的資料（名稱、地址、郵遞區號）。
    編號 company_id 不能改，因為銷貨單都是用它指向公司。
    輸入: Company 物件（company_id 用來找人，其他欄位是新的值）
    輸出: "Success"；編號不存在回傳 "NotFound"；
           name 是 None 等違反限制回傳 "IntegrityError"
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE companies SET name = ?, address = ?, zip_code = ? WHERE company_id = ?",
            (company.name, company.address, company.zip_code, company.company_id)
        )
        conn.commit()
        # UPDATE 找不到人不會報錯，只會 rowcount = 0，要自己判斷
        if cur.rowcount == 0:
            return "NotFound"
        else:
            return "Success"
    except sqlite3.IntegrityError:
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def delete_company(company_id):
    """
    刪除一家公司。
    已經有銷貨單的公司不能刪（外鍵會擋），避免會計資料憑空消失。
    輸入: 公司編號字串
    輸出: "Success"；編號不存在回傳 "NotFound"；
          這家公司底下還有銷貨單回傳 "IntegrityError"
    """
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM companies WHERE company_id = ?", (company_id,))
        conn.commit()
        if cur.rowcount == 0:
            return "NotFound"
        return "Success"
    except sqlite3.IntegrityError:
        # PRAGMA foreign_keys = ON 的效果：還有單子指著這家公司就會進到這裡
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def delete_quote(order_id):
    """
    刪除一張銷貨單（連同裡面所有品項）。
    輸入: 單號 (int)
    輸出: "Success"；單號不存在回傳 "NotFound"
    """
    conn = get_connection()
    try:
        # 順序很重要：先刪子表（品項），再刪父表（單頭），不然外鍵會擋
        conn.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
        cur = conn.execute("DELETE FROM sales_orders WHERE order_id = ?", (order_id,))
        # 兩個 DELETE 在同一個交易裡，最後才一起 commit
        conn.commit()
        if cur.rowcount == 0:
            return "NotFound"
        return "Success"
    except sqlite3.IntegrityError:
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def _insert_items(conn, order_id, items):
    """
    內部用：把一串 Item 寫進 order_items，不 commit（由呼叫的函式決定何時 commit）。
    輸出: 每個品項新產生的 item_id 組成的 list，順序跟 items 一樣
    """
    item_ids = []
    for item in items:
        cur = conn.execute(
            """INSERT INTO order_items
               (order_id, item_name, outer_diameter, thickness, angle,
                inner_diameter, teeth, quantity, unit_price, amount, note)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (order_id, item.item_name, item.outer_diameter, item.thickness,
             item.angle, item.inner_diameter, item.teeth, item.quantity,
             item.unit_price, item.amount, item.note)
        )
        item_ids.append(cur.lastrowid)
    return item_ids


def update_quote(quote):
    """
    修改一張已存在的銷貨單（公司、日期、所有品項）。
    做法：更新單頭 → 刪掉舊品項 → 重新寫入新品項。
    這樣品項變多、變少、順序改變都不用逐項比對。
    輸入: Quote 物件，quote.order_id 必須是已存在的單號
    輸出: "Success"，並把每個 item.item_id 換成新的；
          order_id 是 None 或單號不存在回傳 "NotFound"；
          公司編號不存在、必填欄位是 None 回傳 "IntegrityError"
          （失敗時整張單維持修改前的樣子）
    """
    # 還沒存過的單沒有單號，沒東西可以改
    if quote.order_id is None:
        return "NotFound"

    conn = get_connection()
    try:
        # 1. 更新單頭
        cur = conn.execute(
            "UPDATE sales_orders SET company_id = ?, order_date = ? WHERE order_id = ?",
            (quote.company_id, quote.order_date, quote.order_id)
        )
        if cur.rowcount == 0:
            conn.rollback()
            return "NotFound"

        # 2. 刪掉舊品項
        conn.execute("DELETE FROM order_items WHERE order_id = ?", (quote.order_id,))

        # 3. 寫入新品項
        item_ids = _insert_items(conn, quote.order_id, quote.items)

        # 全部成功才 commit，中途出錯就整個還原
        conn.commit()

        # 確定成功之後才更新物件上的 item_id（舊的 id 已經作廢）
        for item, item_id in zip(quote.items, item_ids):
            item.item_id = item_id
        return "Success"
    except sqlite3.IntegrityError:
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()