"""
🍉 Fruit Sales Tracker  -  mobile-first edition
Built with CustomTkinter.

A phone-shaped app for fruit sellers: pick a fruit, tap the weight on the
keypad, add to a cart, take payment, print/copy a receipt and see your
earnings and profit.
"""

import csv
import json
import math
import os
import shutil
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import filedialog

import customtkinter as ctk

APP_NAME = "Fruit Sales Tracker"
VERSION = "2.0"
APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(APP_DIR, "data.json")
OLD_CSV = os.path.join(APP_DIR, "sales.csv")  # from version 1 (auto-imported)
TIME_FMT = "%Y-%m-%d %H:%M"
PERIODS = ["Today", "7 Days", "Month", "All"]

# ----------------------------------------------------------------------
# Colours: (light mode, dark mode)
# ----------------------------------------------------------------------
BG = ("#F3F6F4", "#101315")
CARD = ("#FFFFFF", "#1B2024")
CARD2 = ("#EAF0ED", "#2A3137")
BORDER = ("#DDE6E1", "#2C343A")
TEXT = ("#18211D", "#EEF3F0")
MUTED = ("#6A7872", "#93A29B")
GOOD = ("#1E9E63", "#4ADE9B")
BAD = ("#D33F44", "#FF7B7F")
RED = "#E5484D"
RED_HOVER = "#C93B40"

ACCENTS = {
    "Mint": "#2FB67C",
    "Mango": "#F59E0B",
    "Berry": "#E0457B",
    "Blueberry": "#4F7CFF",
}

DEFAULT_FRUITS = [
    ("🍎", "Apple"), ("🍌", "Banana"), ("🥭", "Mango"), ("🍊", "Orange"),
    ("🍇", "Grapes"), ("🍍", "Pineapple"), ("🍉", "Watermelon"),
    ("🍈", "Papaya"), ("🥥", "Coconut"),
]
DEFAULT_SETTINGS = {
    "shop": "My Fruit Stand",
    "currency": "₱",
    "appearance": "Light",
    "accent": "Mint",
    "goal": 500.0,
}

CURRENCY = "₱"  # updated from settings at startup


# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------
def money(x):
    sign = "-" if x < -0.004 else ""
    return f"{sign}{CURRENCY}{abs(x):,.2f}"


def plain(x):
    """12.5 -> '12.5', 40.0 -> '40'."""
    return f"{x:.2f}".rstrip("0").rstrip(".")


def num(text):
    try:
        value = float(str(text).replace(",", "").strip())
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def short(v):
    return f"{v / 1000:.1f}k" if abs(v) >= 1000 else f"{v:.0f}"


def shade(hex_color, factor):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02X%02X%02X" % (int(r * factor), int(g * factor), int(b * factor))


def tint(hex_color, amount):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    mix = lambda c: int(c + (255 - c) * amount)
    return "#%02X%02X%02X" % (mix(r), mix(g), mix(b))


def col(color):
    """Pick the right half of a (light, dark) colour pair for plain tk widgets."""
    if isinstance(color, str):
        return color
    return color[0] if ctk.get_appearance_mode() == "Light" else color[1]


def parse_time(text):
    try:
        return datetime.strptime(text, TIME_FMT)
    except (ValueError, TypeError):
        return datetime.min


def in_period(timestamp, period):
    dt = parse_time(timestamp)
    today = datetime.now().date()
    if period == "Today":
        return dt.date() == today
    if period == "7 Days":
        return 0 <= (today - dt.date()).days < 7
    if period == "Month":
        return (dt.year, dt.month) == (today.year, today.month)
    return True


# --- sale maths -------------------------------------------------------
def sale_subtotal(s):
    return sum(i["kg"] * i["sell"] for i in s["items"])


def sale_total(s):
    return max(sale_subtotal(s) - s.get("discount", 0), 0)


def sale_cost(s):
    return sum(i["kg"] * i["cost"] for i in s["items"])


def sale_profit(s):
    return sale_total(s) - sale_cost(s)


def sale_kg(s):
    return sum(i["kg"] for i in s["items"])


def bind_click(widget, command):
    """Make a card (and the labels inside it) clickable."""
    widget.bind("<Button-1>", lambda e: command())
    for child in widget.winfo_children():
        if isinstance(child, (ctk.CTkFrame, ctk.CTkLabel)):
            bind_click(child, command)


# ----------------------------------------------------------------------
# Widget factories (consistent, touch-friendly styling)
# ----------------------------------------------------------------------
def F(size=14, bold=False):
    return ctk.CTkFont(size=size, weight="bold" if bold else "normal")


def make_button(app, parent, text, command, kind="accent", **kw):
    styles = {
        "accent": dict(fg_color=app.accent, hover_color=app.accent_hover, text_color="white"),
        "soft": dict(fg_color=CARD2, hover_color=BORDER, text_color=TEXT),
        "danger": dict(fg_color=RED, hover_color=RED_HOVER, text_color="white"),
        "ghost": dict(fg_color="transparent", hover_color=CARD2, text_color=TEXT),
    }
    opts = dict(height=46, corner_radius=14, font=F(15, True), border_width=0)
    opts.update(styles[kind])
    opts.update(kw)
    return ctk.CTkButton(parent, text=text, command=command, **opts)


def make_entry(parent, placeholder="", **kw):
    opts = dict(height=44, corner_radius=12, border_width=0, fg_color=CARD2,
                text_color=TEXT, placeholder_text_color=MUTED, font=F(15),
                placeholder_text=placeholder)
    opts.update(kw)
    return ctk.CTkEntry(parent, **opts)


def make_segmented(app, parent, values, command, default, **kw):
    opts = dict(values=values, command=command, height=38, corner_radius=12,
                font=F(13, True), selected_color=app.accent,
                selected_hover_color=app.accent_hover, unselected_color=CARD2,
                unselected_hover_color=BORDER, fg_color=CARD2, text_color=TEXT)
    opts.update(kw)
    seg = ctk.CTkSegmentedButton(parent, **opts)
    seg.set(default)
    return seg


# ----------------------------------------------------------------------
# Data storage (one JSON file next to the app)
# ----------------------------------------------------------------------
class Store:
    def __init__(self, path):
        self.path = path
        self.data = self.fresh()
        if os.path.exists(path):
            self.load()
        elif os.path.exists(OLD_CSV):
            self.import_old_csv()
            self.save()

    def fresh(self):
        return {
            "settings": dict(DEFAULT_SETTINGS),
            "products": [{"id": i + 1, "emoji": e, "name": n, "sell": 40.0, "cost": 0.0}
                         for i, (e, n) in enumerate(DEFAULT_FRUITS)],
            "sales": [],
            "expenses": [],
        }

    @property
    def settings(self):
        return self.data["settings"]

    @property
    def products(self):
        return self.data["products"]

    @property
    def sales(self):
        return self.data["sales"]

    @property
    def expenses(self):
        return self.data["expenses"]

    @staticmethod
    def next_id(items):
        return max((i.get("id", 0) for i in items), default=0) + 1

    def set_data(self, raw):
        d = self.fresh()
        d["settings"].update(raw.get("settings", {}))
        for key in ("products", "sales", "expenses"):
            if isinstance(raw.get(key), list):
                d[key] = raw[key]
        self.data = d

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self.set_data(json.load(f))
        except (OSError, ValueError, AttributeError):
            try:  # keep the broken file so nothing is lost
                shutil.copyfile(self.path, self.path + ".corrupt")
            except OSError:
                pass

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def import_old_csv(self):
        """Bring in sales.csv from version 1 of the app."""
        try:
            with open(OLD_CSV, newline="", encoding="utf-8") as f:
                for row in csv.reader(f):
                    if not row or row[0] == "datetime":
                        continue
                    try:
                        if len(row) == 4:
                            when, kg, sell, cost = row
                            fruit = "Fruit"
                        else:
                            when, fruit, kg, sell, cost = row[:5]
                        item = {"fruit": fruit, "emoji": "🍈", "kg": float(kg),
                                "sell": float(sell), "cost": float(cost)}
                    except ValueError:
                        continue
                    self.sales.append({
                        "id": self.next_id(self.sales), "time": when,
                        "items": [item], "discount": 0.0,
                        "paid": round(item["kg"] * item["sell"], 2), "note": ""})
                    if not any(p["name"].lower() == fruit.lower() for p in self.products):
                        self.products.append({"id": self.next_id(self.products),
                                              "emoji": "🍈", "name": fruit,
                                              "sell": item["sell"], "cost": item["cost"]})
        except OSError:
            pass


