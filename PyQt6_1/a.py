import tkinter as tk
from tkinter import ttk, messagebox


class AccountingApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("五金記帳系統原型")
        self.root.geometry("1080x680")

        # 模擬公司資料與品名選單
        self.companies = {
            "C001": "大安五金股份有限公司",
            "C002": "信義精密零件行",
            "C003": "中山工業材料有限公司",
        }
        self.item_names = ["齒輪", "墊圈", "軸承", "螺帽", "華司"]

        # 共用的交易紀錄儲存區（每筆為一筆交易品項紀錄）
        self.transaction_records = []

        # 動態品項列儲存：每列是一個 dict，包含各欄位 widget / 變數
        self.item_rows = []

        self._build_notebook()
        self._build_new_entry_tab()
        self._build_query_tab()

    def _build_notebook(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_new = ttk.Frame(self.notebook)
        self.tab_query = ttk.Frame(self.notebook)
        self.tab_edit = ttk.Frame(self.notebook)
        self.tab_company = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_new, text="新增記帳單")
        self.notebook.add(self.tab_query, text="查詢交易紀錄")
        self.notebook.add(self.tab_edit, text="修改交易紀錄")
        self.notebook.add(self.tab_company, text="新增/修改公司")

        ttk.Label(self.tab_edit, text="修改交易紀錄分頁（可依需求擴充）", font=("Arial", 12)).pack(pady=30)
        ttk.Label(self.tab_company, text="新增/修改公司分頁（可依需求擴充）", font=("Arial", 12)).pack(pady=30)

    # ==================== 分頁 1：新增記帳單 ====================
    def _build_new_entry_tab(self):
        top_frame = ttk.Frame(self.tab_new, padding=10)
        top_frame.pack(fill="x")

        # 公司編號 & 顯示公司名稱
        ttk.Label(top_frame, text="公司編號：").grid(row=0, column=0, padx=(0, 4), sticky="w")
        self.company_id_var = tk.StringVar()
        self.company_id_var.trace_add("write", self._on_company_id_change)
        company_entry = ttk.Entry(top_frame, textvariable=self.company_id_var, width=14)
        company_entry.grid(row=0, column=1, padx=(0, 8))

        self.company_name_var = tk.StringVar(value="顯示公司名稱")
        company_name_lbl = ttk.Label(
            top_frame,
            textvariable=self.company_name_var,
            width=24,
            relief="solid",
            anchor="w",
            padding=(6, 2),
        )
        company_name_lbl.grid(row=0, column=2, padx=(0, 24))

        # 日期 YYYY - MM - DD
        ttk.Label(top_frame, text="日期：").grid(row=0, column=3, padx=(0, 4), sticky="e")
        self.year_var = tk.StringVar(value="2026")
        self.month_var = tk.StringVar(value="11")
        self.day_var = tk.StringVar(value="23")

        ttk.Entry(top_frame, textvariable=self.year_var, width=6, justify="center").grid(row=0, column=4)
        ttk.Label(top_frame, text="-").grid(row=0, column=5, padx=2)
        ttk.Entry(top_frame, textvariable=self.month_var, width=4, justify="center").grid(row=0, column=6)
        ttk.Label(top_frame, text="-").grid(row=0, column=7, padx=2)
        ttk.Entry(top_frame, textvariable=self.day_var, width=4, justify="center").grid(row=0, column=8)

        # 操作按鈕列：新增品項列
        action_bar = ttk.Frame(self.tab_new, padding=(10, 0, 10, 6))
        action_bar.pack(fill="x")
        ttk.Button(action_bar, text="+ 新增品項列", command=self._add_item_row).pack(side="left")

        # 品項明細表格區（含捲軸）
        table_container = ttk.Frame(self.tab_new, padding=(10, 0))
        table_container.pack(fill="both", expand=True)

        canvas = tk.Canvas(table_container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(table_container, orient="vertical", command=canvas.yview)
        self.rows_frame = ttk.Frame(canvas)

        self.rows_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=self.rows_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # 欄位標題
        headers = [
            ("品名", 12),
            ("外徑", 8),
            ("厚度", 8),
            ("角度", 8),
            ("內徑", 8),
            ("齒數", 8),
            ("數量", 8),
            ("單價", 9),
            ("總額", 10),
            ("備註", 16),
        ]
        for col_idx, (title, width) in enumerate(headers):
            lbl = ttk.Label(
                self.rows_frame,
                text=title,
                width=width,
                relief="solid",
                anchor="center",
                padding=4,
            )
            lbl.grid(row=0, column=col_idx, padx=1, pady=1, sticky="nsew")

        # 預設先加 2 列品項
        self._add_item_row()
        self._add_item_row()

        # 底部：總金額 & 儲存按鈕
        bottom_frame = ttk.Frame(self.tab_new, padding=12)
        bottom_frame.pack(fill="x")

        ttk.Label(bottom_frame, text="總金額：", font=("Arial", 11, "bold")).pack(side="left")
        self.grand_total_var = tk.StringVar(value="0")
        ttk.Label(
            bottom_frame,
            textvariable=self.grand_total_var,
            width=14,
            relief="solid",
            anchor="e",
            padding=(6, 3),
        ).pack(side="left", padx=(4, 20))

        ttk.Button(bottom_frame, text="儲存", command=self._save_entry).pack(side="right", ipadx=16, ipady=4)

    def _on_company_id_change(self, *_):
        cid = self.company_id_var.get().strip()
        if not cid:
            self.company_name_var.set("顯示公司名稱")
        elif cid in self.companies:
            self.company_name_var.set(self.companies[cid])
        else:
            self.company_name_var.set("查無此公司（將以編號紀錄）")

    def _add_item_row(self):
        row_idx = len(self.item_rows) + 1

        name_var = tk.StringVar()
        od_var = tk.StringVar()
        thick_var = tk.StringVar()
        angle_var = tk.StringVar()
        id_var = tk.StringVar()
        teeth_var = tk.StringVar()
        qty_var = tk.StringVar()
        price_var = tk.StringVar()
        subtotal_var = tk.StringVar(value="0")
        note_var = tk.StringVar()

        row_data = {
            "name": name_var,
            "od": od_var,
            "thick": thick_var,
            "angle": angle_var,
            "id": id_var,
            "teeth": teeth_var,
            "qty": qty_var,
            "price": price_var,
            "subtotal": subtotal_var,
            "note": note_var,
        }

        # 數量或單價變動時自動算該列總額與整張單總金額
        qty_var.trace_add("write", lambda *_, d=row_data: self._recalculate_row(d))
        price_var.trace_add("write", lambda *_, d=row_data: self._recalculate_row(d))

        # 品名（選單）
        cb_name = ttk.Combobox(self.rows_frame, textvariable=name_var, values=self.item_names, width=10)
        cb_name.grid(row=row_idx, column=0, padx=1, pady=2)

        # 其餘輸入欄位
        entries_spec = [
            (od_var, 8, 1),
            (thick_var, 8, 2),
            (angle_var, 8, 3),
            (id_var, 8, 4),
            (teeth_var, 8, 5),
            (qty_var, 8, 6),
            (price_var, 9, 7),
        ]
        for var, w, col in entries_spec:
            ttk.Entry(self.rows_frame, textvariable=var, width=w, justify="right").grid(
                row=row_idx, column=col, padx=1, pady=2
            )

        # 總額（唯讀顯示）
        ttk.Label(
            self.rows_frame,
            textvariable=subtotal_var,
            width=10,
            relief="groove",
            anchor="e",
            padding=(4, 2),
        ).grid(row=row_idx, column=8, padx=1, pady=2)

        # 備註
        ttk.Entry(self.rows_frame, textvariable=note_var, width=16).grid(
            row=row_idx, column=9, padx=1, pady=2
        )

        self.item_rows.append(row_data)

    def _parse_float(self, val: str) -> float:
        try:
            text = val.strip()
            return float(text) if text else 0.0
        except ValueError:
            return 0.0

    def _recalculate_row(self, row_data: dict):
        qty = self._parse_float(row_data["qty"].get())
        price = self._parse_float(row_data["price"].get())
        subtotal = qty * price
        row_data["subtotal"].set(f"{subtotal:g}")
        self._recalculate_grand_total()

    def _recalculate_grand_total(self):
        total = sum(self._parse_float(r["subtotal"].get()) for r in self.item_rows)
        self.grand_total_var.set(f"{total:g}")

    def _save_entry(self):
        company_id = self.company_id_var.get().strip()
        company_name = self.company_name_var.get().strip()
        yyyy = self.year_var.get().strip()
        mm = self.month_var.get().strip().zfill(2)
        dd = self.day_var.get().strip().zfill(2)

        if not company_id:
            messagebox.showwarning("欄位未完整", "請先輸入「公司編號」。")
            return
        if not (yyyy.isdigit() and mm.isdigit() and dd.isdigit() and len(yyyy) == 4):
            messagebox.showwarning("日期格式錯誤", "請確認日期為 YYYY - MM - DD 數字格式。")
            return

        date_str = f"{yyyy}-{mm}-{dd}"

        # 整理有填寫品名或數量的品項列
        packed_items = []
        for idx, r in enumerate(self.item_rows, start=1):
            name = r["name"].get().strip()
            od = r["od"].get().strip()
            thick = r["thick"].get().strip()
            angle = r["angle"].get().strip()
            inner_d = r["id"].get().strip()
            teeth = r["teeth"].get().strip()
            qty = r["qty"].get().strip()
            price = r["price"].get().strip()
            subtotal = r["subtotal"].get().strip()
            note = r["note"].get().strip()

            # 跳過完全空白列
            if not any([name, od, thick, angle, inner_d, teeth, qty, price, note]):
                continue

            record = {
                "日期": date_str,
                "公司編號": company_id,
                "公司名稱": company_name,
                "項次": idx,
                "品名": name,
                "外徑": od,
                "厚度": thick,
                "角度": angle,
                "內徑": inner_d,
                "齒數": teeth,
                "數量": qty,
                "單價": price,
                "總額": subtotal,
                "備註": note,
            }
            packed_items.append(record)

        if not packed_items:
            messagebox.showwarning("無品項資料", "請至少填寫一列品項資訊再儲存。")
            return

        # 將整理好的一組資訊丟給「查詢交易紀錄」處理
        self.receive_records_for_query(packed_items)

        messagebox.showinfo("儲存成功", f"已整理 {len(packed_items)} 筆品項資訊並送入「查詢交易紀錄」。")
        self._clear_entry_form()

    def _clear_entry_form(self):
        self.company_id_var.set("")
        self.company_name_var.set("顯示公司名稱")
        for r in self.item_rows:
            for key, var in r.items():
                if key == "subtotal":
                    var.set("0")
                else:
                    var.set("")
        self.grand_total_var.set("0")

    # ==================== 分頁 2：查詢交易紀錄 ====================
    def _build_query_tab(self):
        filter_frame = ttk.Frame(self.tab_query, padding=10)
        filter_frame.pack(fill="x")

        ttk.Label(filter_frame, text="公司編號：").pack(side="left")
        self.filter_company_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.filter_company_var, width=12).pack(side="left", padx=(0, 12))

        ttk.Label(filter_frame, text="日期(YYYY-MM-DD)：").pack(side="left")
        self.filter_date_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.filter_date_var, width=14).pack(side="left", padx=(0, 12))

        ttk.Label(filter_frame, text="品名：").pack(side="left")
        self.filter_name_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.filter_name_var, width=12).pack(side="left", padx=(0, 12))

        ttk.Button(filter_frame, text="查詢", command=self._refresh_query_table).pack(side="left", padx=4)
        ttk.Button(filter_frame, text="顯示全部", command=self._reset_filter).pack(side="left", padx=4)

        columns = ("日期", "公司編號", "公司名稱", "品名", "外徑", "厚度", "角度", "內徑", "齒數", "數量", "單價", "總額", "備註")
        self.query_tree = ttk.Treeview(self.tab_query, columns=columns, show="headings", height=18)

        col_widths = {
            "日期": 100,
            "公司編號": 85,
            "公司名稱": 150,
            "品名": 85,
            "外徑": 65,
            "厚度": 65,
            "角度": 65,
            "內徑": 65,
            "齒數": 65,
            "數量": 65,
            "單價": 75,
            "總額": 80,
            "備註": 130,
        }
        for col in columns:
            self.query_tree.heading(col, text=col)
            self.query_tree.column(col, width=col_widths.get(col, 80), anchor="center")

        y_scroll = ttk.Scrollbar(self.tab_query, orient="vertical", command=self.query_tree.yview)
        self.query_tree.configure(yscrollcommand=y_scroll.set)

        self.query_tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=(0, 10))
        y_scroll.pack(side="right", fill="y", padx=(0, 10), pady=(0, 10))

    def receive_records_for_query(self, new_records: list[dict]):
        """接收從記帳單整理好的一組交易紀錄，並更新查詢介面"""
        self.transaction_records.extend(new_records)
        self._refresh_query_table()
        # 若希望按下儲存後自動跳轉到「查詢交易紀錄」分頁，可取消下方註解：
        # self.notebook.select(self.tab_query)

    def _reset_filter(self):
        self.filter_company_var.set("")
        self.filter_date_var.set("")
        self.filter_name_var.set("")
        self._refresh_query_table()

    def _refresh_query_table(self):
        for row_id in self.query_tree.get_children():
            self.query_tree.delete(row_id)

        f_company = self.filter_company_var.get().strip().lower()
        f_date = self.filter_date_var.get().strip()
        f_name = self.filter_name_var.get().strip().lower()

        columns = ("日期", "公司編號", "公司名稱", "品名", "外徑", "厚度", "角度", "內徑", "齒數", "數量", "單價", "總額", "備註")

        for rec in self.transaction_records:
            if f_company and f_company not in rec["公司編號"].lower() and f_company not in rec["公司名稱"].lower():
                continue
            if f_date and f_date not in rec["日期"]:
                continue
            if f_name and f_name not in rec["品名"].lower():
                continue

            values = [rec.get(col, "") for col in columns]
            self.query_tree.insert("", "end", values=values)


if __name__ == "__main__":
    root = tk.Tk()
    app = AccountingApp(root)
    root.mainloop()
