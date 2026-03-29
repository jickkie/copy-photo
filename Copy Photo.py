import os
import json
import shutil
import queue
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from urllib.request import urlopen
from urllib.error import URLError, HTTPError
import webbrowser

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_NAME = "Copy Photo"
APP_VERSION = "1.0.0"

# เปลี่ยน URL นี้เป็นของจริง
UPDATE_INFO_URL = "https://yourdomain.com/version.json"

APPDATA_DIR = os.path.join(os.getenv("APPDATA") or os.getcwd(), APP_NAME)
os.makedirs(APPDATA_DIR, exist_ok=True)
CONFIG_FILE = os.path.join(APPDATA_DIR, "file_copy_config.json")


class CopyPhotoApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry("900x700")
        self.root.minsize(860, 680)
        self.root.maxsize(1100, 860)

        self.source_folder = ""
        self.destination_folder = ""
        self.selected_files = []

        self.progress_queue = queue.Queue()
        self.is_copying = False
        self.stop_requested = False
        self.copy_thread = None
        self.logo_image = None

        self.create_variables()
        self.load_config()
        self.apply_theme()
        self.create_ui()
        self.refresh_ui_from_config()
        self.poll_queue()

        # ตรวจอัปเดตอัตโนมัติหลังเปิดโปรแกรม
        self.root.after(1500, self.start_auto_update_check)

    def create_variables(self):
        self.jpg_var = tk.BooleanVar(value=True)
        self.nef_var = tk.BooleanVar(value=True)
        self.separate_type_folder = tk.BooleanVar(value=True)

        self.folder_name_var = tk.StringVar()
        self.thread_count_var = tk.StringVar(value="8")
        self.theme_var = tk.StringVar(value="dark")

        self.use_date_folder_var = tk.BooleanVar(value=True)
        self.date_source_var = tk.StringVar(value="today")
        self.date_format_var = tk.StringVar(value="DDMMYYYY")

        today = datetime.now()
        self.custom_day_var = tk.StringVar(value=f"{today.day:02d}")
        self.custom_month_var = tk.StringVar(value=f"{today.month:02d}")
        self.custom_year_var = tk.StringVar(value=str(today.year))

        self.file_count_var = tk.StringVar(value="พบไฟล์ 0 ไฟล์")
        self.status_var = tk.StringVar(value="พร้อมใช้งาน")
        self.percent_var = tk.StringVar(value="0%")
        self.detail_var = tk.StringVar(value="ยังไม่ได้เริ่มคัดลอก")
        self.date_preview_var = tk.StringVar(value="")
        self.version_var = tk.StringVar(value=f"เวอร์ชัน {APP_VERSION}")
        self.update_status_var = tk.StringVar(value="สถานะอัปเดต: ยังไม่ได้ตรวจสอบ")

    def get_palette(self):
        if self.theme_var.get() == "light":
            return {
                "bg": "#eef2f7",
                "card": "#ffffff",
                "text": "#0f172a",
                "muted": "#64748b",
                "line": "#dbe3ef",
                "primary": "#2563eb",
                "primary_hover": "#1d4ed8",
                "success": "#16a34a",
                "danger": "#dc2626",
                "danger_hover": "#b91c1c",
                "soft": "#f8fafc",
                "soft_hover": "#e2e8f0",
                "entry_bg": "#ffffff",
                "entry_fg": "#111827",
                "accent": "#7c3aed",
            }
        return {
            "bg": "#0f172a",
            "card": "#111827",
            "text": "#e5e7eb",
            "muted": "#94a3b8",
            "line": "#243041",
            "primary": "#3b82f6",
            "primary_hover": "#2563eb",
            "success": "#22c55e",
            "danger": "#ef4444",
            "danger_hover": "#dc2626",
            "soft": "#1e293b",
            "soft_hover": "#334155",
            "entry_bg": "#0b1220",
            "entry_fg": "#e5e7eb",
            "accent": "#a78bfa",
        }

    def apply_theme(self):
        self.colors = self.get_palette()
        self.root.configure(bg=self.colors["bg"])

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        c = self.colors

        style.configure("TFrame", background=c["bg"])
        style.configure("Card.TFrame", background=c["card"])
        style.configure("Header.TFrame", background=c["bg"])

        style.configure("Title.TLabel", background=c["bg"], foreground=c["text"], font=("Segoe UI", 20, "bold"))
        style.configure("SubTitle.TLabel", background=c["bg"], foreground=c["muted"], font=("Segoe UI", 10))
        style.configure("Section.TLabel", background=c["card"], foreground=c["text"], font=("Segoe UI", 11, "bold"))
        style.configure("Body.TLabel", background=c["card"], foreground=c["text"], font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=c["card"], foreground=c["muted"], font=("Segoe UI", 9))
        style.configure("Path.TLabel", background=c["card"], foreground=c["primary"], font=("Segoe UI", 9, "bold"))
        style.configure("Value.TLabel", background=c["card"], foreground=c["accent"], font=("Segoe UI", 10, "bold"))

        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 10))
        style.map(
            "Primary.TButton",
            background=[("active", c["primary_hover"]), ("!disabled", c["primary"])],
            foreground=[("!disabled", "white"), ("disabled", "#94a3b8")],
        )

        style.configure("Danger.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 10))
        style.map(
            "Danger.TButton",
            background=[("active", c["danger_hover"]), ("!disabled", c["danger"])],
            foreground=[("!disabled", "white"), ("disabled", "#94a3b8")],
        )

        style.configure("Soft.TButton", font=("Segoe UI", 10), padding=(14, 10))
        style.map(
            "Soft.TButton",
            background=[("active", c["soft_hover"]), ("!disabled", c["soft"])],
            foreground=[("!disabled", c["text"]), ("disabled", "#94a3b8")],
        )

        style.configure("TCheckbutton", background=c["card"], foreground=c["text"], font=("Segoe UI", 10))
        style.configure("TRadiobutton", background=c["card"], foreground=c["text"], font=("Segoe UI", 10))

        style.configure(
            "TEntry",
            fieldbackground=c["entry_bg"],
            foreground=c["entry_fg"],
            bordercolor=c["line"],
            insertcolor=c["entry_fg"],
            padding=7,
        )
        style.configure(
            "TSpinbox",
            fieldbackground=c["entry_bg"],
            foreground=c["entry_fg"],
            bordercolor=c["line"],
            arrowsize=14,
            padding=6,
        )
        style.configure(
            "TCombobox",
            fieldbackground=c["entry_bg"],
            foreground=c["entry_fg"],
            bordercolor=c["line"],
            arrowsize=14,
            padding=6,
        )

        style.configure("TLabelframe", background=c["card"], borderwidth=1, relief="solid", bordercolor=c["line"])
        style.configure("TLabelframe.Label", background=c["card"], foreground=c["text"], font=("Segoe UI", 9, "bold"))

        style.configure(
            "Horizontal.TProgressbar",
            troughcolor=c["soft"],
            bordercolor=c["soft"],
            lightcolor=c["success"],
            darkcolor=c["success"],
            background=c["success"],
        )

        if hasattr(self, "cards"):
            for frame in self.cards:
                try:
                    frame.configure(bg=c["card"], highlightbackground=c["line"])
                except Exception:
                    pass

    def create_ui(self):
        self.cards = []

        main = ttk.Frame(self.root, padding=18, style="TFrame")
        main.pack(fill="both", expand=True)

        self.create_header(main)
        self.create_action_bar(main)

        content = ttk.Frame(main, style="TFrame")
        content.pack(fill="both", expand=True, pady=(8, 0))

        left_col = ttk.Frame(content, style="TFrame")
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 8))

        right_col = ttk.Frame(content, style="TFrame")
        right_col.pack(side="left", fill="both", expand=True, padx=(8, 0))

        self.create_source_card(left_col)
        self.create_type_card(left_col)
        self.create_progress_card(left_col)

        self.create_dest_card(right_col)
        self.create_option_card(right_col)
        self.create_version_card(right_col)

    def load_logo(self, parent):
        logo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
        if not os.path.exists(logo_path):
            return None

        try:
            img = tk.PhotoImage(file=logo_path)
            width = img.width()
            height = img.height()

            max_size = 48
            scale_x = max(1, width // max_size)
            scale_y = max(1, height // max_size)
            scale = max(scale_x, scale_y)

            if scale > 1:
                img = img.subsample(scale, scale)

            self.logo_image = img
            return ttk.Label(parent, image=self.logo_image, style="Header.TFrame")
        except Exception:
            return None

    def create_header(self, parent):
        header = ttk.Frame(parent, style="Header.TFrame")
        header.pack(fill="x", pady=(0, 10))

        top = ttk.Frame(header, style="Header.TFrame")
        top.pack(fill="x")

        logo_label = self.load_logo(top)
        if logo_label:
            logo_label.pack(side="left", padx=(0, 12))

        text_box = ttk.Frame(top, style="Header.TFrame")
        text_box.pack(side="left", fill="x", expand=True)

        ttk.Label(text_box, text=APP_NAME, style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            text_box,
            text="คัดลอกไฟล์ JPG / NEF แบบสวยงาม ทันสมัย รวดเร็ว และใช้งานง่าย",
            style="SubTitle.TLabel",
        ).pack(anchor="w", pady=(4, 0))

    def create_card(self, parent):
        outer = tk.Frame(parent, bg=self.colors["bg"], highlightthickness=0, bd=0)
        outer.pack(fill="x", pady=7)

        card = tk.Frame(
            outer,
            bg=self.colors["card"],
            bd=0,
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        card.pack(fill="x", expand=True)
        self.cards.append(card)

        inner = ttk.Frame(card, style="Card.TFrame", padding=14)
        inner.pack(fill="both", expand=True)
        return inner

    def create_action_bar(self, parent):
        card = self.create_card(parent)

        left = ttk.Frame(card, style="Card.TFrame")
        left.pack(side="left", fill="x", expand=True)

        ttk.Label(left, text="คำสั่งหลัก", style="Section.TLabel").pack(anchor="w")
        ttk.Label(left, text="เริ่มคัดลอก หยุด รีเซ็ตข้อมูล และเปลี่ยนธีมได้จากตรงนี้", style="Muted.TLabel").pack(anchor="w", pady=(3, 0))

        right = ttk.Frame(card, style="Card.TFrame")
        right.pack(side="right")

        theme_box = ttk.Frame(right, style="Card.TFrame")
        theme_box.pack(side="left", padx=(0, 12))
        ttk.Radiobutton(theme_box, text="มืด", value="dark", variable=self.theme_var, command=self.toggle_theme).pack(side="left", padx=(0, 6))
        ttk.Radiobutton(theme_box, text="สว่าง", value="light", variable=self.theme_var, command=self.toggle_theme).pack(side="left")

        self.copy_button = ttk.Button(right, text="คัดลอกไฟล์", style="Primary.TButton", command=self.copy_files)
        self.copy_button.pack(side="left")

        self.stop_button = ttk.Button(right, text="หยุด", style="Danger.TButton", command=self.stop_copying)
        self.stop_button.pack(side="left", padx=8)
        self.stop_button.state(["disabled"])

        ttk.Button(right, text="ล้างรายการ", style="Soft.TButton", command=self.clear_list).pack(side="left", padx=(0, 8))
        ttk.Button(right, text="ปิดโปรแกรม", style="Soft.TButton", command=self.on_close).pack(side="left")

    def create_source_card(self, parent):
        card = self.create_card(parent)
        ttk.Label(card, text="โฟลเดอร์ต้นทาง", style="Section.TLabel").pack(anchor="w")

        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x", pady=(10, 0))

        ttk.Button(row, text="เลือกโฟลเดอร์ต้นทาง", style="Primary.TButton", command=self.select_source_folder).pack(side="left")

        self.source_label = ttk.Label(card, text="ยังไม่ได้เลือก", style="Path.TLabel", wraplength=360)
        self.source_label.pack(anchor="w", pady=(10, 0))

    def create_type_card(self, parent):
        card = self.create_card(parent)

        top = ttk.Frame(card, style="Card.TFrame")
        top.pack(fill="x")

        ttk.Label(top, text="ประเภทไฟล์", style="Section.TLabel").pack(side="left")
        ttk.Label(top, textvariable=self.file_count_var, style="Value.TLabel").pack(side="right")

        options = ttk.Frame(card, style="Card.TFrame")
        options.pack(fill="x", pady=(12, 0))

        ttk.Checkbutton(options, text=".JPG / .JPEG", variable=self.jpg_var).pack(side="left", padx=(0, 18))
        ttk.Checkbutton(options, text=".NEF", variable=self.nef_var).pack(side="left", padx=(0, 18))
        ttk.Button(options, text="ค้นหาไฟล์", style="Soft.TButton", command=self.scan_files).pack(side="left")

        ttk.Label(card, text="เลือกชนิดไฟล์ที่ต้องการ แล้วกดค้นหาไฟล์จากโฟลเดอร์ต้นทาง", style="Muted.TLabel").pack(anchor="w", pady=(10, 0))

    def create_dest_card(self, parent):
        card = self.create_card(parent)

        ttk.Label(card, text="โฟลเดอร์ปลายทาง", style="Section.TLabel").pack(anchor="w")

        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x", pady=(10, 0))

        ttk.Button(row, text="เลือกโฟลเดอร์ปลายทาง", style="Primary.TButton", command=self.select_destination).pack(side="left")

        self.dest_label = ttk.Label(card, text="ยังไม่ได้เลือก", style="Path.TLabel", wraplength=360)
        self.dest_label.pack(anchor="w", pady=(10, 0))

    def create_option_card(self, parent):
        card = self.create_card(parent)

        ttk.Label(card, text="ตั้งค่า", style="Section.TLabel").pack(anchor="w")

        row1 = ttk.Frame(card, style="Card.TFrame")
        row1.pack(fill="x", pady=(12, 8))

        ttk.Checkbutton(row1, text="แยก JPG / NEF", variable=self.separate_type_folder).pack(side="left", padx=(0, 12))

        ttk.Label(row1, text="Threads:", style="Body.TLabel").pack(side="left")
        ttk.Spinbox(row1, from_=1, to=32, width=5, textvariable=self.thread_count_var).pack(side="left", padx=(8, 0))

        row2 = ttk.Frame(card, style="Card.TFrame")
        row2.pack(fill="x", pady=(8, 8))

        ttk.Label(row2, text="ชื่อโฟลเดอร์:", style="Body.TLabel").pack(side="left")
        ttk.Entry(row2, textvariable=self.folder_name_var, width=24).pack(side="left", padx=(8, 0))

        date_frame = ttk.LabelFrame(card, text="โฟลเดอร์วันที่")
        date_frame.pack(fill="x", pady=(8, 0))

        row3 = ttk.Frame(date_frame, style="Card.TFrame")
        row3.pack(fill="x", padx=10, pady=(10, 6))

        ttk.Checkbutton(
            row3,
            text="สร้างโฟลเดอร์วันที่",
            variable=self.use_date_folder_var,
            command=self.on_date_setting_changed
        ).pack(side="left")

        row4 = ttk.Frame(date_frame, style="Card.TFrame")
        row4.pack(fill="x", padx=10, pady=(0, 6))

        ttk.Radiobutton(
            row4,
            text="ใช้วันที่วันนี้",
            value="today",
            variable=self.date_source_var,
            command=self.on_date_setting_changed
        ).pack(side="left", padx=(0, 12))

        ttk.Radiobutton(
            row4,
            text="กำหนดวันที่เอง",
            value="custom",
            variable=self.date_source_var,
            command=self.on_date_setting_changed
        ).pack(side="left")

        row5 = ttk.Frame(date_frame, style="Card.TFrame")
        row5.pack(fill="x", padx=10, pady=(0, 6))

        ttk.Label(row5, text="รูปแบบวันที่:", style="Body.TLabel").pack(side="left")

        self.date_format_combo = ttk.Combobox(
            row5,
            textvariable=self.date_format_var,
            width=16,
            state="readonly",
            values=["DDMMYYYY", "YYYYMMDD", "DD-MM-YYYY", "YYYY-MM-DD"]
        )
        self.date_format_combo.pack(side="left", padx=(8, 0))
        self.date_format_combo.bind("<<ComboboxSelected>>", lambda event: self.on_date_setting_changed())

        row6 = ttk.Frame(date_frame, style="Card.TFrame")
        row6.pack(fill="x", padx=10, pady=(0, 6))

        ttk.Label(row6, text="วัน:", style="Body.TLabel").pack(side="left")
        self.day_spin = ttk.Spinbox(row6, from_=1, to=31, width=4, textvariable=self.custom_day_var, command=self.on_date_setting_changed)
        self.day_spin.pack(side="left", padx=(6, 10))

        ttk.Label(row6, text="เดือน:", style="Body.TLabel").pack(side="left")
        self.month_spin = ttk.Spinbox(row6, from_=1, to=12, width=4, textvariable=self.custom_month_var, command=self.on_date_setting_changed)
        self.month_spin.pack(side="left", padx=(6, 10))

        ttk.Label(row6, text="ปี:", style="Body.TLabel").pack(side="left")
        self.year_spin = ttk.Spinbox(row6, from_=2000, to=2100, width=6, textvariable=self.custom_year_var, command=self.on_date_setting_changed)
        self.year_spin.pack(side="left", padx=(6, 0))

        row7 = ttk.Frame(date_frame, style="Card.TFrame")
        row7.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Label(row7, textvariable=self.date_preview_var, style="Muted.TLabel").pack(anchor="w")

        self.custom_day_var.trace_add("write", lambda *args: self.on_date_setting_changed())
        self.custom_month_var.trace_add("write", lambda *args: self.on_date_setting_changed())
        self.custom_year_var.trace_add("write", lambda *args: self.on_date_setting_changed())

        self.update_date_preview()

    def create_progress_card(self, parent):
        card = self.create_card(parent)

        top = ttk.Frame(card, style="Card.TFrame")
        top.pack(fill="x")

        ttk.Label(top, text="ความคืบหน้า", style="Section.TLabel").pack(side="left")
        ttk.Label(top, textvariable=self.percent_var, style="Value.TLabel").pack(side="right")

        ttk.Label(card, textvariable=self.status_var, style="Body.TLabel").pack(anchor="w", pady=(12, 6))

        self.progress_bar = ttk.Progressbar(card, orient="horizontal", mode="determinate", maximum=100)
        self.progress_bar.pack(fill="x", pady=(0, 6))

        ttk.Label(card, textvariable=self.detail_var, style="Muted.TLabel").pack(anchor="w")

    def create_version_card(self, parent):
        card = self.create_card(parent)
        ttk.Label(card, text="ข้อมูลโปรแกรม", style="Section.TLabel").pack(anchor="w")
        ttk.Label(card, textvariable=self.version_var, style="Value.TLabel").pack(anchor="w", pady=(10, 0))
        ttk.Label(card, text=f"ไฟล์ตั้งค่า: {CONFIG_FILE}", style="Muted.TLabel", wraplength=360).pack(anchor="w", pady=(6, 0))

        ttk.Label(card, textvariable=self.update_status_var, style="Muted.TLabel", wraplength=360).pack(anchor="w", pady=(10, 0))

    def toggle_theme(self):
        self.apply_theme()
        self.save_config()

    def get_date_format_string(self):
        mapping = {
            "DDMMYYYY": "%d%m%Y",
            "YYYYMMDD": "%Y%m%d",
            "DD-MM-YYYY": "%d-%m-%Y",
            "YYYY-MM-DD": "%Y-%m-%d",
        }
        return mapping.get(self.date_format_var.get().strip(), "%d%m%Y")

    def get_selected_date_object(self):
        if self.date_source_var.get() == "today":
            return datetime.now()

        try:
            day = int(self.custom_day_var.get())
            month = int(self.custom_month_var.get())
            year = int(self.custom_year_var.get())
            return datetime(year, month, day)
        except ValueError:
            raise ValueError("วันที่ที่กำหนดไม่ถูกต้อง")
        except Exception:
            raise ValueError("กรุณาตรวจสอบ วัน เดือน ปี ที่กำหนด")

    def get_date_folder_name(self):
        if not self.use_date_folder_var.get():
            return ""
        date_obj = self.get_selected_date_object()
        return date_obj.strftime(self.get_date_format_string())

    def update_date_preview(self):
        try:
            if self.use_date_folder_var.get():
                preview = self.get_date_folder_name()
                self.date_preview_var.set(f"ตัวอย่าง: {preview}")
            else:
                self.date_preview_var.set("ตัวอย่าง: ไม่สร้างโฟลเดอร์วันที่")
        except Exception:
            self.date_preview_var.set("ตัวอย่าง: วันที่ไม่ถูกต้อง")

        if hasattr(self, "date_format_combo"):
            combo_state = "readonly" if self.use_date_folder_var.get() else "disabled"
            custom_state = "normal" if self.use_date_folder_var.get() and self.date_source_var.get() == "custom" else "disabled"

            self.date_format_combo.configure(state=combo_state)
            self.day_spin.configure(state=custom_state)
            self.month_spin.configure(state=custom_state)
            self.year_spin.configure(state=custom_state)

    def on_date_setting_changed(self):
        self.update_date_preview()
        self.save_config()

    def start_auto_update_check(self):
        thread = threading.Thread(target=self.check_for_updates, daemon=True)
        thread.start()

    def parse_version(self, version_text):
        try:
            return tuple(int(part) for part in version_text.strip().split("."))
        except Exception:
            return (0,)

    def check_for_updates(self):
        self.progress_queue.put({"type": "update_status", "message": "สถานะอัปเดต: กำลังตรวจสอบ..."})

        try:
            with urlopen(UPDATE_INFO_URL, timeout=5) as response:
                raw = response.read().decode("utf-8")
                data = json.loads(raw)

            latest_version = str(data.get("version", "")).strip()
            download_url = str(data.get("url", "")).strip()

            if not latest_version or not download_url:
                self.progress_queue.put({
                    "type": "update_status",
                    "message": "สถานะอัปเดต: ข้อมูลอัปเดตไม่สมบูรณ์"
                })
                return

            if self.parse_version(latest_version) > self.parse_version(APP_VERSION):
                self.progress_queue.put({
                    "type": "update_available",
                    "message": f"มีอัปเดตใหม่ {latest_version}",
                    "url": download_url
                })
            else:
                self.progress_queue.put({
                    "type": "update_status",
                    "message": f"สถานะอัปเดต: ใช้งานเวอร์ชันล่าสุดแล้ว ({APP_VERSION})"
                })

        except (URLError, HTTPError):
            self.progress_queue.put({
                "type": "update_status",
                "message": "สถานะอัปเดต: ตรวจสอบไม่ได้ (ไม่มีอินเทอร์เน็ตหรือ URL ไม่ถูกต้อง)"
            })
        except Exception:
            self.progress_queue.put({
                "type": "update_status",
                "message": "สถานะอัปเดต: ตรวจสอบไม่สำเร็จ"
            })

    def select_source_folder(self):
        if self.is_copying:
            return
        folder = filedialog.askdirectory(title="เลือกโฟลเดอร์ต้นทาง")
        if folder:
            self.source_folder = folder
            self.source_label.config(text=folder)
            self.save_config()

    def select_destination(self):
        if self.is_copying:
            return
        folder = filedialog.askdirectory(title="เลือกโฟลเดอร์ปลายทาง")
        if folder:
            self.destination_folder = folder
            self.dest_label.config(text=folder)
            self.save_config()

    def get_selected_extensions(self):
        extensions = []
        if self.jpg_var.get():
            extensions.extend([".jpg", ".jpeg"])
        if self.nef_var.get():
            extensions.append(".nef")
        return extensions

    def scan_files(self):
        if self.is_copying:
            return

        if not self.source_folder:
            messagebox.showwarning("แจ้งเตือน", "กรุณาเลือกโฟลเดอร์ต้นทางก่อน")
            return

        extensions = self.get_selected_extensions()
        if not extensions:
            messagebox.showwarning("แจ้งเตือน", "กรุณาเลือกประเภทไฟล์อย่างน้อย 1 แบบ")
            return

        self.selected_files.clear()

        for root_dir, _, files in os.walk(self.source_folder):
            for name in files:
                lower = name.lower()
                if any(lower.endswith(ext) for ext in extensions):
                    self.selected_files.append(os.path.join(root_dir, name))

        count = len(self.selected_files)
        self.file_count_var.set(f"พบไฟล์ {count} ไฟล์")
        self.status_var.set("ค้นหาไฟล์เรียบร้อยแล้ว")
        self.detail_var.set(f"พร้อมคัดลอก {count} ไฟล์")
        self.save_config()

        messagebox.showinfo("สำเร็จ", f"พบไฟล์ {count} ไฟล์")

    def clear_list(self):
        if self.is_copying:
            return
        self.selected_files.clear()
        self.file_count_var.set("พบไฟล์ 0 ไฟล์")
        self.progress_bar["value"] = 0
        self.percent_var.set("0%")
        self.status_var.set("พร้อมใช้งาน")
        self.detail_var.set("ยังไม่ได้เริ่มคัดลอก")

    def build_target_folder(self, file_type):
        if not self.destination_folder:
            raise ValueError("กรุณาเลือกโฟลเดอร์ปลายทางก่อน")

        if self.separate_type_folder.get():
            target = os.path.join(self.destination_folder, file_type)
        else:
            target = self.destination_folder

        date_folder = self.get_date_folder_name()
        if date_folder:
            target = os.path.join(target, date_folder)

        folder_name = self.folder_name_var.get().strip()
        if folder_name:
            target = os.path.join(target, folder_name)

        os.makedirs(target, exist_ok=True)
        return target

    def get_file_type(self, file_path):
        ext = os.path.splitext(file_path)[1].lower()
        if ext in [".jpg", ".jpeg"]:
            return "JPG"
        if ext == ".nef":
            return "NEF"
        return "OTHER"

    def copy_one_file(self, file_path):
        if self.stop_requested:
            return "stopped", file_path

        if not os.path.isfile(file_path):
            return "error", f"ไม่พบไฟล์: {file_path}"

        file_type = self.get_file_type(file_path)
        target_folder = self.build_target_folder(file_type)

        filename = os.path.basename(file_path)
        dest_file = os.path.join(target_folder, filename)

        shutil.copy2(file_path, dest_file)
        return "success", dest_file

    def copy_files(self):
        if self.is_copying:
            return

        if not self.selected_files:
            messagebox.showwarning("แจ้งเตือน", "ไม่มีไฟล์ให้คัดลอก กรุณากดค้นหาไฟล์ก่อน")
            return

        if not self.destination_folder:
            messagebox.showwarning("แจ้งเตือน", "กรุณาเลือกโฟลเดอร์ปลายทางก่อน")
            return

        try:
            self.get_date_folder_name()
        except Exception as e:
            messagebox.showerror("ข้อผิดพลาด", str(e))
            return

        try:
            max_workers = int(self.thread_count_var.get())
            if max_workers < 1:
                max_workers = 1
        except ValueError:
            max_workers = 8
            self.thread_count_var.set("8")

        self.save_config()
        self.is_copying = True
        self.stop_requested = False

        self.copy_button.state(["disabled"])
        self.stop_button.state(["!disabled"])

        self.progress_bar["value"] = 0
        self.percent_var.set("0%")
        self.status_var.set("กำลังคัดลอกไฟล์...")
        self.detail_var.set(f"เริ่มคัดลอก 0/{len(self.selected_files)} ไฟล์")

        self.copy_thread = threading.Thread(target=self.copy_worker, args=(max_workers,), daemon=True)
        self.copy_thread.start()

    def stop_copying(self):
        if not self.is_copying:
            return
        self.stop_requested = True
        self.status_var.set("กำลังหยุดการคัดลอก...")
        self.detail_var.set("ระบบจะหยุดหลังจากงานที่กำลังทำอยู่เสร็จ")
        self.stop_button.state(["disabled"])

    def copy_worker(self, max_workers):
        try:
            total = len(self.selected_files)
            success_count = 0
            error_messages = []
            stopped_count = 0
            done_count = 0

            pending_files = list(self.selected_files)

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                running = set()

                while (pending_files or running) and not (self.stop_requested and not running):
                    while pending_files and len(running) < max_workers and not self.stop_requested:
                        file_path = pending_files.pop(0)
                        future = executor.submit(self.copy_one_file, file_path)
                        running.add(future)

                    if not running:
                        break

                    done, running = wait(running, return_when=FIRST_COMPLETED)

                    for future in done:
                        status, result = future.result()
                        done_count += 1

                        if status == "success":
                            success_count += 1
                        elif status == "error":
                            error_messages.append(result)
                        elif status == "stopped":
                            stopped_count += 1

                        percent = int((done_count / total) * 100) if total else 0
                        self.progress_queue.put({
                            "type": "progress",
                            "done": done_count,
                            "total": total,
                            "success": success_count,
                            "errors": len(error_messages),
                            "stopped": stopped_count,
                            "percent": percent,
                        })

                if self.stop_requested:
                    stopped_count += len(pending_files)

            final_date = self.get_date_folder_name()
            final_base = self.destination_folder
            final_folder_name = self.folder_name_var.get().strip()

            self.progress_queue.put({
                "type": "done",
                "success": success_count,
                "errors": error_messages,
                "base_target": final_base,
                "date_folder": final_date,
                "folder_name": final_folder_name,
                "stopped": stopped_count,
                "stopped_by_user": self.stop_requested,
                "total": total,
                "done": done_count,
            })

        except Exception as e:
            self.progress_queue.put({"type": "fatal_error", "message": str(e)})

    def poll_queue(self):
        try:
            while not self.progress_queue.empty():
                item = self.progress_queue.get_nowait()

                if item["type"] == "progress":
                    percent = item["percent"]
                    self.progress_bar["value"] = percent
                    self.percent_var.set(f"{percent}%")
                    self.status_var.set("กำลังคัดลอกไฟล์...")
                    self.detail_var.set(
                        f"คัดลอกแล้ว {item['done']}/{item['total']} | สำเร็จ {item['success']} | ผิดพลาด {item['errors']}"
                    )

                elif item["type"] == "update_status":
                    self.update_status_var.set(item["message"])

                elif item["type"] == "update_available":
                    self.update_status_var.set(item["message"])
                    answer = messagebox.askyesno(
                        "มีอัปเดตใหม่",
                        f"{item['message']}\n\nต้องการเปิดหน้าดาวน์โหลดหรือไม่?"
                    )
                    if answer:
                        webbrowser.open(item["url"])

                elif item["type"] == "done":
                    self.is_copying = False
                    self.copy_button.state(["!disabled"])
                    self.stop_button.state(["disabled"])

                    percent = int((item["done"] / item["total"]) * 100) if item["total"] else 100
                    self.progress_bar["value"] = percent
                    self.percent_var.set(f"{percent}%")

                    folder_name = item["folder_name"]
                    date_folder = item["date_folder"]
                    base_target = item["base_target"]

                    if self.separate_type_folder.get():
                        jpg_path = os.path.join(base_target, "JPG")
                        nef_path = os.path.join(base_target, "NEF")

                        if date_folder:
                            jpg_path = os.path.join(jpg_path, date_folder)
                            nef_path = os.path.join(nef_path, date_folder)

                        if folder_name:
                            jpg_path = os.path.join(jpg_path, folder_name)
                            nef_path = os.path.join(nef_path, folder_name)

                        destination_text = f"{jpg_path}\n{nef_path}"
                    else:
                        single_path = base_target
                        if date_folder:
                            single_path = os.path.join(single_path, date_folder)
                        if folder_name:
                            single_path = os.path.join(single_path, folder_name)
                        destination_text = single_path

                    if item["stopped_by_user"]:
                        self.status_var.set("หยุดการคัดลอกแล้ว")
                        self.detail_var.set(
                            f"สำเร็จ {item['success']} | ผิดพลาด {len(item['errors'])} | ยกเลิก {item['stopped']}"
                        )
                        msg_title = "หยุดการคัดลอก"
                        msg = (
                            f"หยุดการคัดลอกตามคำสั่งแล้ว\n\n"
                            f"สำเร็จ: {item['success']} ไฟล์\n"
                            f"ผิดพลาด: {len(item['errors'])} ไฟล์\n"
                            f"ไม่ได้คัดลอกต่อ: {item['stopped']} ไฟล์\n\n"
                            f"โฟลเดอร์ปลายทาง:\n{destination_text}"
                        )
                    else:
                        self.progress_bar["value"] = 100
                        self.percent_var.set("100%")
                        self.status_var.set("คัดลอกเสร็จแล้ว")
                        self.detail_var.set(f"สำเร็จ {item['success']} ไฟล์ | ผิดพลาด {len(item['errors'])}")
                        msg_title = "เสร็จสิ้น"
                        msg = (
                            f"คัดลอกเสร็จเรียบร้อย\n\n"
                            f"สำเร็จ: {item['success']} ไฟล์\n"
                            f"ผิดพลาด: {len(item['errors'])} ไฟล์\n\n"
                            f"โฟลเดอร์ปลายทาง:\n{destination_text}"
                        )

                    if item["errors"]:
                        msg += "\n\nตัวอย่างข้อผิดพลาด:\n" + "\n".join(item["errors"][:5])

                    messagebox.showinfo(msg_title, msg)

                elif item["type"] == "fatal_error":
                    self.is_copying = False
                    self.copy_button.state(["!disabled"])
                    self.stop_button.state(["disabled"])
                    self.status_var.set("เกิดข้อผิดพลาด")
                    self.detail_var.set(item["message"])
                    messagebox.showerror("ข้อผิดพลาด", f"เกิดข้อผิดพลาด:\n{item['message']}")
        finally:
            self.root.after(100, self.poll_queue)

    def save_config(self):
        config = {
            "source_folder": self.source_folder,
            "destination_folder": self.destination_folder,
            "jpg_var": self.jpg_var.get(),
            "nef_var": self.nef_var.get(),
            "separate_type_folder": self.separate_type_folder.get(),
            "folder_name": self.folder_name_var.get().strip(),
            "thread_count": self.thread_count_var.get(),
            "theme": self.theme_var.get(),
            "use_date_folder": self.use_date_folder_var.get(),
            "date_source": self.date_source_var.get(),
            "date_format": self.date_format_var.get(),
            "custom_day": self.custom_day_var.get(),
            "custom_month": self.custom_month_var.get(),
            "custom_year": self.custom_year_var.get(),
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    def load_config(self):
        if not os.path.exists(CONFIG_FILE):
            return

        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)

            self.source_folder = config.get("source_folder", "")
            self.destination_folder = config.get("destination_folder", "")
            self.jpg_var.set(config.get("jpg_var", True))
            self.nef_var.set(config.get("nef_var", True))
            self.separate_type_folder.set(config.get("separate_type_folder", True))
            self.folder_name_var.set(config.get("folder_name", ""))
            self.thread_count_var.set(str(config.get("thread_count", "8")))
            self.theme_var.set(config.get("theme", "dark"))
            self.use_date_folder_var.set(config.get("use_date_folder", True))
            self.date_source_var.set(config.get("date_source", "today"))
            self.date_format_var.set(config.get("date_format", "DDMMYYYY"))
            self.custom_day_var.set(config.get("custom_day", self.custom_day_var.get()))
            self.custom_month_var.set(config.get("custom_month", self.custom_month_var.get()))
            self.custom_year_var.set(config.get("custom_year", self.custom_year_var.get()))
        except Exception:
            pass

    def refresh_ui_from_config(self):
        self.apply_theme()
        self.source_label.config(text=self.source_folder if self.source_folder else "ยังไม่ได้เลือก")
        self.dest_label.config(text=self.destination_folder if self.destination_folder else "ยังไม่ได้เลือก")
        self.update_date_preview()
        self.folder_name_var.trace_add("write", lambda *args: self.save_config())

    def on_close(self):
        if self.is_copying:
            if not messagebox.askyesno("ยืนยัน", "กำลังคัดลอกไฟล์อยู่ ต้องการปิดโปรแกรมหรือไม่?"):
                return
        self.save_config()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = CopyPhotoApp(root)
    root.mainloop()