# ----------------------------------------------------------------------
# Dialogs
# ----------------------------------------------------------------------
class Dialog(ctk.CTkToplevel):
    def __init__(self, app, title, width, height):
        super().__init__(app, fg_color=BG)
        self.app = app
        self.title(title)
        x = app.winfo_rootx() + max((app.winfo_width() - width) // 2, 0)
        y = app.winfo_rooty() + 60
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.resizable(False, False)
        self.transient(app)
        self.after(200, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass


def confirm(app, title, message, ok_text="Yes", danger=False):
    result = {"ok": False}
    d = Dialog(app, title, 340, 220)

    def choose(value):
        result["ok"] = value
        d.destroy()

    ctk.CTkLabel(d, text=title, font=F(18, True), text_color=TEXT).pack(
        anchor="w", padx=20, pady=(20, 6))
    ctk.CTkLabel(d, text=message, font=F(14), text_color=MUTED, wraplength=300,
                 justify="left").pack(anchor="w", padx=20)
    row = ctk.CTkFrame(d, fg_color="transparent")
    row.pack(side="bottom", fill="x", padx=16, pady=16)
    row.grid_columnconfigure((0, 1), weight=1, uniform="c")
    make_button(app, row, "Cancel", lambda: choose(False), kind="soft").grid(
        row=0, column=0, padx=(0, 4), sticky="ew")
    make_button(app, row, ok_text, lambda: choose(True),
                kind="danger" if danger else "accent").grid(
        row=0, column=1, padx=(4, 0), sticky="ew")
    d.protocol("WM_DELETE_WINDOW", lambda: choose(False))
    app.wait_window(d)
    return result["ok"]


def receipt_text(app, sale):
    width = 32

    def row(left, right):
        return left + " " * max(width - len(left) - len(right), 1) + right

    lines = [app.store.settings["shop"].center(width),
             f"Sale #{sale['id']}".center(width),
             sale["time"].center(width), "=" * width]
    for it in sale["items"]:
        lines.append(f"{it.get('emoji', '')} {it['fruit']}")
        lines.append(row(f"  {it['kg']:.3f} kg x {CURRENCY}{plain(it['sell'])}",
                         money(it["kg"] * it["sell"])))
    lines.append("-" * width)
    total = sale_total(sale)
    discount = sale.get("discount", 0)
    if discount > 0:
        lines.append(row("Subtotal", money(sale_subtotal(sale))))
        lines.append(row("Discount", "-" + money(discount)))
    lines.append(row("TOTAL", money(total)))
    paid = sale.get("paid", total)
    if paid:
        lines.append(row("Cash", money(paid)))
        lines.append(row("Change" if paid >= total else "Short by", money(abs(paid - total))))
    if sale.get("note"):
        lines += ["-" * width, f"Note: {sale['note']}"]
    lines += ["=" * width, "Thank you! Come again 🍉".center(width)]
    return "\n".join(lines)


class ReceiptDialog(Dialog):
    def __init__(self, app, sale, on_delete=None):
        super().__init__(app, f"Receipt #{sale['id']}", 380, 620)
        self.text = receipt_text(app, sale)

        box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Courier New", size=13),
                             fg_color=CARD, text_color=TEXT, corner_radius=14, wrap="none")
        box.insert("1.0", self.text)
        box.configure(state="disabled")
        box.pack(fill="both", expand=True, padx=16, pady=(16, 8))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 16))
        buttons = [("📋 Copy", self.copy, "accent"), ("Close", self.destroy, "soft")]
        if on_delete:
            buttons.insert(1, ("🗑 Delete", lambda: self.delete(sale, on_delete), "danger"))
        for i, (label, cmd, kind) in enumerate(buttons):
            row.grid_columnconfigure(i, weight=1, uniform="b")
            make_button(app, row, label, cmd, kind=kind).grid(
                row=0, column=i, padx=3, sticky="ew")

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.text)
        self.app.toast("Receipt copied")

    def delete(self, sale, on_delete):
        if confirm(self.app, "Delete this sale?",
                   "It will be removed from your records and totals.",
                   "Delete", danger=True):
            on_delete(sale)
            self.destroy()


class ProductDialog(Dialog):
    EMOJIS = ["🍎", "🍌", "🥭", "🍊", "🍇", "🍍", "🍉", "🍈",
              "🥥", "🍋", "🍓", "🍑", "🍐", "🍒", "🥝", "🍅"]

    def __init__(self, app, product=None, on_save=None):
        super().__init__(app, "Edit Fruit" if product else "Add Fruit", 380, 620)
        self.product = product
        self.on_save = on_save

        ctk.CTkLabel(self, text="Edit Fruit" if product else "Add a Fruit",
                     font=F(20, True), text_color=TEXT).pack(anchor="w", padx=20, pady=(18, 6))
        ctk.CTkLabel(self, text="Pick an icon (or type your own)", font=F(13),
                     text_color=MUTED).pack(anchor="w", padx=20)

        self.emoji_var = tk.StringVar(value=product["emoji"] if product else "🍎")
        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="x", padx=14, pady=4)
        for i, e in enumerate(self.EMOJIS):
            grid.grid_columnconfigure(i % 8, weight=1, uniform="emo")
            make_button(app, grid, e, lambda e=e: self.emoji_var.set(e), kind="soft",
                        height=38, font=F(18)).grid(row=i // 8, column=i % 8,
                                                    padx=2, pady=2, sticky="ew")
        make_entry(self, "Icon", textvariable=self.emoji_var, width=80,
                   justify="center", font=F(20)).pack(anchor="w", padx=20, pady=(4, 8))

        ctk.CTkLabel(self, text="Name", font=F(13), text_color=MUTED).pack(anchor="w", padx=20)
        self.name_var = tk.StringVar(value=product["name"] if product else "")
        make_entry(self, "e.g. Lanzones", textvariable=self.name_var).pack(
            fill="x", padx=20, pady=(2, 8))

        ctk.CTkLabel(self, text=f"Selling price per kg ({CURRENCY})", font=F(13),
                     text_color=MUTED).pack(anchor="w", padx=20)
        self.sell_var = tk.StringVar(value=plain(product["sell"]) if product else "40")
        make_entry(self, "40", textvariable=self.sell_var).pack(fill="x", padx=20, pady=(2, 8))

        ctk.CTkLabel(self, text=f"Your buying cost per kg ({CURRENCY})", font=F(13),
                     text_color=MUTED).pack(anchor="w", padx=20)
        self.cost_var = tk.StringVar(value=plain(product["cost"]) if product else "0")
        make_entry(self, "0", textvariable=self.cost_var).pack(fill="x", padx=20, pady=(2, 4))

        self.err = ctk.CTkLabel(self, text="", font=F(13), text_color=BAD)
        self.err.pack(pady=(2, 0))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(side="bottom", fill="x", padx=16, pady=16)
        row.grid_columnconfigure((0, 1), weight=1, uniform="c")
        make_button(app, row, "Cancel", self.destroy, kind="soft").grid(
            row=0, column=0, padx=(0, 4), sticky="ew")
        make_button(app, row, "Save", self.save).grid(row=0, column=1, padx=(4, 0), sticky="ew")

    def save(self):
        name = self.name_var.get().strip()
        sell, cost = num(self.sell_var.get()), num(self.cost_var.get())
        emoji = self.emoji_var.get().strip() or "🍈"
        store = self.app.store
        if not name:
            self.err.configure(text="Please enter a name.")
            return
        if sell is None or cost is None or sell < 0 or cost < 0:
            self.err.configure(text="Prices must be numbers (0 or more).")
            return
        for p in store.products:
            if p is not self.product and p["name"].lower() == name.lower():
                self.err.configure(text="You already have a fruit with that name.")
                return
        if self.product:
            self.product.update(emoji=emoji, name=name, sell=sell, cost=cost)
        else:
            store.products.append({"id": store.next_id(store.products), "emoji": emoji,
                                   "name": name, "sell": sell, "cost": cost})
        store.save()
        if self.on_save:
            self.on_save()
        self.app.toast(f"Saved {name}")
        self.destroy()


