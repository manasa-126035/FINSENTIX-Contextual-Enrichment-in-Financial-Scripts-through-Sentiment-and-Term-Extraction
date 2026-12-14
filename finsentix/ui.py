"""Tkinter interface for FinSentix analysis and account workflows."""

from __future__ import annotations

import csv
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from finsentix.analysis import analyze_dataset, analyze_text, export_results, summarize_results
from finsentix.store import AccountStore


_BACKGROUND = "#f3f6fb"
_NAVY = "#14243a"
_BLUE = "#2457c5"
_MUTED = "#65738a"


class FinSentixApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("FinSentix | Financial Text Intelligence")
        self.root.geometry("1180x790")
        self.root.minsize(980, 680)
        self.root.configure(bg=_BACKGROUND)
        self.store = AccountStore()
        self._content: tk.Widget | None = None
        self._configure_style()
        self.show_login()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=_BACKGROUND)
        style.configure("Card.TFrame", background="white")
        style.configure("TLabel", background=_BACKGROUND, foreground=_NAVY, font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 24), foreground=_NAVY)
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), foreground=_MUTED)
        style.configure("CardTitle.TLabel", background="white", font=("Segoe UI Semibold", 12))
        style.configure("TButton", font=("Segoe UI Semibold", 10), padding=(12, 8))
        style.configure("Primary.TButton", background=_BLUE, foreground="white")
        style.map("Primary.TButton", background=[("active", "#1947a8")])
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 9))
        style.configure("TNotebook", background=_BACKGROUND, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(16, 10), font=("Segoe UI Semibold", 9))

    def _replace_content(self, frame: tk.Widget) -> None:
        if self._content is not None:
            self._content.destroy()
        self._content = frame
        frame.pack(fill="both", expand=True)

    def show_login(self) -> None:
        page = LoginPage(self, self.root)
        self._replace_content(page)

    def show_main(self, user: dict[str, Any]) -> None:
        page = MainPage(self, self.root, user)
        self._replace_content(page)

    def run(self) -> None:
        self.root.mainloop()


class LoginPage(ttk.Frame):
    def __init__(self, app: FinSentixApp, master: tk.Misc) -> None:
        super().__init__(master, padding=36)
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        card = ttk.Frame(self, style="Card.TFrame", padding=34)
        card.grid(row=0, column=0, sticky="n")
        card.columnconfigure(0, weight=1)

        ttk.Label(card, text="FinSentix", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            card,
            text="Contextual enrichment for financial news",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 22))

        fields = (
            ("Username", "username"),
            ("Email (registration)", "email"),
            ("Address (registration)", "address"),
            ("Password", "password"),
        )
        self.entries: dict[str, ttk.Entry] = {}
        for row, (label, key) in enumerate(fields, start=2):
            ttk.Label(card, text=label, style="CardTitle.TLabel").grid(
                row=row * 2, column=0, sticky="w", pady=(8, 4)
            )
            entry = ttk.Entry(card, width=42, show="*" if key == "password" else "")
            entry.grid(row=row * 2 + 1, column=0, sticky="ew")
            self.entries[key] = entry

        buttons = ttk.Frame(card, style="Card.TFrame")
        buttons.grid(row=12, column=0, sticky="ew", pady=(22, 12))
        ttk.Button(buttons, text="Sign in", style="Primary.TButton", command=self._sign_in).pack(
            side="left"
        )
        ttk.Button(buttons, text="Create account", command=self._register).pack(
            side="left", padx=(10, 0)
        )
        ttk.Label(
            card,
            text="The first account becomes the local administrator. New accounts can sign in immediately.",
            style="Subtitle.TLabel",
            wraplength=410,
        ).grid(row=13, column=0, sticky="w", pady=(2, 0))
        self.entries["username"].focus_set()
        self.entries["username"].bind("<Return>", lambda _event: self._sign_in())
        self.entries["password"].bind("<Return>", lambda _event: self._sign_in())

    def _sign_in(self) -> None:
        try:
            user = self.app.store.authenticate(
                self.entries["username"].get(), self.entries["password"].get()
            )
        except ValueError as error:
            messagebox.showerror("Sign in failed", str(error), parent=self)
            return
        self.app.show_main(user)

    def _register(self) -> None:
        try:
            user = self.app.store.create_user(
                self.entries["username"].get(),
                self.entries["email"].get(),
                self.entries["address"].get(),
                self.entries["password"].get(),
            )
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Registration failed", str(error), parent=self)
            return
        if user["role"] == "admin":
            messagebox.showinfo(
                "Administrator account created",
                "Your account is the local administrator. You are now signed in.",
                parent=self,
            )
            self.app.show_main(user)
        else:
            messagebox.showinfo(
                "Account created",
                "Your account is active. You can now sign in.",
                parent=self,
            )


