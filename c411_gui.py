"""
c411_gui.py
-----------
Interface graphique Tkinter pour le scanner/validateur C411.
Requiert : Python 3.10+ (tkinter inclus dans la stdlib)

Usage :
    python c411_gui.py
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import json
import os
import sys
from pathlib import Path

# Import du moteur de scan (même dossier)
sys.path.insert(0, str(Path(__file__).parent))
from c411_scanner import scan_directory, validate_filename, ValidationResult

# ── Palette & constantes ────────────────────────────────────────────────────
BG          = "#0f1117"
BG2         = "#181b24"
BG3         = "#1e2130"
ACCENT      = "#4f8ef7"
ACCENT2     = "#7c5fe6"
SUCCESS     = "#3dd68c"
WARNING     = "#f5a623"
ERROR       = "#f75f5f"
TEXT        = "#e8eaf0"
TEXT_MUTED  = "#6b7280"
BORDER      = "#2a2d3a"
FONT_MONO   = ("Consolas", 10)
FONT_UI     = ("Segoe UI", 10)
FONT_TITLE  = ("Segoe UI Semibold", 11)
FONT_SMALL  = ("Segoe UI", 9)


# ── Helpers visuels ─────────────────────────────────────────────────────────

def rounded_frame(parent, **kwargs):
    """Frame avec fond coloré (simulation coins arrondis)."""
    defaults = dict(bg=BG2, relief="flat", bd=0)
    defaults.update(kwargs)
    return tk.Frame(parent, **defaults)


class Tooltip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)

    def _show(self, _):
        x, y, _, _ = self.widget.bbox("insert") if hasattr(self.widget, 'bbox') else (0, 0, 0, 0)
        x += self.widget.winfo_rootx() + 20
        y += self.widget.winfo_rooty() + 20
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        lbl = tk.Label(self.tip, text=self.text, bg="#2a2d3a", fg=TEXT,
                       font=FONT_SMALL, padx=8, pady=4, relief="flat")
        lbl.pack()

    def _hide(self, _):
        if self.tip:
            self.tip.destroy()
            self.tip = None


# ── Application principale ──────────────────────────────────────────────────

class C411App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("C411 — Validateur de nommage")
        self.geometry("1100x720")
        self.minsize(800, 560)
        self.configure(bg=BG)
        self.results: list[ValidationResult] = []
        self._build_ui()
        self._apply_styles()

    # ── Construction UI ─────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Header ──────────────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=BG, pady=0)
        hdr.pack(fill="x", padx=20, pady=(16, 0))

        tk.Label(hdr, text="C411", font=("Segoe UI Black", 22),
                 fg=ACCENT, bg=BG).pack(side="left")
        tk.Label(hdr, text=" — Validateur de nommage Films & Vidéos",
                 font=("Segoe UI", 13), fg=TEXT_MUTED, bg=BG).pack(side="left", pady=4)

        # version badge
        tk.Label(hdr, text="v1.0", font=FONT_SMALL, fg=BG,
                 bg=ACCENT2, padx=6, pady=2).pack(side="right", padx=4)

        sep = tk.Frame(self, bg=BORDER, height=1)
        sep.pack(fill="x", padx=20, pady=(10, 0))

        # ── Barre de sélection ───────────────────────────────────────────────
        toolbar = rounded_frame(self, bg=BG2, padx=12, pady=10)
        toolbar.pack(fill="x", padx=20, pady=12)

        tk.Label(toolbar, text="Chemin :", font=FONT_UI,
                 fg=TEXT_MUTED, bg=BG2).pack(side="left")

        self.path_var = tk.StringVar()
        path_entry = tk.Entry(toolbar, textvariable=self.path_var, width=55,
                              bg=BG3, fg=TEXT, insertbackground=ACCENT,
                              relief="flat", font=FONT_MONO,
                              highlightthickness=1,
                              highlightcolor=ACCENT,
                              highlightbackground=BORDER)
        path_entry.pack(side="left", padx=(6, 4), ipady=5)

        self._btn(toolbar, "📂 Dossier", self._pick_folder).pack(side="left", padx=2)
        self._btn(toolbar, "🎬 Fichier",  self._pick_file).pack(side="left", padx=2)

        tk.Frame(toolbar, bg=BG2, width=12).pack(side="left")

        self.recursive_var = tk.BooleanVar(value=True)
        chk = tk.Checkbutton(toolbar, text="Récursif",
                             variable=self.recursive_var,
                             bg=BG2, fg=TEXT_MUTED, activebackground=BG2,
                             activeforeground=TEXT, selectcolor=BG3,
                             font=FONT_SMALL)
        chk.pack(side="left", padx=4)

        self.scan_btn = self._btn(toolbar, "▶  Scanner",
                                  self._start_scan, accent=True)
        self.scan_btn.pack(side="left", padx=(8, 2))

        self._btn(toolbar, "💾 Export JSON", self._export_json).pack(side="left", padx=2)

        # ── Stats bar ───────────────────────────────────────────────────────
        stats = rounded_frame(self, bg=BG2, padx=14, pady=6)
        stats.pack(fill="x", padx=20, pady=(0, 8))

        self.lbl_total   = self._stat_label(stats, "Fichiers", "—")
        self._sep_v(stats)
        self.lbl_valid   = self._stat_label(stats, "✓ Valides",   "—", SUCCESS)
        self._sep_v(stats)
        self.lbl_invalid = self._stat_label(stats, "✗ Erreurs",   "—", ERROR)
        self._sep_v(stats)
        self.lbl_warn    = self._stat_label(stats, "⚡ Avertiss.", "—", WARNING)

        self.progress = ttk.Progressbar(stats, mode="indeterminate",
                                        length=120, style="Accent.Horizontal.TProgressbar")
        self.progress.pack(side="right", padx=8)

        # ── Zone principale : liste + détails ────────────────────────────────
        paned = tk.PanedWindow(self, orient="horizontal",
                               bg=BG, sashwidth=6, sashrelief="flat",
                               sashpad=2)
        paned.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        # -- Panneau gauche : liste fichiers --
        left = rounded_frame(paned, bg=BG2)
        paned.add(left, minsize=300, width=480)

        lbl_files = tk.Label(left, text="FICHIERS SCANNÉS",
                             font=("Segoe UI Semibold", 9), fg=TEXT_MUTED, bg=BG2)
        lbl_files.pack(anchor="w", padx=10, pady=(8, 2))

        # filtre
        filter_frame = tk.Frame(left, bg=BG2)
        filter_frame.pack(fill="x", padx=10, pady=(0, 4))
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", self._apply_filter)
        filter_entry = tk.Entry(filter_frame, textvariable=self.filter_var,
                                bg=BG3, fg=TEXT, insertbackground=ACCENT,
                                relief="flat", font=FONT_SMALL,
                                highlightthickness=1,
                                highlightcolor=ACCENT,
                                highlightbackground=BORDER)
        filter_entry.pack(side="left", fill="x", expand=True, ipady=4)
        tk.Label(filter_frame, text="🔍", bg=BG2, fg=TEXT_MUTED,
                 font=FONT_SMALL).pack(side="left", padx=4)

        # treeview
        cols = ("status", "filename", "issues")
        self.tree = ttk.Treeview(left, columns=cols, show="headings",
                                 selectmode="browse", style="C411.Treeview")
        self.tree.heading("status",   text="")
        self.tree.heading("filename", text="Nom du fichier")
        self.tree.heading("issues",   text="Problèmes")
        self.tree.column("status",   width=28,  minwidth=28,  stretch=False, anchor="center")
        self.tree.column("filename", width=290, minwidth=120)
        self.tree.column("issues",   width=60,  minwidth=50,  anchor="center")

        vsb = ttk.Scrollbar(left, orient="vertical",   command=self.tree.yview)
        hsb = ttk.Scrollbar(left, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y", pady=(0, 16))
        self.tree.pack(fill="both", expand=True, padx=(10, 0), pady=(0, 0))
        hsb.pack(fill="x", padx=(10, 16), pady=(0, 8))

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.tag_configure("valid",   foreground=SUCCESS)
        self.tree.tag_configure("invalid", foreground=ERROR)
        self.tree.tag_configure("warning", foreground=WARNING)

        # -- Panneau droit : détails --
        right = rounded_frame(paned, bg=BG2)
        paned.add(right, minsize=260)

        tk.Label(right, text="DÉTAILS DE LA RELEASE",
                 font=("Segoe UI Semibold", 9), fg=TEXT_MUTED, bg=BG2
                 ).pack(anchor="w", padx=10, pady=(8, 4))

        # Nom de fichier sélectionné
        self.detail_name = tk.Label(right, text="Sélectionnez un fichier",
                                    font=FONT_TITLE, fg=TEXT, bg=BG2,
                                    wraplength=360, justify="left")
        self.detail_name.pack(anchor="w", padx=12, pady=(0, 8))

        # Composants parsés
        self.fields_frame = tk.Frame(right, bg=BG2)
        self.fields_frame.pack(fill="x", padx=12)

        self._field_labels = {}
        field_defs = [
            ("Titre",         "title"),
            ("Année",         "year"),
            ("Type",          "subtype"),
            ("Langue(s)",     "languages"),
            ("Résolution",    "resolution"),
            ("Source",        "source"),
            ("HDR",           "hdr_flags"),
            ("Audio",         "audio_codec"),
            ("Canaux",        "audio_channels"),
            ("Vidéo",         "video_codec"),
            ("Team",          "team"),
            ("Flags",         "special_flags"),
        ]
        for i, (label, key) in enumerate(field_defs):
            row = tk.Frame(self.fields_frame, bg=BG2)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=f"{label}", width=11, anchor="e",
                     font=FONT_SMALL, fg=TEXT_MUTED, bg=BG2).pack(side="left")
            val = tk.Label(row, text="—", anchor="w",
                           font=FONT_MONO, fg=TEXT, bg=BG3,
                           padx=6, pady=2, relief="flat")
            val.pack(side="left", fill="x", expand=True, padx=(4, 0))
            self._field_labels[key] = val

        sep2 = tk.Frame(right, bg=BORDER, height=1)
        sep2.pack(fill="x", padx=12, pady=10)

        # Erreurs / Avertissements
        tk.Label(right, text="MESSAGES", font=("Segoe UI Semibold", 9),
                 fg=TEXT_MUTED, bg=BG2).pack(anchor="w", padx=12)

        msg_frame = tk.Frame(right, bg=BG2)
        msg_frame.pack(fill="both", expand=True, padx=12, pady=(4, 4))

        self.msg_text = tk.Text(msg_frame, bg=BG3, fg=TEXT,
                                font=FONT_SMALL, relief="flat",
                                wrap="word", state="disabled",
                                highlightthickness=0,
                                padx=8, pady=6)
        msg_vsb = ttk.Scrollbar(msg_frame, orient="vertical",
                                command=self.msg_text.yview)
        self.msg_text.configure(yscrollcommand=msg_vsb.set)
        msg_vsb.pack(side="right", fill="y")
        self.msg_text.pack(fill="both", expand=True)

        self.msg_text.tag_config("error",   foreground=ERROR)
        self.msg_text.tag_config("warning", foreground=WARNING)
        self.msg_text.tag_config("success", foreground=SUCCESS)
        self.msg_text.tag_config("suggest", foreground=ACCENT)
        self.msg_text.tag_config("label",   foreground=TEXT_MUTED)

        # Suggestion de nom
        sep3 = tk.Frame(right, bg=BORDER, height=1)
        sep3.pack(fill="x", padx=12, pady=(0, 6))

        suggest_frame = tk.Frame(right, bg=BG2)
        suggest_frame.pack(fill="x", padx=12, pady=(0, 10))

        tk.Label(suggest_frame, text="Suggestion :", font=FONT_SMALL,
                 fg=TEXT_MUTED, bg=BG2).pack(anchor="w")

        self.suggest_var = tk.StringVar(value="—")
        suggest_entry = tk.Entry(suggest_frame, textvariable=self.suggest_var,
                                 state="readonly", font=FONT_MONO,
                                 readonlybackground=BG3, fg=ACCENT,
                                 relief="flat", highlightthickness=1,
                                 highlightbackground=BORDER)
        suggest_entry.pack(fill="x", ipady=4, pady=(2, 4))

        self._btn(suggest_frame, "📋 Copier",
                  self._copy_suggestion, small=True).pack(anchor="e")

        # ── Status bar ───────────────────────────────────────────────────────
        status_bar = tk.Frame(self, bg=BG3, height=24)
        status_bar.pack(fill="x", side="bottom")
        status_bar.pack_propagate(False)

        self.status_var = tk.StringVar(value="Prêt.")
        tk.Label(status_bar, textvariable=self.status_var,
                 font=FONT_SMALL, fg=TEXT_MUTED, bg=BG3,
                 anchor="w").pack(side="left", padx=10)

    # ── Styles ttk ──────────────────────────────────────────────────────────

    def _apply_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("C411.Treeview",
                        background=BG3, foreground=TEXT,
                        fieldbackground=BG3, borderwidth=0,
                        rowheight=26, font=FONT_SMALL)
        style.configure("C411.Treeview.Heading",
                        background=BG2, foreground=TEXT_MUTED,
                        font=("Segoe UI Semibold", 9), relief="flat",
                        borderwidth=0)
        style.map("C411.Treeview",
                  background=[("selected", BG)],
                  foreground=[("selected", ACCENT)])

        style.configure("Accent.Horizontal.TProgressbar",
                        troughcolor=BG3, background=ACCENT,
                        borderwidth=0, thickness=4)

        style.configure("TScrollbar",
                        background=BG3, troughcolor=BG2,
                        borderwidth=0, arrowsize=12)
        style.map("TScrollbar", background=[("active", BORDER)])

    # ── Widgets helpers ─────────────────────────────────────────────────────

    def _btn(self, parent, text, command, accent=False, small=False):
        bg_c = ACCENT if accent else BG3
        fg_c = "#fff" if accent else TEXT_MUTED
        font = FONT_SMALL if small else FONT_UI
        btn = tk.Button(parent, text=text, command=command,
                        bg=bg_c, fg=fg_c, activebackground=ACCENT2,
                        activeforeground="#fff", relief="flat",
                        font=font, cursor="hand2",
                        padx=10 if not small else 6,
                        pady=4 if not small else 2,
                        bd=0)
        btn.bind("<Enter>", lambda e, b=btn, a=accent:
                 b.configure(bg=ACCENT2 if a else BORDER))
        btn.bind("<Leave>", lambda e, b=btn, a=accent:
                 b.configure(bg=ACCENT if a else BG3))
        return btn

    def _stat_label(self, parent, title, value, color=TEXT):
        frame = tk.Frame(parent, bg=BG2)
        frame.pack(side="left", padx=16, pady=2)
        tk.Label(frame, text=title, font=FONT_SMALL,
                 fg=TEXT_MUTED, bg=BG2).pack()
        lbl = tk.Label(frame, text=value, font=("Segoe UI Semibold", 16),
                       fg=color, bg=BG2)
        lbl.pack()
        return lbl

    def _sep_v(self, parent):
        tk.Frame(parent, bg=BORDER, width=1).pack(side="left",
                                                   fill="y", padx=4, pady=4)

    # ── Sélection de chemin ─────────────────────────────────────────────────

    def _pick_folder(self):
        path = filedialog.askdirectory(title="Choisir un dossier de films")
        if path:
            self.path_var.set(path)

    def _pick_file(self):
        path = filedialog.askopenfilename(
            title="Choisir un fichier vidéo",
            filetypes=[("Fichiers vidéo",
                        "*.mkv *.mp4 *.avi *.ts *.m2ts *.mov *.iso"),
                       ("Tous les fichiers", "*.*")]
        )
        if path:
            self.path_var.set(path)

    # ── Scan ────────────────────────────────────────────────────────────────

    def _start_scan(self):
        path = self.path_var.get().strip()
        if not path:
            messagebox.showwarning("Chemin manquant",
                                   "Veuillez sélectionner un dossier ou un fichier.")
            return

        self.results = []
        self._clear_tree()
        self._clear_detail()
        self.scan_btn.configure(state="disabled")
        self.progress.start(12)
        self.status_var.set("Scan en cours…")

        recursive = self.recursive_var.get()
        threading.Thread(target=self._run_scan,
                         args=(path, recursive), daemon=True).start()

    def _run_scan(self, path: str, recursive: bool):
        try:
            p = Path(path)
            if p.is_file():
                results = [validate_filename(str(p))]
            else:
                results = scan_directory(path, recursive=recursive)
        except Exception as exc:
            self.after(0, self._scan_error, str(exc))
            return
        self.after(0, self._scan_done, results)

    def _scan_done(self, results: list[ValidationResult]):
        self.results = results
        self.progress.stop()
        self.scan_btn.configure(state="normal")

        total   = len(results)
        valid   = sum(1 for r in results if r.is_valid)
        invalid = total - valid
        warns   = sum(1 for r in results if r.warnings and r.is_valid)

        self.lbl_total.configure(text=str(total))
        self.lbl_valid.configure(text=str(valid))
        self.lbl_invalid.configure(text=str(invalid))
        self.lbl_warn.configure(text=str(warns))

        self._populate_tree(results)
        self.status_var.set(
            f"Scan terminé — {total} fichier(s), "
            f"{valid} valide(s), {invalid} erreur(s)."
        )

    def _scan_error(self, msg: str):
        self.progress.stop()
        self.scan_btn.configure(state="normal")
        self.status_var.set(f"Erreur : {msg}")
        messagebox.showerror("Erreur de scan", msg)

    # ── Treeview ────────────────────────────────────────────────────────────

    def _clear_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def _populate_tree(self, results: list[ValidationResult]):
        self._clear_tree()
        filter_text = self.filter_var.get().lower()
        for r in results:
            if filter_text and filter_text not in r.filename.lower():
                continue
            issues = len(r.errors) + len(r.warnings)
            if not r.is_valid:
                icon, tag = "✗", "invalid"
            elif r.warnings:
                icon, tag = "⚡", "warning"
            else:
                icon, tag = "✓", "valid"

            self.tree.insert("", "end",
                             iid=r.filepath,
                             values=(icon, r.filename, issues if issues else ""),
                             tags=(tag,))

    def _apply_filter(self, *_):
        self._populate_tree(self.results)

    # ── Détail ──────────────────────────────────────────────────────────────

    def _on_select(self, _):
        sel = self.tree.selection()
        if not sel:
            return
        filepath = sel[0]
        result = next((r for r in self.results if r.filepath == filepath), None)
        if result:
            self._show_detail(result)

    def _show_detail(self, r: ValidationResult):
        # Nom
        self.detail_name.configure(text=r.filename)

        # Composants parsés
        p = r.parsed
        def fmt(val):
            if val is None or val == "" or val == []:
                return "—"
            if isinstance(val, list):
                return ", ".join(str(v) for v in val) if val else "—"
            return str(val)

        if p:
            self._field_labels["title"].configure(text=fmt(p.title))
            self._field_labels["year"].configure(text=fmt(p.year))
            self._field_labels["subtype"].configure(text=fmt(p.subtype))
            self._field_labels["languages"].configure(text=fmt(p.languages))
            self._field_labels["resolution"].configure(text=fmt(p.resolution))
            self._field_labels["source"].configure(text=fmt(p.source))
            self._field_labels["hdr_flags"].configure(text=fmt(p.hdr_flags))
            self._field_labels["audio_codec"].configure(text=fmt(p.audio_codec))
            self._field_labels["audio_channels"].configure(text=fmt(p.audio_channels))
            self._field_labels["video_codec"].configure(text=fmt(p.video_codec))
            self._field_labels["team"].configure(text=fmt(p.team))
            self._field_labels["special_flags"].configure(text=fmt(p.special_flags))

        # Messages
        self.msg_text.configure(state="normal")
        self.msg_text.delete("1.0", "end")

        if r.is_valid and not r.warnings:
            self.msg_text.insert("end", "✓  Nommage conforme aux règles C411.\n", "success")
        else:
            if r.errors:
                self.msg_text.insert("end", "ERREURS\n", "label")
                for e in r.errors:
                    self.msg_text.insert("end", f"  ✗  {e}\n", "error")
                self.msg_text.insert("end", "\n")
            if r.warnings:
                self.msg_text.insert("end", "AVERTISSEMENTS\n", "label")
                for w in r.warnings:
                    self.msg_text.insert("end", f"  ⚡  {w}\n", "warning")

        self.msg_text.configure(state="disabled")

        # Suggestion
        self.suggest_var.set(r.suggested_name or "—")

    def _clear_detail(self):
        self.detail_name.configure(text="Sélectionnez un fichier")
        for lbl in self._field_labels.values():
            lbl.configure(text="—")
        self.msg_text.configure(state="normal")
        self.msg_text.delete("1.0", "end")
        self.msg_text.configure(state="disabled")
        self.suggest_var.set("—")

    # ── Copie suggestion ────────────────────────────────────────────────────

    def _copy_suggestion(self):
        val = self.suggest_var.get()
        if val and val != "—":
            self.clipboard_clear()
            self.clipboard_append(val)
            self.status_var.set(f"Copié : {val}")

    # ── Export JSON ─────────────────────────────────────────────────────────

    def _export_json(self):
        if not self.results:
            messagebox.showinfo("Aucun résultat",
                                "Lancez d'abord un scan avant d'exporter.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("Tous", "*.*")],
            initialfile="rapport_c411.json",
            title="Exporter le rapport JSON"
        )
        if not path:
            return
        from dataclasses import asdict
        data = []
        for r in self.results:
            d = {
                "filepath":       r.filepath,
                "filename":       r.filename,
                "is_valid":       r.is_valid,
                "errors":         r.errors,
                "warnings":       r.warnings,
                "suggested_name": r.suggested_name,
            }
            if r.parsed:
                d["parsed"] = asdict(r.parsed)
            data.append(d)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.status_var.set(f"Rapport exporté → {path}")
        messagebox.showinfo("Export réussi", f"Rapport sauvegardé :\n{path}")


# ── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = C411App()
    app.mainloop()