# ----------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------
class Page(ctk.CTkScrollableFrame):
    def __init__(self, app):
        super().__init__(app.container, fg_color="transparent")
        self.app = app
        self.store = app.store

    def refresh(self):
        pass

    def add_card(self):
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=18)
        card.pack(fill="x", padx=12, pady=6)
        return card

    def title_label(self, text):
        ctk.CTkLabel(self, text=text, font=F(22, True), text_color=TEXT).pack(
            anchor="w", padx=16, pady=(12, 4))

    def section_label(self, text):
        ctk.CTkLabel(self, text=text, font=F(15, True), text_color=TEXT).pack(
            anchor="w", padx=16, pady=(10, 2))

    def back_bar(self, text="Menu"):
        make_button(self.app, self, f"‹  {text}", lambda: self.app.show_page("menu"),
                    kind="ghost", height=34, width=90, anchor="w",
                    font=F(14, True)).pack(anchor="w", padx=8, pady=(8, 0))

    def line(self, parent, text, big=False):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=2)
        ctk.CTkLabel(row, text=text, font=F(15 if big else 13, big),
                     text_color=TEXT if big else MUTED).pack(side="left")
        value = ctk.CTkLabel(row, text="", font=F(24 if big else 14, True),
                             text_color=self.app.accent if big else TEXT)
        value.pack(side="right")
        return value