class MainPage(ttk.Frame):
    def __init__(self, app: FinSentixApp, master: tk.Misc, user: dict[str, Any]) -> None:
        super().__init__(master, padding=(28, 22))
        self.app = app
        self.user = user
        self.dataset_results: list[dict[str, Any]] = []
        self.dataset_path: Path | None = None
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Financial text intelligence", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            header,
            text=f"Signed in as {user['username']} · {user['role'].title()}",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))
        ttk.Button(header, text="Sign out", command=app.show_login).grid(
            row=0, column=1, rowspan=2, sticky="e"
        )

        self.tabs = ttk.Notebook(self)
        self.tabs.grid(row=1, column=0, sticky="nsew")
        self._build_analyzer_tab()
        self._build_dataset_tab()
        self._build_profile_tab()
        if user["role"] == "admin":
            self._build_users_tab()

    def _build_analyzer_tab(self) -> None:
        page = ttk.Frame(self.tabs, padding=18)
        page.columnconfigure(0, weight=1)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(1, weight=1)
        self.tabs.add(page, text="Analyze text")

        ttk.Label(page, text="Financial news or script", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8)
        )
        ttk.Label(page, text="Analysis result", style="CardTitle.TLabel").grid(
            row=0, column=1, sticky="w", padx=(18, 0), pady=(0, 8)
        )

        input_card = ttk.Frame(page, style="Card.TFrame", padding=14)
        input_card.grid(row=1, column=0, sticky="nsew")
        input_card.rowconfigure(0, weight=1)
        input_card.columnconfigure(0, weight=1)
        self.input_text = tk.Text(
            input_card,
            wrap="word",
            font=("Segoe UI", 11),
            relief="flat",
            padx=10,
            pady=10,
            height=15,
        )
        self.input_text.grid(row=0, column=0, sticky="nsew")
        input_scroll = ttk.Scrollbar(input_card, orient="vertical", command=self.input_text.yview)
        input_scroll.grid(row=0, column=1, sticky="ns")
        self.input_text.configure(yscrollcommand=input_scroll.set)
        input_actions = ttk.Frame(input_card, style="Card.TFrame")
        input_actions.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        ttk.Button(
            input_actions, text="Analyze text", style="Primary.TButton", command=self._analyze
        ).pack(side="left")
        ttk.Button(input_actions, text="Clear", command=self._clear_analysis).pack(
            side="left", padx=(8, 0)
        )

        result_card = ttk.Frame(page, style="Card.TFrame", padding=16)
        result_card.grid(row=1, column=1, sticky="nsew", padx=(18, 0))
        result_card.rowconfigure(2, weight=1)
        result_card.columnconfigure(0, weight=1)
        self.sentiment_label = ttk.Label(
            result_card, text="No analysis yet", style="CardTitle.TLabel", font=("Segoe UI Semibold", 20)
        )
        self.sentiment_label.grid(row=0, column=0, sticky="w")
        self.score_label = ttk.Label(
            result_card, text="Sentiment score: — · Heuristic confidence: —", style="Subtitle.TLabel"
        )
        self.score_label.grid(row=1, column=0, sticky="w", pady=(3, 12))
        self.detail_tree = ttk.Treeview(
            result_card, columns=("item", "details"), show="headings", height=12
        )
        self.detail_tree.heading("item", text="Extracted item")
        self.detail_tree.heading("details", text="Details")
        self.detail_tree.column("item", width=170)
        self.detail_tree.column("details", width=250)
        self.detail_tree.grid(row=2, column=0, sticky="nsew")
        detail_scroll = ttk.Scrollbar(
            result_card, orient="vertical", command=self.detail_tree.yview
        )
        detail_scroll.grid(row=2, column=1, sticky="ns")
        self.detail_tree.configure(yscrollcommand=detail_scroll.set)
        ttk.Label(
            page,
            text="Sentiment and organization recognition use transparent local heuristics; results are not financial advice.",
            style="Subtitle.TLabel",
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(12, 0))

    def _analyze(self) -> None:
        try:
            result = analyze_text(self.input_text.get("1.0", "end-1c"))
        except ValueError as error:
            messagebox.showerror("Nothing to analyze", str(error), parent=self)
            return

        colors = {"Positive": "#147d54", "Neutral": "#6b7280", "Negative": "#c43d4d"}
        self.sentiment_label.configure(
            text=result["sentiment"], foreground=colors[result["sentiment"]]
        )
        self.score_label.configure(
            text=f"Sentiment score: {result['sentiment_score']:+.2f} · "
            f"Heuristic confidence: {result['confidence']:.0%}"
        )
        for item in self.detail_tree.get_children():
            self.detail_tree.delete(item)
        for value in result["numbers"]:
            self.detail_tree.insert("", "end", values=(value["value"], value["type"].title()))
        for organization in result["organizations"]:
            self.detail_tree.insert("", "end", values=(organization, "Organization candidate"))
        for term in result["terms"]:
            self.detail_tree.insert(
                "", "end", values=(term["term"], f"Financial term · count {term['count']}")
            )
        if not self.detail_tree.get_children():
            self.detail_tree.insert("", "end", values=("No matches", "No numeric values, organizations, or terms found"))

    def _clear_analysis(self) -> None:
        self.input_text.delete("1.0", "end")
        self.sentiment_label.configure(text="No analysis yet", foreground=_NAVY)
        self.score_label.configure(text="Sentiment score: — · Heuristic confidence: —")
        for item in self.detail_tree.get_children():
            self.detail_tree.delete(item)

    def _build_dataset_tab(self) -> None:
        page = ttk.Frame(self.tabs, padding=18)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)
        self.tabs.add(page, text="Analyze dataset")

        toolbar = ttk.Frame(page)
        toolbar.grid(row=0, column=0, sticky="ew")
        ttk.Button(
            toolbar, text="Import news dataset", style="Primary.TButton", command=self._load_dataset
        ).pack(side="left")
        self.export_button = ttk.Button(
            toolbar, text="Export results", command=self._export_dataset, state="disabled"
        )
        self.export_button.pack(side="left", padx=(8, 0))
        self.dataset_status = ttk.Label(page, text="Import a CSV or delimited text file to begin.", style="Subtitle.TLabel")
        self.dataset_status.grid(row=1, column=0, sticky="w", pady=(12, 10))

        table_frame = ttk.Frame(page)
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.dataset_tree = ttk.Treeview(
            table_frame,
            columns=("sentiment", "confidence", "numbers", "organizations", "actual", "preview"),
            show="headings",
        )
        headings = {
            "sentiment": ("Sentiment", 100),
            "confidence": ("Confidence", 95),
            "numbers": ("Numbers", 120),
            "organizations": ("Organizations", 150),
            "actual": ("Source label", 100),
            "preview": ("Financial text", 440),
        }
        for column, (heading, width) in headings.items():
            self.dataset_tree.heading(column, text=heading)
            self.dataset_tree.column(column, width=width, anchor="w")
        self.dataset_tree.grid(row=0, column=0, sticky="nsew")
        dataset_scroll = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.dataset_tree.yview
        )
        dataset_scroll.grid(row=0, column=1, sticky="ns")
        self.dataset_tree.configure(yscrollcommand=dataset_scroll.set)
        self.dataset_tree.bind("<<TreeviewSelect>>", self._show_selected_news)

        self.selected_news = tk.Text(page, height=4, wrap="word", font=("Segoe UI", 9), relief="flat")
        self.selected_news.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        self.selected_news.configure(state="disabled")

    def _load_dataset(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self,
            title="Select financial news dataset",
            initialdir=Path(__file__).resolve().parent.parent / "dataset",
            filetypes=(("Delimited text", "*.csv *.txt *.tsv"), ("All files", "*.*")),
        )
        if not selected:
            return
        try:
            results = analyze_dataset(selected)
        except (OSError, UnicodeError, ValueError, csv.Error) as error:
            messagebox.showerror("Dataset import failed", str(error), parent=self)
            return

        self.dataset_path = Path(selected)
        self.dataset_results = results
        for item in self.dataset_tree.get_children():
            self.dataset_tree.delete(item)
        for index, result in enumerate(results):
            numbers = ", ".join(item["value"] for item in result["numbers"]) or "—"
            organizations = ", ".join(result["organizations"]) or "—"
            preview = " ".join(result["text"].split())
            self.dataset_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    result["sentiment"],
                    f"{result['confidence']:.0%}",
                    numbers,
                    organizations,
                    result["actual_sentiment"] or "—",
                    preview[:180],
                ),
            )
        summary = summarize_results(results)
        counts = summary["sentiment_counts"]
        accuracy = (
            f" · labeled-row accuracy {summary['accuracy']:.0%} ({summary['labeled_rows']} rows)"
            if summary["accuracy"] is not None
            else ""
        )
        self.dataset_status.configure(
            text=f"{Path(selected).name} · {summary['total']} rows · "
            f"Positive {counts['Positive']} · Neutral {counts['Neutral']} · "
            f"Negative {counts['Negative']}{accuracy}"
        )
        self.export_button.configure(state="normal")

    def _show_selected_news(self, _event: tk.Event) -> None:
        selection = self.dataset_tree.selection()
        if not selection:
            return
        index = int(selection[0])
        self.selected_news.configure(state="normal")
        self.selected_news.delete("1.0", "end")
        self.selected_news.insert("1.0", self.dataset_results[index]["text"])
        self.selected_news.configure(state="disabled")

    def _export_dataset(self) -> None:
        if not self.dataset_results:
            return
        default_name = (
            f"{self.dataset_path.stem}_finsentix_results.csv"
            if self.dataset_path
            else "finsentix_results.csv"
        )
        destination = filedialog.asksaveasfilename(
            parent=self,
            title="Export analysis results",
            initialfile=default_name,
            defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"),),
        )
        if not destination:
            return
        try:
            export_results(destination, self.dataset_results)
        except OSError as error:
            messagebox.showerror("Export failed", str(error), parent=self)
            return
        messagebox.showinfo("Export complete", f"Results saved to:\n{destination}", parent=self)

    def _build_profile_tab(self) -> None:
        page = ttk.Frame(self.tabs, padding=22)
        page.columnconfigure(0, weight=1)
        self.tabs.add(page, text="Profile")
        profile = ttk.Frame(page, style="Card.TFrame", padding=22)
        profile.grid(row=0, column=0, sticky="nw")
        for row, (label, value) in enumerate(
            (
                ("Username", self.user["username"]),
                ("Email", self.user["email"]),
                ("Address", self.user["address"] or "Not provided"),
                ("Account type", self.user["role"].title()),
                ("Account status", "Active"),
            )
        ):
            ttk.Label(profile, text=label, style="Subtitle.TLabel").grid(
                row=row, column=0, sticky="w", padx=(0, 28), pady=7
            )
            ttk.Label(profile, text=value, style="CardTitle.TLabel").grid(
                row=row, column=1, sticky="w", pady=7
            )
        ttk.Label(
            page,
            text="FinSentix supports financial text analysis only. It does not predict future prices, place trades, or provide investment advice.",
            style="Subtitle.TLabel",
            wraplength=850,
        ).grid(row=1, column=0, sticky="w", pady=(20, 0))

    def _build_users_tab(self) -> None:
        page = ttk.Frame(self.tabs, padding=18)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)
        self.tabs.add(page, text="Manage users")
        toolbar = ttk.Frame(page)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ttk.Button(toolbar, text="Refresh", command=self._refresh_users).pack(side="left")
        ttk.Label(
            page,
            text="All accounts are active immediately. Passwords are hashed and cannot be viewed.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(0, 12))
        table_frame = ttk.Frame(page)
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.users_tree = ttk.Treeview(
            table_frame,
            columns=("username", "email", "address", "role", "status", "created"),
            show="headings",
        )
        columns = (
            ("username", "Username", 130),
            ("email", "Email", 220),
            ("address", "Address", 200),
            ("role", "Role", 90),
            ("status", "Account status", 120),
            ("created", "Created", 170),
        )
        for column, heading, width in columns:
            self.users_tree.heading(column, text=heading)
            self.users_tree.column(column, width=width, anchor="w")
        self.users_tree.grid(row=0, column=0, sticky="nsew")
        users_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.users_tree.yview)
        users_scroll.grid(row=0, column=1, sticky="ns")
        self.users_tree.configure(yscrollcommand=users_scroll.set)
        self._refresh_users()

    def _refresh_users(self) -> None:
        try:
            users = self.app.store.list_users()
        except sqlite3.Error as error:
            messagebox.showerror("Unable to load users", str(error), parent=self)
            return
        for item in self.users_tree.get_children():
            self.users_tree.delete(item)
        for user in users:
            self.users_tree.insert(
                "",
                "end",
                iid=user["username"],
                values=(
                    user["username"],
                    user["email"],
                    user["address"] or "—",
                    user["role"].title(),
                    "Active" if user["authorized"] else "Inactive",
                    user["created_at"],
                ),
            )