# ---------------------------- SELL ------------------------------------
class SellPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.pid = None
        self.text = ""
        self.unit = "kg"
        self.fruit_btns = {}

        # Today / goal card
        card = self.add_card()
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(top, text="🎯 Today's goal", font=F(13), text_color=MUTED).pack(side="left")
        self.goal_lbl = ctk.CTkLabel(top, text="", font=F(13, True), text_color=TEXT)
        self.goal_lbl.pack(side="right")
        self.goal_bar = ctk.CTkProgressBar(card, height=10, progress_color=app.accent,
                                           fg_color=CARD2)
        self.goal_bar.pack(fill="x", padx=14, pady=(0, 4))
        self.today_lbl = ctk.CTkLabel(card, text="", font=F(12), text_color=MUTED)
        self.today_lbl.pack(anchor="w", padx=14, pady=(0, 12))

        # 1. Fruit
        self.section_label("1 · Pick a fruit")
        self.grid_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_frame.pack(fill="x", padx=9)
        for c in range(3):
            self.grid_frame.grid_columnconfigure(c, weight=1, uniform="fruit")

        # 2. Weight
        self.section_label("2 · Enter weight")
        wc = self.add_card()
        row = ctk.CTkFrame(wc, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(12, 0))
        self.display = ctk.CTkLabel(row, text="0 kg", font=F(38, True), text_color=TEXT)
        self.display.pack(side="left")
        self.unit_seg = make_segmented(app, row, ["kg", "g"], self.set_unit, "kg", width=100)
        self.unit_seg.pack(side="right")

        chips = ctk.CTkFrame(wc, fg_color="transparent")
        chips.pack(fill="x", padx=12, pady=(8, 4))
        quick = [("¼ kg", "0.25"), ("½ kg", "0.5"), ("1 kg", "1"), ("2 kg", "2"), ("Clear", "")]
        for i, (label, value) in enumerate(quick):
            chips.grid_columnconfigure(i, weight=1, uniform="chip")
            make_button(app, chips, label, lambda v=value: self.quick(v), kind="soft",
                        height=36, font=F(13, True)).grid(row=0, column=i, padx=2, sticky="ew")

        pad = ctk.CTkFrame(wc, fg_color="transparent")
        pad.pack(fill="x", padx=10, pady=(4, 12))
        for i, key in enumerate(["1", "2", "3", "4", "5", "6", "7", "8", "9", ".", "0", "⌫"]):
            pad.grid_columnconfigure(i % 3, weight=1, uniform="key")
            make_button(app, pad, key, lambda k=key: self.press(k), kind="soft",
                        height=52, font=F(22, True)).grid(row=i // 3, column=i % 3,
                                                         padx=3, pady=3, sticky="ew")

        # 3. Price
        self.section_label("3 · Price")
        pc = self.add_card()
        row = ctk.CTkFrame(pc, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(12, 0))
        ctk.CTkLabel(row, text=f"Price per kg ({CURRENCY})", font=F(14), text_color=TEXT).pack(
            side="left")
        self.price_var = tk.StringVar()
        make_entry(row, "40", textvariable=self.price_var, width=100,
                   justify="center").pack(side="right")
        self.price_var.trace_add("write", lambda *a: self.update_preview())
        ctk.CTkLabel(pc, text="Customer pays", font=F(13), text_color=MUTED).pack(pady=(10, 0))
        self.total_lbl = ctk.CTkLabel(pc, text=money(0), font=F(40, True),
                                      text_color=app.accent)
        self.total_lbl.pack()
        self.sub_lbl = ctk.CTkLabel(pc, text="Pick a fruit to start", font=F(12),
                                    text_color=MUTED)
        self.sub_lbl.pack(pady=(0, 12))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=9, pady=(6, 16))
        row.grid_columnconfigure((0, 1), weight=1, uniform="act")
        make_button(app, row, "🧺 Add to Cart", self.add_to_cart, height=54).grid(
            row=0, column=0, padx=3, sticky="ew")
        make_button(app, row, "⚡ Sell Now", self.sell_now, kind="soft", height=54).grid(
            row=0, column=1, padx=3, sticky="ew")

    # ---- data ----
    def product(self):
        for p in self.store.products:
            if p["id"] == self.pid:
                return p
        return None

    def kg(self):
        value = num(self.text)
        if value is None:
            return 0.0
        return value / 1000 if self.unit == "g" else value

    # ---- drawing ----
    def refresh(self):
        if self.product() is None:
            self.pid = None
        for w in self.grid_frame.winfo_children():
            w.destroy()
        self.fruit_btns = {}
        if not self.store.products:
            ctk.CTkLabel(self.grid_frame, text="No fruits yet. Add some in Menu › Fruits & Prices.",
                         font=F(13), text_color=MUTED).grid(row=0, column=0, columnspan=3, pady=10)
        for i, p in enumerate(self.store.products):
            btn = make_button(
                self.app, self.grid_frame,
                f"{p['emoji']}\n{p['name']}\n{CURRENCY}{plain(p['sell'])}/kg",
                lambda pid=p["id"]: self.select(pid), kind="soft", height=80,
                font=F(13, True), corner_radius=16)
            btn.grid(row=i // 3, column=i % 3, padx=3, pady=3, sticky="nsew")
            self.fruit_btns[p["id"]] = btn
        self.style_fruits()
        self.update_goal()
        self.update_preview()

    def style_fruits(self):
        for pid, btn in self.fruit_btns.items():
            if pid == self.pid:
                btn.configure(fg_color=self.app.accent, hover_color=self.app.accent_hover,
                              text_color="white", border_width=2, border_color=self.app.accent)
            else:
                btn.configure(fg_color=CARD, hover_color=CARD2, text_color=TEXT,
                              border_width=1, border_color=BORDER)

    def update_goal(self):
        stats = self.app.compute("Today")
        goal = self.store.settings.get("goal", 0) or 0
        if goal > 0:
            self.goal_bar.set(min(max(stats["net"] / goal, 0), 1))
            self.goal_lbl.configure(text=f"{money(stats['net'])} / {money(goal)}")
        else:
            self.goal_bar.set(0)
            self.goal_lbl.configure(text="No goal set")
        self.today_lbl.configure(
            text=f"{stats['count']} sales  •  {money(stats['revenue'])} sold  •  "
                 f"{stats['kg']:.1f} kg  •  net profit {money(stats['net'])}")

    def update_preview(self):
        self.display.configure(text=f"{self.text or '0'} {self.unit}")
        price = num(self.price_var.get()) or 0.0
        kg = self.kg()
        self.total_lbl.configure(text=money(kg * price))
        product = self.product()
        if product is None:
            self.sub_lbl.configure(text="Pick a fruit to start")
        else:
            profit = kg * price - kg * product["cost"]
            self.sub_lbl.configure(
                text=f"{kg:.3f} kg × {CURRENCY}{plain(price)}/kg  •  profit {money(profit)}")

    # ---- input ----
    def select(self, pid):
        self.pid = pid
        self.price_var.set(plain(self.product()["sell"]))
        self.style_fruits()
        self.update_preview()

    def set_unit(self, value):
        self.unit = value
        self.update_preview()

    def quick(self, value):
        self.text = value
        self.unit = "kg"
        self.unit_seg.set("kg")
        self.update_preview()

    def press(self, key):
        if key == "⌫":
            self.text = self.text[:-1]
        elif key == ".":
            if "." in self.text:
                return
            self.text = (self.text or "0") + "."
        else:
            if len(self.text) >= 7:
                return
            self.text = key if self.text == "0" else self.text + key
        self.update_preview()

    # ---- actions ----
    def make_item(self):
        product = self.product()
        if product is None:
            self.app.toast("Pick a fruit first", "err")
            return None
        kg = self.kg()
        if kg <= 0:
            self.app.toast("Enter a weight first", "err")
            return None
        price = num(self.price_var.get())
        if price is None or price < 0:
            self.app.toast("Enter a valid price", "err")
            return None
        return {"fruit": product["name"], "emoji": product["emoji"],
                "kg": round(kg, 4), "sell": price, "cost": product["cost"]}

    def reset_input(self):
        self.text = ""
        self.update_preview()

    def add_to_cart(self):
        item = self.make_item()
        if not item:
            return
        self.app.cart.append(item)
        self.reset_input()
        self.app.update_nav()
        self.app.toast(f"Added {item['kg']:.3f} kg {item['fruit']} to cart")

    def sell_now(self):
        item = self.make_item()
        if not item:
            return
        total = item["kg"] * item["sell"]
        self.app.record_sale([item], 0.0, total, "")
        self.reset_input()
        self.update_goal()
        self.app.toast(f"Sold {item['fruit']} for {money(total)} ✓")


# ---------------------------- CART ------------------------------------
class CartPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.disc_mode = CURRENCY
        self.title_label("Your Cart")
        self.items_card = self.add_card()

        sc = self.add_card()
        row = ctk.CTkFrame(sc, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(14, 6))
        ctk.CTkLabel(row, text="Discount", font=F(14, True), text_color=TEXT).pack(side="left")
        self.disc_seg = make_segmented(app, row, [CURRENCY, "%"], self.set_mode,
                                       CURRENCY, width=100)
        self.disc_seg.pack(side="right")
        self.disc_var = tk.StringVar()
        make_entry(row, "0", textvariable=self.disc_var, width=80,
                   justify="center").pack(side="right", padx=8)
        self.disc_var.trace_add("write", lambda *a: self.update_totals())

        self.sub_val = self.line(sc, "Subtotal")
        self.disc_val = self.line(sc, "Discount")
        ctk.CTkFrame(sc, height=1, fg_color=BORDER).pack(fill="x", padx=14, pady=6)
        self.total_val = self.line(sc, "TOTAL", big=True)
        ctk.CTkLabel(sc, text="", height=4).pack()

        pc = self.add_card()
        ctk.CTkLabel(pc, text="💵 Cash received", font=F(14, True), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(12, 4))
        self.cash_var = tk.StringVar()
        make_entry(pc, "Optional", textvariable=self.cash_var).pack(fill="x", padx=14)
        self.cash_var.trace_add("write", lambda *a: self.update_totals())
        chips = ctk.CTkFrame(pc, fg_color="transparent")
        chips.pack(fill="x", padx=12, pady=6)
        for i, label in enumerate(["Exact", "50", "100", "200", "500", "1000"]):
            chips.grid_columnconfigure(i, weight=1, uniform="cash")
            make_button(app, chips, label, lambda v=label: self.set_cash(v), kind="soft",
                        height=34, font=F(12, True)).grid(row=0, column=i, padx=2, sticky="ew")
        self.change_lbl = ctk.CTkLabel(pc, text="", font=F(18, True), text_color=MUTED)
        self.change_lbl.pack(pady=(4, 6))

        ctk.CTkLabel(pc, text="📝 Note", font=F(14, True), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(4, 4))
        self.note_var = tk.StringVar()
        make_entry(pc, "Customer name, suki, etc. (optional)",
                   textvariable=self.note_var).pack(fill="x", padx=14, pady=(0, 14))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=9, pady=(6, 16))
        row.grid_columnconfigure(0, weight=2, uniform="a")
        row.grid_columnconfigure(1, weight=1, uniform="a")
        make_button(app, row, "✅ Complete Sale", self.complete, height=54).grid(
            row=0, column=0, padx=3, sticky="ew")
        make_button(app, row, "Clear", self.clear_cart, kind="soft", height=54).grid(
            row=0, column=1, padx=3, sticky="ew")

    def calc(self):
        subtotal = sum(i["kg"] * i["sell"] for i in self.app.cart)
        value = num(self.disc_var.get()) or 0.0
        discount = subtotal * value / 100 if self.disc_mode == "%" else value
        discount = min(max(discount, 0.0), subtotal)
        return subtotal, discount, subtotal - discount

    def set_mode(self, value):
        self.disc_mode = value
        self.update_totals()

    def set_cash(self, label):
        if label == "Exact":
            self.cash_var.set(plain(self.calc()[2]))
        else:
            self.cash_var.set(label)

    def refresh(self):
        for w in self.items_card.winfo_children():
            w.destroy()
        cart = self.app.cart
        if not cart:
            ctk.CTkLabel(self.items_card, text="🧺\nYour cart is empty", font=F(15),
                         text_color=MUTED).pack(pady=(24, 8))
            make_button(self.app, self.items_card, "Go to Sell",
                        lambda: self.app.show_page("sell"), kind="soft", height=40).pack(
                pady=(0, 20))
        for index, item in enumerate(cart):
            row = ctk.CTkFrame(self.items_card, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=(10 if index == 0 else 4, 4))
            row.grid_columnconfigure(0, weight=1)
            info = ctk.CTkFrame(row, fg_color="transparent")
            info.grid(row=0, column=0, sticky="w")
            ctk.CTkLabel(info, text=f"{item['emoji']} {item['fruit']}", font=F(15, True),
                         text_color=TEXT).pack(anchor="w")
            ctk.CTkLabel(info, text=f"{item['kg']:.3f} kg × {CURRENCY}{plain(item['sell'])}",
                         font=F(12), text_color=MUTED).pack(anchor="w")
            ctk.CTkLabel(row, text=money(item["kg"] * item["sell"]), font=F(15, True),
                         text_color=self.app.accent).grid(row=0, column=1, padx=8)
            make_button(self.app, row, "✕", lambda i=index: self.remove(i), kind="soft",
                        width=36, height=36, font=F(14, True)).grid(row=0, column=2)
        if cart:
            ctk.CTkLabel(self.items_card, text="", height=6).pack()
        self.update_totals()

    def remove(self, index):
        self.app.cart.pop(index)
        self.app.update_nav()
        self.refresh()

    def update_totals(self):
        subtotal, discount, total = self.calc()
        self.sub_val.configure(text=money(subtotal))
        self.disc_val.configure(text=("-" + money(discount)) if discount else money(0))
        self.total_val.configure(text=money(total))
        cash = num(self.cash_var.get())
        if cash is None:
            self.change_lbl.configure(text="Enter cash to see the change", text_color=MUTED,
                                      font=F(14))
        elif cash >= total - 1e-9:
            self.change_lbl.configure(text=f"Change: {money(cash - total)}", text_color=GOOD,
                                      font=F(20, True))
        else:
            self.change_lbl.configure(text=f"Short by {money(total - cash)}", text_color=BAD,
                                      font=F(20, True))

    def clear_cart(self):
        if not self.app.cart:
            return
        self.app.cart.clear()
        self.reset_fields()
        self.app.update_nav()
        self.refresh()

    def reset_fields(self):
        self.disc_var.set("")
        self.cash_var.set("")
        self.note_var.set("")

    def complete(self):
        if not self.app.cart:
            self.app.toast("Your cart is empty", "err")
            return
        _, discount, total = self.calc()
        cash = num(self.cash_var.get())
        if cash is not None and cash < total - 1e-9:
            if not confirm(self.app, "Cash is short",
                           f"The cash received is {money(total - cash)} less than the total. "
                           "Record the sale anyway?", "Record anyway"):
                return
        paid = cash if cash is not None else total
        sale = self.app.record_sale(list(self.app.cart), discount, paid,
                                    self.note_var.get().strip())
        self.app.cart.clear()
        self.reset_fields()
        self.app.update_nav()
        self.refresh()
        self.app.open_dialog(lambda: ReceiptDialog(self.app, sale))


# --------------------------- RECORDS ----------------------------------
class RecordsPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.period = "Today"
        self.limit = 25
        self._after = None
        self.title_label("Sales Records")

        make_segmented(app, self, PERIODS, self.set_period, "Today").pack(
            fill="x", padx=14, pady=(2, 8))
        self.search_var = tk.StringVar()
        search = make_entry(self, "🔍  Search fruit or note", textvariable=self.search_var)
        search.pack(fill="x", padx=14, pady=(0, 6))
        search.bind("<KeyRelease>", self.on_search)

        card = self.add_card()
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=6, pady=10)
        self.sum_lbls = []
        for i, title in enumerate(["Sales", "Total", "Profit"]):
            row.grid_columnconfigure(i, weight=1, uniform="sum")
            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.grid(row=0, column=i)
            ctk.CTkLabel(cell, text=title, font=F(12), text_color=MUTED).pack()
            lbl = ctk.CTkLabel(cell, text="0", font=F(17, True), text_color=TEXT)
            lbl.pack()
            self.sum_lbls.append(lbl)

        self.list_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="x", padx=12)
        self.more_btn = make_button(app, self, "Load more", self.load_more, kind="soft",
                                    height=40)

    def set_period(self, value):
        self.period = value
        self.limit = 25
        self.refresh()

    def on_search(self, _event=None):
        if self._after:
            self.after_cancel(self._after)
        self._after = self.after(250, self.reset_and_refresh)

    def reset_and_refresh(self):
        self.limit = 25
        self.refresh()

    def load_more(self):
        self.limit += 25
        self.refresh()

    def matches(self, sale, query):
        if not query:
            return True
        if query in sale.get("note", "").lower():
            return True
        return any(query in i["fruit"].lower() for i in sale["items"])

    def refresh(self):
        query = self.search_var.get().strip().lower()
        sales = [s for s in self.store.sales
                 if in_period(s["time"], self.period) and self.matches(s, query)]
        sales.sort(key=lambda s: (s["time"], s["id"]), reverse=True)

        self.sum_lbls[0].configure(text=str(len(sales)))
        self.sum_lbls[1].configure(text=money(sum(sale_total(s) for s in sales)))
        profit = sum(sale_profit(s) for s in sales)
        self.sum_lbls[2].configure(text=money(profit), text_color=GOOD if profit >= 0 else BAD)

        for w in self.list_frame.winfo_children():
            w.destroy()
        if not sales:
            ctk.CTkLabel(self.list_frame, text="🧾\nNo sales here yet", font=F(15),
                         text_color=MUTED).pack(pady=30)
        for sale in sales[:self.limit]:
            self.add_row(sale)
        self.more_btn.pack_forget()
        if len(sales) > self.limit:
            self.more_btn.pack(fill="x", padx=14, pady=(6, 16))

    def add_row(self, sale):
        card = ctk.CTkFrame(self.list_frame, fg_color=CARD, corner_radius=16)
        card.pack(fill="x", pady=4)
        card.grid_columnconfigure(0, weight=1)
        left = ctk.CTkFrame(card, fg_color="transparent")
        left.grid(row=0, column=0, sticky="w", padx=14, pady=10)
        summary = ", ".join(f"{i['emoji']} {i['fruit']} {i['kg']:.2f}kg" for i in sale["items"])
        ctk.CTkLabel(left, text=summary, font=F(14, True), text_color=TEXT, wraplength=230,
                     justify="left", anchor="w").pack(anchor="w")
        meta = f"#{sale['id']} • {sale['time']}"
        if sale.get("note"):
            meta += f" • {sale['note']}"
        ctk.CTkLabel(left, text=meta, font=F(11), text_color=MUTED, wraplength=230,
                     justify="left", anchor="w").pack(anchor="w")
        right = ctk.CTkFrame(card, fg_color="transparent")
        right.grid(row=0, column=1, padx=14)
        ctk.CTkLabel(right, text=money(sale_total(sale)), font=F(16, True),
                     text_color=self.app.accent).pack(anchor="e")
        profit = sale_profit(sale)
        ctk.CTkLabel(right, text=f"profit {money(profit)}", font=F(11),
                     text_color=GOOD if profit >= 0 else BAD).pack(anchor="e")
        bind_click(card, lambda s=sale: self.open(s))

    def open(self, sale):
        self.app.open_dialog(lambda: ReceiptDialog(self.app, sale, on_delete=self.delete_sale))

    def delete_sale(self, sale):
        self.store.sales.remove(sale)
        self.store.save()
        self.refresh()
        self.app.update_header()
        self.app.toast("Sale deleted")


# ---------------------------- STATS -----------------------------------
class StatsPage(Page):
    TILES = [("revenue", "💰 Sales"), ("gross", "📦 Gross profit"),
             ("expenses", "💸 Expenses"), ("net", "📈 Net profit"),
             ("kg", "⚖️ Kilos sold"), ("count", "🧾 Transactions"),
             ("avg", "🛍 Average sale"), ("best", "🏆 Best seller")]

    def __init__(self, app):
        super().__init__(app)
        self.period = "Today"
        self.chart_mode = "Sales"
        self.title_label("Statistics")
        make_segmented(app, self, PERIODS, self.set_period, "Today").pack(
            fill="x", padx=14, pady=(2, 8))

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="x", padx=9)
        grid.grid_columnconfigure((0, 1), weight=1, uniform="tile")
        self.tiles = {}
        for i, (key, title) in enumerate(self.TILES):
            tile = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=16)
            tile.grid(row=i // 2, column=i % 2, padx=3, pady=3, sticky="nsew")
            ctk.CTkLabel(tile, text=title, font=F(12), text_color=MUTED).pack(
                anchor="w", padx=14, pady=(10, 0))
            value = ctk.CTkLabel(tile, text="-", font=F(19, True), text_color=TEXT)
            value.pack(anchor="w", padx=14, pady=(0, 10))
            self.tiles[key] = value

        chart_card = self.add_card()
        head = ctk.CTkFrame(chart_card, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(12, 0))
        ctk.CTkLabel(head, text="Last 7 days", font=F(15, True), text_color=TEXT).pack(
            side="left")
        make_segmented(app, head, ["Sales", "Profit"], self.set_chart_mode, "Sales",
                       width=150, height=30).pack(side="right")
        self.canvas = tk.Canvas(chart_card, height=190, highlightthickness=0, bd=0,
                                bg=col(CARD))
        self.canvas.pack(fill="x", padx=8, pady=(6, 10))
        self.canvas.bind("<Configure>", lambda e: self.draw_chart())

        self.section_label("By fruit")
        self.fruit_card = self.add_card()

    def set_period(self, value):
        self.period = value
        self.refresh()

    def set_chart_mode(self, value):
        self.chart_mode = value
        self.draw_chart()

    def refresh(self):
        data = self.app.compute(self.period)
        t = self.tiles
        t["revenue"].configure(text=money(data["revenue"]))
        t["gross"].configure(text=money(data["gross"]))
        t["expenses"].configure(text=money(data["expenses"]))
        t["net"].configure(text=money(data["net"]),
                           text_color=GOOD if data["net"] >= 0 else BAD)
        t["kg"].configure(text=f"{data['kg']:.2f} kg")
        t["count"].configure(text=str(data["count"]))
        t["avg"].configure(text=money(data["avg"]))
        best = data["best"]
        t["best"].configure(text=f"{best['emoji']} {best['fruit']}" if best else "-",
                            font=F(16, True))

        for w in self.fruit_card.winfo_children():
            w.destroy()
        if not data["fruits"]:
            ctk.CTkLabel(self.fruit_card, text="No sales in this period yet.", font=F(14),
                         text_color=MUTED).pack(pady=24)
        top = max((f["rev"] for f in data["fruits"]), default=1) or 1
        for f in data["fruits"]:
            row = ctk.CTkFrame(self.fruit_card, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=(10, 0))
            ctk.CTkLabel(row, text=f"{f['emoji']} {f['fruit']}", font=F(14, True),
                         text_color=TEXT).pack(side="left")
            ctk.CTkLabel(row, text=money(f["rev"]), font=F(14, True),
                         text_color=self.app.accent).pack(side="right")
            bar = ctk.CTkProgressBar(self.fruit_card, height=8, fg_color=CARD2,
                                     progress_color=self.app.accent)
            bar.set(f["rev"] / top)
            bar.pack(fill="x", padx=14, pady=(4, 2))
            margin = f["profit"] / f["rev"] * 100 if f["rev"] else 0
            ctk.CTkLabel(self.fruit_card,
                         text=f"{f['kg']:.2f} kg  •  profit {money(f['profit'])}  •  "
                              f"margin {margin:.0f}%",
                         font=F(11), text_color=MUTED).pack(anchor="w", padx=14)
        ctk.CTkLabel(self.fruit_card, text="", height=8).pack()
        self.after(60, self.draw_chart)

    def draw_chart(self):
        c = self.canvas
        c.delete("all")
        c.configure(bg=col(CARD))
        w, h = c.winfo_width(), c.winfo_height()
        if w < 60:
            return
        today = datetime.now().date()
        days = [today - timedelta(days=6 - i) for i in range(7)]
        totals = {d: 0.0 for d in days}
        for s in self.store.sales:
            d = parse_time(s["time"]).date()
            if d in totals:
                totals[d] += sale_total(s) if self.chart_mode == "Sales" else sale_profit(s)
        if self.chart_mode == "Profit":
            for e in self.store.expenses:
                d = parse_time(e["time"]).date()
                if d in totals:
                    totals[d] -= e["amount"]
        values = [totals[d] for d in days]

        side, top, bottom = 12, 26, 24
        base = h - bottom
        usable = base - top
        peak = max(max(values), 1)
        slot = (w - 2 * side) / 7
        bar_w = slot * 0.58
        light = tint(self.app.accent, 0.55)
        c.create_line(side, base, w - side, base, fill=col(BORDER))
        for i, (d, v) in enumerate(zip(days, values)):
            x0 = side + i * slot + (slot - bar_w) / 2
            bar_h = max(v, 0) / peak * usable
            c.create_rectangle(x0, base - bar_h, x0 + bar_w, base, outline="",
                               fill=self.app.accent if d == today else light)
            c.create_text(x0 + bar_w / 2, base - bar_h - 9, text=short(v),
                          fill=col(TEXT if v >= 0 else BAD), font=("Arial", 9, "bold"))
            c.create_text(x0 + bar_w / 2, h - 11, text=d.strftime("%a"),
                          fill=col(MUTED), font=("Arial", 9))


# ----------------------------- MENU -----------------------------------
class MenuPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.title_label("Menu")
        for icon, text, target in [("🍎", "Fruits & Prices", "products"),
                                   ("💸", "Expenses", "expenses"),
                                   ("⚙️", "Settings", "settings")]:
            make_button(app, self, f"{icon}   {text}", lambda t=target: app.show_page(t),
                        kind="soft", height=60, anchor="w", font=F(16, True),
                        fg_color=CARD, hover_color=CARD2).pack(fill="x", padx=12, pady=5)

        card = self.add_card()
        ctk.CTkLabel(card, text=f"🍉 {APP_NAME}  v{VERSION}", font=F(15, True),
                     text_color=TEXT).pack(anchor="w", padx=14, pady=(14, 4))
        tips = ("• Your data is saved automatically in data.json\n"
                "• On a computer you can type the weight with your keyboard:\n"
                "   digits, Backspace to delete, Enter to add to cart\n"
                "• Tap a record to see its receipt\n"
                "• Make backups in Settings › Data")
        ctk.CTkLabel(card, text=tips, font=F(12), text_color=MUTED, justify="left").pack(
            anchor="w", padx=14, pady=(0, 14))


# ---------------------------- PRODUCTS --------------------------------
class ProductsPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.back_bar()
        self.title_label("Fruits & Prices")
        make_button(app, self, "➕  Add a fruit", self.add).pack(fill="x", padx=14, pady=(4, 4))
        ctk.CTkLabel(self, text="Set your buying cost per kg so your profit is correct.",
                     font=F(12), text_color=MUTED).pack(anchor="w", padx=16, pady=(2, 6))
        self.list_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="x", padx=12, pady=(0, 16))

    def add(self):
        self.app.open_dialog(lambda: ProductDialog(self.app, None, self.refresh))

    def edit(self, product):
        self.app.open_dialog(lambda: ProductDialog(self.app, product, self.refresh))

    def delete(self, product):
        if confirm(self.app, f"Delete {product['name']}?",
                   "Past sales keep their records. You can add it again anytime.",
                   "Delete", danger=True):
            self.store.products.remove(product)
            self.store.save()
            self.refresh()
            self.app.toast(f"Deleted {product['name']}")

    def refresh(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        if not self.store.products:
            ctk.CTkLabel(self.list_frame, text="No fruits yet.\nTap “Add a fruit”.",
                         font=F(14), text_color=MUTED).pack(pady=24)
        for p in self.store.products:
            row = ctk.CTkFrame(self.list_frame, fg_color=CARD, corner_radius=16)
            row.pack(fill="x", pady=4)
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text=p["emoji"], font=F(30)).grid(row=0, column=0,
                                                                padx=(14, 8), pady=10)
            info = ctk.CTkFrame(row, fg_color="transparent")
            info.grid(row=0, column=1, sticky="w")
            ctk.CTkLabel(info, text=p["name"], font=F(15, True), text_color=TEXT).pack(anchor="w")
            margin = (p["sell"] - p["cost"]) / p["sell"] * 100 if p["sell"] else 0
            ctk.CTkLabel(info, text=f"Sell {CURRENCY}{plain(p['sell'])}  •  "
                                    f"Cost {CURRENCY}{plain(p['cost'])}  •  {margin:.0f}% margin",
                         font=F(11), text_color=MUTED).pack(anchor="w")
            btns = ctk.CTkFrame(row, fg_color="transparent")
            btns.grid(row=0, column=2, padx=8)
            make_button(self.app, btns, "✏️", lambda p=p: self.edit(p), kind="soft",
                        width=40, height=40).pack(side="left", padx=2)
            make_button(self.app, btns, "🗑", lambda p=p: self.delete(p), kind="soft",
                        width=40, height=40).pack(side="left", padx=2)


# ---------------------------- EXPENSES --------------------------------
class ExpensesPage(Page):
    LABELS = ["Transport", "Bags", "Ice", "Rent", "Other"]

    def __init__(self, app):
        super().__init__(app)
        self.period = "Today"
        self.back_bar()
        self.title_label("Expenses")

        card = self.add_card()
        ctk.CTkLabel(card, text="Add an expense", font=F(15, True), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(12, 4))
        chips = ctk.CTkFrame(card, fg_color="transparent")
        chips.pack(fill="x", padx=12)
        self.label_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        for i, label in enumerate(self.LABELS):
            chips.grid_columnconfigure(i, weight=1, uniform="lab")
            make_button(app, chips, label, lambda v=label: self.label_var.set(v), kind="soft",
                        height=34, font=F(12, True)).grid(row=0, column=i, padx=2, sticky="ew")
        make_entry(card, "What was it for?", textvariable=self.label_var).pack(
            fill="x", padx=14, pady=(8, 4))
        make_entry(card, f"Amount ({CURRENCY})", textvariable=self.amount_var).pack(
            fill="x", padx=14, pady=4)
        make_button(app, card, "➕ Add expense", self.add).pack(fill="x", padx=14, pady=(6, 14))

        make_segmented(app, self, PERIODS, self.set_period, "Today").pack(
            fill="x", padx=14, pady=(6, 4))
        self.total_lbl = ctk.CTkLabel(self, text="", font=F(16, True), text_color=BAD)
        self.total_lbl.pack(anchor="w", padx=16, pady=(4, 2))
        self.list_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="x", padx=12, pady=(0, 16))

    def set_period(self, value):
        self.period = value
        self.refresh()

    def add(self):
        amount = num(self.amount_var.get())
        if amount is None or amount <= 0:
            self.app.toast("Enter a valid amount", "err")
            return
        self.store.expenses.append({
            "id": self.store.next_id(self.store.expenses),
            "time": datetime.now().strftime(TIME_FMT),
            "label": self.label_var.get().strip() or "Expense",
            "amount": amount})
        self.store.save()
        self.label_var.set("")
        self.amount_var.set("")
        self.refresh()
        self.app.update_header()
        self.app.toast("Expense added")

    def delete(self, expense):
        if confirm(self.app, "Delete expense?", f"{expense['label']} • {money(expense['amount'])}",
                   "Delete", danger=True):
            self.store.expenses.remove(expense)
            self.store.save()
            self.refresh()
            self.app.update_header()

    def refresh(self):
        items = [e for e in self.store.expenses if in_period(e["time"], self.period)]
        items.sort(key=lambda e: (e["time"], e["id"]), reverse=True)
        self.total_lbl.configure(text=f"Total: {money(sum(e['amount'] for e in items))}")
        for w in self.list_frame.winfo_children():
            w.destroy()
        if not items:
            ctk.CTkLabel(self.list_frame, text="No expenses here 🎉", font=F(14),
                         text_color=MUTED).pack(pady=20)
        for e in items[:100]:
            row = ctk.CTkFrame(self.list_frame, fg_color=CARD, corner_radius=16)
            row.pack(fill="x", pady=4)
            row.grid_columnconfigure(0, weight=1)
            info = ctk.CTkFrame(row, fg_color="transparent")
            info.grid(row=0, column=0, sticky="w", padx=14, pady=10)
            ctk.CTkLabel(info, text=e["label"], font=F(14, True), text_color=TEXT).pack(anchor="w")
            ctk.CTkLabel(info, text=e["time"], font=F(11), text_color=MUTED).pack(anchor="w")
            ctk.CTkLabel(row, text=money(e["amount"]), font=F(15, True),
                         text_color=BAD).grid(row=0, column=1, padx=8)
            make_button(self.app, row, "✕", lambda e=e: self.delete(e), kind="soft",
                        width=36, height=36, font=F(14, True)).grid(row=0, column=2, padx=(0, 10))


# ---------------------------- SETTINGS --------------------------------
class SettingsPage(Page):
    def __init__(self, app):
        super().__init__(app)
        s = self.store.settings
        self.back_bar()
        self.title_label("Settings")

        # Shop
        card = self.add_card()
        ctk.CTkLabel(card, text="🏪 Shop", font=F(15, True), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(12, 4))
        self.shop_var = tk.StringVar(value=s["shop"])
        self.cur_var = tk.StringVar(value=s["currency"])
        self.goal_var = tk.StringVar(value=plain(s.get("goal", 0)))
        for label, var in [("Shop name", self.shop_var), ("Currency symbol", self.cur_var),
                           ("Daily profit goal (0 = none)", self.goal_var)]:
            ctk.CTkLabel(card, text=label, font=F(12), text_color=MUTED).pack(
                anchor="w", padx=14, pady=(6, 0))
            make_entry(card, textvariable=var).pack(fill="x", padx=14, pady=(2, 0))
        make_button(app, card, "Save", self.save_shop).pack(fill="x", padx=14, pady=14)

        # Appearance
        card = self.add_card()
        ctk.CTkLabel(card, text="🎨 Appearance", font=F(15, True), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(12, 6))
        make_segmented(app, card, ["Light", "Dark", "System"], self.set_appearance,
                       s["appearance"]).pack(fill="x", padx=14)
        ctk.CTkLabel(card, text="Accent colour", font=F(12), text_color=MUTED).pack(
            anchor="w", padx=14, pady=(12, 4))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 14))
        for i, (name, hex_color) in enumerate(ACCENTS.items()):
            row.grid_columnconfigure(i, weight=1)
            chosen = name == s["accent"]
            ctk.CTkButton(row, text="✓" if chosen else "", width=48, height=48,
                          corner_radius=24, fg_color=hex_color, hover_color=shade(hex_color, 0.85),
                          text_color="white", font=F(18, True),
                          command=lambda n=name: self.set_accent(n)).grid(row=0, column=i)

        # Data
        card = self.add_card()
        ctk.CTkLabel(card, text="💾 Data", font=F(15, True), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(12, 6))
        for text, cmd, kind in [("📤 Export sales to CSV (Excel)", self.export_csv, "soft"),
                                ("🗄 Backup everything (JSON)", self.backup, "soft"),
                                ("♻️ Restore from backup", self.restore, "soft"),
                                ("🧹 Clear all sales", self.clear_sales, "danger"),
                                ("⚠️ Reset the whole app", self.reset_all, "danger")]:
            make_button(app, card, text, cmd, kind=kind, anchor="w").pack(
                fill="x", padx=14, pady=4)
        ctk.CTkLabel(card, text="", height=8).pack()

    def save_shop(self):
        goal = num(self.goal_var.get())
        if goal is None or goal < 0:
            self.app.toast("Goal must be a number (0 or more)", "err")
            return
        s = self.store.settings
        s["shop"] = self.shop_var.get().strip() or DEFAULT_SETTINGS["shop"]
        s["currency"] = self.cur_var.get().strip()[:3] or "₱"
        s["goal"] = goal
        self.store.save()
        self.app.apply_settings()
        self.app.after(50, lambda: self.app.rebuild("settings", "Settings saved"))

    def set_appearance(self, value):
        self.store.settings["appearance"] = value
        self.store.save()
        self.app.apply_settings()
        self.app.after(50, lambda: self.app.rebuild("settings"))

    def set_accent(self, name):
        self.store.settings["accent"] = name
        self.store.save()
        self.app.apply_settings()
        self.app.after(50, lambda: self.app.rebuild("settings"))

    def export_csv(self):
        if not self.store.sales:
            self.app.toast("No sales to export yet", "err")
            return
        path = filedialog.asksaveasfilename(
            parent=self.app, defaultextension=".csv", filetypes=[("CSV file", "*.csv")],
            initialfile=f"fruit_sales_{datetime.now():%Y-%m-%d}.csv")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["Sale ID", "Date/Time", "Fruit", "Kg", "Sell rate", "Cost rate",
                            "Line total", "Line cost", "Sale discount", "Note"])
                for s in sorted(self.store.sales, key=lambda s: (s["time"], s["id"])):
                    for n, it in enumerate(s["items"]):
                        w.writerow([s["id"], s["time"], it["fruit"], f"{it['kg']:.3f}",
                                    it["sell"], it["cost"], f"{it['kg'] * it['sell']:.2f}",
                                    f"{it['kg'] * it['cost']:.2f}",
                                    f"{s.get('discount', 0):.2f}" if n == 0 else "",
                                    s.get("note", "") if n == 0 else ""])
                sales = self.store.sales
                revenue = sum(sale_total(s) for s in sales)
                cost = sum(sale_cost(s) for s in sales)
                w.writerow([])
                w.writerow(["Total kilos", f"{sum(sale_kg(s) for s in sales):.3f}"])
                w.writerow(["Total sales (after discounts)", f"{revenue:.2f}"])
                w.writerow(["Total cost", f"{cost:.2f}"])
                w.writerow(["Gross profit", f"{revenue - cost:.2f}"])
                w.writerow(["Total expenses",
                            f"{sum(e['amount'] for e in self.store.expenses):.2f}"])
        except OSError:
            self.app.toast("Could not save that file", "err")
            return
        self.app.toast("Exported ✓")

    def backup(self):
        path = filedialog.asksaveasfilename(
            parent=self.app, defaultextension=".json", filetypes=[("JSON backup", "*.json")],
            initialfile=f"fruit_tracker_backup_{datetime.now():%Y-%m-%d}.json")
        if not path:
            return
        try:
            self.store.save()
            shutil.copyfile(self.store.path, path)
        except OSError:
            self.app.toast("Could not save the backup", "err")
            return
        self.app.toast("Backup saved ✓")

    def restore(self):
        path = filedialog.askopenfilename(parent=self.app,
                                          filetypes=[("JSON backup", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict) or not isinstance(raw.get("sales"), list):
                raise ValueError
        except (OSError, ValueError):
            self.app.toast("That is not a valid backup file", "err")
            return
        if not confirm(self.app, "Restore backup?",
                       "This replaces ALL your current data with the backup.",
                       "Restore", danger=True):
            return
        self.store.set_data(raw)
        self.store.save()
        self.app.apply_settings()
        self.app.cart.clear()
        self.app.rebuild("settings", "Backup restored ✓")

    def clear_sales(self):
        if confirm(self.app, "Clear all sales?",
                   "Every recorded sale will be deleted. Your fruits and expenses stay.",
                   "Clear sales", danger=True):
            self.store.sales.clear()
            self.store.save()
            self.app.update_header()
            self.app.toast("All sales cleared")

    def reset_all(self):
        if confirm(self.app, "Reset everything?",
                   "Sales, expenses, fruits and settings will all be erased.",
                   "Erase all", danger=True):
            self.store.data = self.store.fresh()
            self.store.save()
            self.app.cart.clear()
            self.app.apply_settings()
            self.app.rebuild("sell", "App reset")


# ----------------------------------------------------------------------
# The app
# ----------------------------------------------------------------------
class App(ctk.CTk):
    NAV = [("sell", "🛒", "Sell"), ("cart", "🧺", "Cart"), ("records", "📋", "Records"),
           ("stats", "📊", "Stats"), ("menu", "☰", "Menu")]
    SUBPAGES = {"products": "menu", "expenses": "menu", "settings": "menu"}

    def __init__(self):
        super().__init__()
        self.store = Store(DATA_FILE)
        self.cart = []
        self.current = None
        self._toast = None
        self._dialog = None
        self.apply_settings()

        self.title(APP_NAME)
        height = min(820, max(self.winfo_screenheight() - 120, 560))
        self.geometry(f"430x{height}")
        self.minsize(360, 540)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.build_ui()
        self.show_page("sell")
        self.bind("<Key>", self.on_key)

    # ---- settings ----
    def apply_settings(self):
        global CURRENCY
        s = self.store.settings
        CURRENCY = s.get("currency") or "₱"
        ctk.set_appearance_mode(s.get("appearance", "Light"))
        self.accent = ACCENTS.get(s.get("accent"), ACCENTS["Mint"])
        self.accent_hover = shade(self.accent, 0.85)

    # ---- layout ----
    def build_ui(self):
        for w in self.winfo_children():
            w.destroy()
        self.configure(fg_color=BG)

        self.header = ctk.CTkFrame(self, fg_color=CARD, corner_radius=0)
        self.header.grid(row=0, column=0, sticky="ew")
        self.header.grid_columnconfigure(0, weight=1)
        self.shop_lbl = ctk.CTkLabel(self.header, text="", font=F(18, True), text_color=TEXT)
        self.shop_lbl.grid(row=0, column=0, sticky="w", padx=16, pady=14)
        self.chip = ctk.CTkLabel(self.header, text="", font=F(13, True),
                                 fg_color=self.accent, text_color="white", corner_radius=14)
        self.chip.grid(row=0, column=1, padx=14)

        self.container = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.container.grid(row=1, column=0, sticky="nsew")

        self.nav = ctk.CTkFrame(self, fg_color=CARD, corner_radius=0)
        self.nav.grid(row=2, column=0, sticky="ew")
        self.nav_btns = {}
        for i, (key, icon, label) in enumerate(self.NAV):
            self.nav.grid_columnconfigure(i, weight=1, uniform="nav")
            btn = ctk.CTkButton(self.nav, text=f"{icon}\n{label}", fg_color="transparent",
                                hover_color=CARD2, text_color=MUTED, corner_radius=12,
                                height=58, font=F(12, True),
                                command=lambda k=key: self.show_page(k))
            btn.grid(row=0, column=i, padx=2, pady=6, sticky="ew")
            self.nav_btns[key] = btn

        self.pages = {
            "sell": SellPage(self), "cart": CartPage(self), "records": RecordsPage(self),
            "stats": StatsPage(self), "menu": MenuPage(self),
            "products": ProductsPage(self), "expenses": ExpensesPage(self),
            "settings": SettingsPage(self),
        }
        self.current = None
        self.update_header()

    def show_page(self, name):
        if self.current:
            self.pages[self.current].pack_forget()
        self.current = name
        page = self.pages[name]
        page.refresh()
        page.pack(fill="both", expand=True)
        self.update_nav()

    def rebuild(self, page="sell", message=None):
        self.build_ui()
        self.show_page(page)
        if message:
            self.toast(message)

    def update_nav(self):
        active = self.SUBPAGES.get(self.current, self.current)
        for key, icon, label in self.NAV:
            text = f"{icon}\n{label}"
            if key == "cart" and self.cart:
                text = f"{icon}\n{label} ({len(self.cart)})"
            on = key == active
            self.nav_btns[key].configure(
                text=text, text_color=self.accent if on else MUTED,
                fg_color=CARD2 if on else "transparent")

    def update_header(self):
        self.shop_lbl.configure(text=f"🍉 {self.store.settings['shop']}")
        today = self.compute("Today")
        self.chip.configure(text=f"  Today {money(today['revenue'])}  ")

    # ---- popups ----
    def toast(self, text, kind="ok"):
        try:
            if self._toast is not None and self._toast.winfo_exists():
                self._toast.destroy()
        except tk.TclError:
            pass
        frame = ctk.CTkFrame(self, corner_radius=20,
                             fg_color=self.accent if kind == "ok" else RED)
        ctk.CTkLabel(frame, text=text, font=F(14, True), text_color="white").pack(
            padx=18, pady=8)
        frame.place(relx=0.5, rely=1.0, y=-86, anchor="s")
        self._toast = frame

        def remove():
            try:
                frame.destroy()
            except tk.TclError:
                pass
        self.after(2200, remove)

    def open_dialog(self, factory):
        try:
            if self._dialog is not None and self._dialog.winfo_exists():
                return
        except tk.TclError:
            pass
        self._dialog = factory()

    # ---- keyboard (handy on a computer) ----
    def on_key(self, event):
        if self.current != "sell":
            return
        try:
            focused = self.focus_get()
        except KeyError:
            return
        if isinstance(focused, tk.Entry):
            return
        sell = self.pages["sell"]
        if event.char and event.char in "0123456789.":
            sell.press(event.char)
        elif event.keysym == "BackSpace":
            sell.press("⌫")
        elif event.keysym in ("Return", "KP_Enter"):
            sell.add_to_cart()

    # ---- data operations ----
    def record_sale(self, items, discount, paid, note):
        sale = {"id": self.store.next_id(self.store.sales),
                "time": datetime.now().strftime(TIME_FMT),
                "items": [dict(i) for i in items],
                "discount": round(discount, 2), "paid": round(paid, 2), "note": note}
        self.store.sales.append(sale)
        self.store.save()
        self.update_header()
        return sale

    def compute(self, period):
        sales = [s for s in self.store.sales if in_period(s["time"], period)]
        expenses = [e for e in self.store.expenses if in_period(e["time"], period)]
        revenue = sum(sale_total(s) for s in sales)
        cost = sum(sale_cost(s) for s in sales)
        spent = sum(e["amount"] for e in expenses)

        per_fruit = {}
        for s in sales:
            subtotal, total = sale_subtotal(s), sale_total(s)
            factor = total / subtotal if subtotal else 0  # share the discount fairly
            for it in s["items"]:
                d = per_fruit.setdefault(it["fruit"], {"fruit": it["fruit"],
                                                       "emoji": it.get("emoji", ""),
                                                       "kg": 0.0, "rev": 0.0, "cost": 0.0})
                d["kg"] += it["kg"]
                d["rev"] += it["kg"] * it["sell"] * factor
                d["cost"] += it["kg"] * it["cost"]
        fruits = sorted(per_fruit.values(), key=lambda d: d["rev"], reverse=True)
        for d in fruits:
            d["profit"] = d["rev"] - d["cost"]
        return {
            "revenue": revenue, "cost": cost, "gross": revenue - cost,
            "expenses": spent, "net": revenue - cost - spent,
            "kg": sum(sale_kg(s) for s in sales), "count": len(sales),
            "avg": revenue / len(sales) if sales else 0.0,
            "best": fruits[0] if fruits else None, "fruits": fruits,
        }


if __name__ == "__main__":
    App().mainloop()
