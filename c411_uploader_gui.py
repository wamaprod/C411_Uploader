"""
c411_uploader_gui.py
--------------------
Interface graphique principale C411 Uploader.
Onglets : Upload Manuel | File d'attente | Brouillons | Historique | Paramètres

Lancer : python c411_uploader_gui.py
"""

import json
import os
import re
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Optional
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# Imports locaux
sys.path.insert(0, str(Path(__file__).parent))
from c411_config import Config
from c411_engine import (
    C411Client, TMDBClient, UploadJob, UploadResult,
    create_torrent, generate_bbcode_movie, auto_detect_options,
    C411Category, C411Option,
)

# Import optionnel du scanner
try:
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from c411_scanner import validate_filename, ParsedRelease
    SCANNER_OK = True
except ImportError:
    SCANNER_OK = False

# Import optionnel du générateur de noms
try:
    from c411_namer import generate_name, CATEGORIES as NAMER_CATEGORIES
    from c411_namer import (
        LANGUES, RESOLUTIONS, SOURCES, SOURCES_QUALIF, HDR_PROFILS,
        CODEC_AUDIO, CANAUX_AUDIO, CODEC_VIDEO, FORMATS_AUDIO_MUSIC,
        FORMATS_EBOOK, OS_JEUX, CONSOLES, REGIONS,
    )
    NAMER_OK = True
except ImportError:
    NAMER_OK = False

# Import optionnel du générateur de NFO
try:
    from c411_nfo import NfoTab
    NFO_OK = True
except ImportError:
    NFO_OK = False

# ── Palette ────────────────────────────────────────────────────────────────────
BG         = "#0d1117"
BG2        = "#161b22"
BG3        = "#21262d"
BG4        = "#30363d"
ACCENT     = "#58a6ff"
ACCENT2    = "#1f6feb"
SUCCESS    = "#3fb950"
WARNING    = "#d29922"
ERROR      = "#f85149"
TEXT       = "#e6edf3"
TEXT2      = "#8b949e"
BORDER     = "#30363d"
TAG_BG     = "#1f2937"

FONT_MONO  = ("Consolas", 10)
FONT_UI    = ("Segoe UI", 10)
FONT_TITLE = ("Segoe UI Semibold", 11)
FONT_SMALL = ("Segoe UI", 9)
FONT_BIG   = ("Segoe UI Semibold", 13)


# ═══════════════════════════════════════════════════════════════════════════════
# Widgets helpers
# ═══════════════════════════════════════════════════════════════════════════════

def mk_btn(parent, text, cmd, accent=False, danger=False, small=False, width=None):
    bg = ACCENT2 if accent else (ERROR if danger else BG3)
    fg = TEXT
    font = FONT_SMALL if small else FONT_UI
    kw = dict(bg=bg, fg=fg, activebackground=ACCENT if accent else BG4,
              activeforeground=TEXT, relief="flat", font=font,
              cursor="hand2", bd=0,
              padx=8 if small else 12, pady=3 if small else 6)
    if width:
        kw["width"] = width
    btn = tk.Button(parent, text=text, command=cmd, **kw)
    hover_bg = ACCENT if accent else (ERROR if danger else BG4)
    btn.bind("<Enter>", lambda e, b=btn: b.configure(bg=hover_bg))
    btn.bind("<Leave>", lambda e, b=btn: b.configure(bg=bg))
    return btn


def mk_label(parent, text, fg=TEXT2, font=FONT_SMALL, **kw):
    return tk.Label(parent, text=text, fg=fg, bg=parent["bg"],
                    font=font, **kw)


def mk_entry(parent, textvariable=None, width=30, font=FONT_UI, **kw):
    e = tk.Entry(parent, textvariable=textvariable, width=width,
                 bg=BG3, fg=TEXT, insertbackground=ACCENT,
                 relief="flat", font=font,
                 highlightthickness=1,
                 highlightcolor=ACCENT,
                 highlightbackground=BORDER, **kw)
    return e


def mk_sep(parent, orient="x", **kw):
    if orient == "x":
        return tk.Frame(parent, bg=BORDER, height=1, **kw)
    return tk.Frame(parent, bg=BORDER, width=1, **kw)


def mk_section(parent, title: str):
    """Bloc titre de section."""
    f = tk.Frame(parent, bg=BG2)
    tk.Label(f, text=title, font=("Segoe UI Semibold", 9),
             fg=ACCENT, bg=BG2).pack(anchor="w")
    mk_sep(f).pack(fill="x", pady=(2, 6))
    return f


def apply_ttk_styles(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TNotebook",        background=BG,  borderwidth=0)
    style.configure("TNotebook.Tab",    background=BG2, foreground=TEXT2,
                    padding=[14, 6], font=FONT_UI, borderwidth=0)
    style.map("TNotebook.Tab",
              background=[("selected", BG3)],
              foreground=[("selected", TEXT)])
    style.configure("Dark.Treeview",
                    background=BG3, foreground=TEXT,
                    fieldbackground=BG3, rowheight=24,
                    font=FONT_SMALL, borderwidth=0)
    style.configure("Dark.Treeview.Heading",
                    background=BG2, foreground=TEXT2,
                    font=("Segoe UI Semibold", 9),
                    relief="flat", borderwidth=0)
    style.map("Dark.Treeview",
              background=[("selected", ACCENT2)],
              foreground=[("selected", TEXT)])
    style.configure("TScrollbar", background=BG3,
                    troughcolor=BG2, borderwidth=0, arrowsize=12)
    style.map("TScrollbar", background=[("active", BG4)])
    style.configure("TCombobox",
                    fieldbackground=BG3, background=BG3,
                    foreground=TEXT, selectbackground=ACCENT2,
                    borderwidth=0, relief="flat")
    style.configure("TProgressbar",
                    background=ACCENT, troughcolor=BG3,
                    borderwidth=0, thickness=6)


# ═══════════════════════════════════════════════════════════════════════════════
# Onglet Paramètres
# ═══════════════════════════════════════════════════════════════════════════════

class SettingsTab(tk.Frame):
    def __init__(self, parent, config: Config, on_save=None):
        super().__init__(parent, bg=BG2)
        self.config = config
        self.on_save = on_save
        self._vars = {}
        self._build()

    def _build(self):
        canvas = tk.Canvas(self, bg=BG2, highlightthickness=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)

        inner = tk.Frame(canvas, bg=BG2, padx=24, pady=16)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _resize(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(win_id, width=canvas.winfo_width())
        inner.bind("<Configure>", _resize)

        def _section(title):
            s = mk_section(inner, title)
            s.pack(fill="x", pady=(12, 0))
            return s

        def _row(parent, label, key, show=False, width=50):
            row = tk.Frame(parent, bg=BG2)
            row.pack(fill="x", pady=3)
            mk_label(row, f"{label} :", width=22, anchor="e").pack(side="left")
            var = tk.StringVar(value=self.config.get(key, ""))
            e = mk_entry(row, textvariable=var, width=width,
                         show="●" if show else "")
            e.pack(side="left", padx=(6, 0), ipady=4, fill="x", expand=True)
            self._vars[key] = var

        # ── C411 ──────────────────────────────────────────────────────────────
        s = _section("🔑  C411 API")
        _row(s, "Clé API C411", "c411_api_key", show=True)

        btn_test = mk_btn(s, "Tester la connexion", self._test_c411, accent=True, small=True)
        btn_test.pack(anchor="w", pady=4)
        self.lbl_test = mk_label(s, "")
        self.lbl_test.pack(anchor="w")

        # ── TMDB ──────────────────────────────────────────────────────────────
        s = _section("🎬  TMDB (métadonnées)")
        _row(s, "Clé API TMDB", "tmdb_api_key", show=True)
        mk_label(s, "→ Gratuite sur https://www.themoviedb.org/settings/api",
                 fg=TEXT2).pack(anchor="w")

        # ── Radarr ────────────────────────────────────────────────────────────
        s = _section("📡  Radarr (optionnel)")
        _row(s, "URL Radarr",       "radarr_url")
        _row(s, "Clé API Radarr",   "radarr_api_key", show=True)

        # ── qBittorrent ───────────────────────────────────────────────────────
        s = _section("🌱  qBittorrent (seed automatique)")
        _row(s, "URL qBittorrent",   "qb_url")
        _row(s, "Utilisateur",       "qb_user")
        _row(s, "Mot de passe",      "qb_pass", show=True)

        # ── Tracker ───────────────────────────────────────────────────────────
        s = _section("📢  Tracker")
        _row(s, "URL Tracker",       "tracker_url", width=60)
        _row(s, "Source tag",        "source_tag")

        # ── Chemins ───────────────────────────────────────────────────────────
        s = _section("📁  Chemins")
        row = tk.Frame(s, bg=BG2)
        row.pack(fill="x", pady=3)
        mk_label(row, "Dossier de sortie :", width=22, anchor="e").pack(side="left")
        var = tk.StringVar(value=self.config.get("output_dir", ""))
        self._vars["output_dir"] = var
        mk_entry(row, textvariable=var, width=40).pack(side="left", padx=(6, 4),
                                                        ipady=4, fill="x", expand=True)
        mk_btn(row, "📂", lambda: self._browse_dir(var), small=True).pack(side="left")

        # ── Comportement ──────────────────────────────────────────────────────
        s = _section("⚙️  Comportement")
        auto_var = tk.BooleanVar(value=self.config.get("auto_tmdb", True))
        self._vars["auto_tmdb"] = auto_var
        tk.Checkbutton(s, text="Recherche TMDB automatique",
                       variable=auto_var, bg=BG2, fg=TEXT, selectcolor=BG3,
                       activebackground=BG2, activeforeground=TEXT,
                       font=FONT_UI).pack(anchor="w", pady=2)

        row2 = tk.Frame(s, bg=BG2)
        row2.pack(fill="x", pady=3)
        mk_label(row2, "Max uploads simultanés :", width=22, anchor="e").pack(side="left")
        max_var = tk.StringVar(value=str(self.config.get("max_uploads", 5)))
        self._vars["max_uploads"] = max_var
        mk_entry(row2, textvariable=max_var, width=6).pack(side="left",
                                                            padx=(6, 0), ipady=4)

        # ── Bouton Sauvegarder ────────────────────────────────────────────────
        mk_sep(inner).pack(fill="x", pady=16)
        mk_btn(inner, "💾  Sauvegarder la configuration",
               self._save, accent=True).pack(anchor="w")
        self.lbl_saved = mk_label(inner, "")
        self.lbl_saved.pack(anchor="w", pady=4)

    def _browse_dir(self, var):
        d = filedialog.askdirectory(title="Dossier de sortie")
        if d:
            var.set(d)

    def _test_c411(self):
        key = self._vars.get("c411_api_key", tk.StringVar()).get().strip()
        if not key:
            self.lbl_test.configure(text="⚠ Clé API vide", fg=WARNING)
            return
        self.lbl_test.configure(text="Test en cours...", fg=TEXT2)
        self.update()
        client = C411Client(key)
        ok, msg = client.test_connection()
        color = SUCCESS if ok else ERROR
        icon = "✓" if ok else "✗"
        self.lbl_test.configure(text=f"{icon} {msg}", fg=color)

    def _save(self):
        for key, var in self._vars.items():
            val = var.get() if isinstance(var, tk.StringVar) else var.get()
            self.config.set(key, val)
        self.config.save()
        self.lbl_saved.configure(text="✓ Configuration sauvegardée", fg=SUCCESS)
        if self.on_save:
            self.on_save()

    def reload(self):
        for key, var in self._vars.items():
            if isinstance(var, tk.StringVar):
                var.set(self.config.get(key, ""))
            elif isinstance(var, tk.BooleanVar):
                var.set(bool(self.config.get(key, False)))


# ═══════════════════════════════════════════════════════════════════════════════
# Onglet Upload Manuel
# ═══════════════════════════════════════════════════════════════════════════════

class UploadTab(tk.Frame):
    def __init__(self, parent, config: Config, log_fn=None):
        super().__init__(parent, bg=BG2)
        self.config = config
        self.log = log_fn or print
        self._categories: list[C411Category] = []
        self._options: list[C411Option] = []
        self._current_job: UploadJob = None
        self._tmdb_result: dict = None
        self._build()

    # ── Construction UI ────────────────────────────────────────────────────────

    def _build(self):
        # PanedWindow : formulaire gauche | prévisualisation droite
        paned = tk.PanedWindow(self, orient="horizontal",
                               bg=BG, sashwidth=5, sashpad=2,
                               sashrelief="flat")
        paned.pack(fill="both", expand=True, padx=8, pady=8)

        # ── Panneau gauche : formulaire ──────────────────────────────────────
        left_scroll = tk.Frame(paned, bg=BG2)
        paned.add(left_scroll, minsize=420, width=560)

        canvas = tk.Canvas(left_scroll, bg=BG2, highlightthickness=0)
        vsb = ttk.Scrollbar(left_scroll, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)

        self.form = tk.Frame(canvas, bg=BG2, padx=16, pady=10)
        win_id = canvas.create_window((0, 0), window=self.form, anchor="nw")

        def _resize(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(win_id, width=canvas.winfo_width())
        self.form.bind("<Configure>", _resize)

        self._build_form(self.form)

        # ── Panneau droit : prévisualisation BBCode + logs ───────────────────
        right = tk.Frame(paned, bg=BG2)
        paned.add(right, minsize=340)

        tk.Label(right, text="PRÉVISUALISATION DESCRIPTION",
                 font=("Segoe UI Semibold", 9), fg=TEXT2,
                 bg=BG2).pack(anchor="w", padx=10, pady=(8, 2))

        self.preview_text = tk.Text(right, bg=BG3, fg=TEXT,
                                    font=FONT_SMALL, relief="flat",
                                    wrap="word", state="disabled",
                                    highlightthickness=0, padx=8, pady=6)
        preview_vsb = ttk.Scrollbar(right, orient="vertical",
                                    command=self.preview_text.yview)
        self.preview_text.configure(yscrollcommand=preview_vsb.set)
        preview_vsb.pack(side="right", fill="y")
        self.preview_text.pack(fill="both", expand=True, padx=(10, 0), pady=(0, 4))

        mk_sep(right).pack(fill="x", padx=10, pady=4)

        # Barre de progression + bouton upload
        bottom = tk.Frame(right, bg=BG2, padx=10)
        bottom.pack(fill="x", pady=4)

        self.progress_var = tk.IntVar()
        self.progress_lbl = mk_label(bottom, "Prêt", fg=TEXT2)
        self.progress_lbl.pack(anchor="w")
        self.progress_bar = ttk.Progressbar(bottom, variable=self.progress_var,
                                             maximum=100, style="TProgressbar")
        self.progress_bar.pack(fill="x", pady=(2, 6))

        btn_row = tk.Frame(bottom, bg=BG2)
        btn_row.pack(fill="x")
        mk_btn(btn_row, "🔍 Valider", self._validate_job, small=True).pack(side="left", padx=2)
        mk_btn(btn_row, "📝 Brouillon", self._save_draft, small=True).pack(side="left", padx=2)
        self.upload_btn = mk_btn(btn_row, "🚀 Uploader",
                                  self._start_upload, accent=True)
        self.upload_btn.pack(side="right", padx=2)

    def _build_form(self, f):
        # ── Fichiers ──────────────────────────────────────────────────────────
        s = mk_section(f, "📁  Fichiers")
        s.pack(fill="x")

        def _file_row(label, attr, exts, row_parent):
            row = tk.Frame(row_parent, bg=BG2)
            row.pack(fill="x", pady=3)
            mk_label(row, f"{label} :", width=10, anchor="e").pack(side="left")
            var = tk.StringVar()
            setattr(self, f"_{attr}_var", var)
            e = mk_entry(row, textvariable=var, width=36)
            e.pack(side="left", padx=(4, 2), ipady=4, fill="x", expand=True)
            def _pick(v=var, t=exts):
                p = filedialog.askopenfilename(filetypes=t)
                if p:
                    v.set(p)
                    self._on_file_change()
            mk_btn(row, "📂", _pick, small=True).pack(side="left")

        _file_row("Vidéo", "video",
                  [("Vidéo", "*.mkv *.mp4 *.avi *.ts *.m2ts *.mov *.iso"),
                   ("Tous", "*.*")], s)
        _file_row("Torrent", "torrent",
                  [("Torrent", "*.torrent"), ("Tous", "*.*")], s)
        _file_row("NFO", "nfo",
                  [("NFO", "*.nfo *.txt"), ("Tous", "*.*")], s)

        # Bouton créer torrent
        row_ct = tk.Frame(s, bg=BG2)
        row_ct.pack(fill="x", pady=2)
        mk_btn(row_ct, "⚙ Créer .torrent depuis la vidéo",
               self._create_torrent_from_video, small=True).pack(side="left")
        self.lbl_torrent_status = mk_label(row_ct, "")
        self.lbl_torrent_status.pack(side="left", padx=8)

        # Validation nommage
        self.lbl_naming = mk_label(s, "")
        self.lbl_naming.pack(anchor="w", pady=2)

        # ── Titre / Release name ──────────────────────────────────────────────
        s2 = mk_section(f, "🎬  Release")
        s2.pack(fill="x", pady=(10, 0))

        row_t = tk.Frame(s2, bg=BG2)
        row_t.pack(fill="x", pady=3)
        mk_label(row_t, "Titre :", width=10, anchor="e").pack(side="left")
        self._title_var = tk.StringVar()
        mk_entry(row_t, textvariable=self._title_var, width=50).pack(
            side="left", padx=(4, 0), ipady=4, fill="x", expand=True)

        row_n = tk.Frame(s2, bg=BG2)
        row_n.pack(fill="x", pady=3)
        mk_label(row_n, "Note :", width=10, anchor="e").pack(side="left")
        self._note_var = tk.StringVar()
        mk_entry(row_n, textvariable=self._note_var, width=50).pack(
            side="left", padx=(4, 0), ipady=4, fill="x", expand=True)

        # ── Catégorie ─────────────────────────────────────────────────────────
        s3 = mk_section(f, "📂  Catégorie")
        s3.pack(fill="x", pady=(10, 0))

        row_c = tk.Frame(s3, bg=BG2)
        row_c.pack(fill="x", pady=3)
        mk_label(row_c, "Catégorie :", width=14, anchor="e").pack(side="left")
        self._cat_var = tk.StringVar()
        self.cat_combo = ttk.Combobox(row_c, textvariable=self._cat_var,
                                       width=28, state="readonly",
                                       font=FONT_UI)
        self.cat_combo.pack(side="left", padx=(4, 8))
        self.cat_combo.bind("<<ComboboxSelected>>", self._on_cat_change)

        mk_label(row_c, "Sous-cat :", width=10, anchor="e").pack(side="left")
        self._subcat_var = tk.StringVar()
        self.subcat_combo = ttk.Combobox(row_c, textvariable=self._subcat_var,
                                          width=20, state="readonly",
                                          font=FONT_UI)
        self.subcat_combo.pack(side="left", padx=(4, 0))
        self.subcat_combo.bind("<<ComboboxSelected>>", self._on_subcat_change)

        mk_btn(s3, "🔄 Charger les catégories", self._load_categories,
               small=True).pack(anchor="w", pady=4)
        self.lbl_cats = mk_label(s3, "")
        self.lbl_cats.pack(anchor="w")

        # ── Options dynamiques ────────────────────────────────────────────────
        s4 = mk_section(f, "⚙️  Options")
        s4.pack(fill="x", pady=(10, 0))

        self.options_frame = tk.Frame(s4, bg=BG2)
        self.options_frame.pack(fill="x")
        self._option_widgets = {}   # type_id → {value_id: BooleanVar | IntVar}

        mk_btn(s4, "🔍 Auto-détecter depuis le titre",
               self._auto_detect_options, small=True).pack(anchor="w", pady=4)

        # ── TMDB ──────────────────────────────────────────────────────────────
        s5 = mk_section(f, "🌐  TMDB")
        s5.pack(fill="x", pady=(10, 0))

        row_tmdb = tk.Frame(s5, bg=BG2)
        row_tmdb.pack(fill="x", pady=3)
        mk_label(row_tmdb, "Titre TMDB :", width=14, anchor="e").pack(side="left")
        self._tmdb_search_var = tk.StringVar()
        mk_entry(row_tmdb, textvariable=self._tmdb_search_var,
                 width=30).pack(side="left", padx=(4, 4), ipady=4)
        mk_btn(row_tmdb, "🔍", self._search_tmdb,
               small=True, accent=True).pack(side="left")

        self.tmdb_listbox_frame = tk.Frame(s5, bg=BG2)
        self.tmdb_listbox_frame.pack(fill="x", pady=2)
        self._tmdb_results_var = tk.StringVar()
        self.tmdb_listbox = tk.Listbox(
            self.tmdb_listbox_frame,
            height=4, bg=BG3, fg=TEXT, font=FONT_SMALL,
            relief="flat", selectbackground=ACCENT2,
            selectforeground=TEXT, highlightthickness=0,
            activestyle="none",
        )
        self.tmdb_listbox.pack(fill="x")
        self.tmdb_listbox.bind("<<ListboxSelect>>", self._on_tmdb_select)
        self._tmdb_results_raw = []

        self.lbl_tmdb = mk_label(s5, "")
        self.lbl_tmdb.pack(anchor="w", pady=2)

        # ── Description ───────────────────────────────────────────────────────
        s6 = mk_section(f, "📝  Description (BBCode)")
        s6.pack(fill="x", pady=(10, 0))

        btn_row_d = tk.Frame(s6, bg=BG2)
        btn_row_d.pack(fill="x", pady=(0, 4))
        mk_btn(btn_row_d, "✨ Générer depuis TMDB + NFO",
               self._generate_description, small=True, accent=True).pack(side="left", padx=2)
        mk_btn(btn_row_d, "👁 Prévisualiser",
               self._update_preview, small=True).pack(side="left", padx=2)

        self.desc_text = tk.Text(s6, height=10, bg=BG3, fg=TEXT,
                                  font=FONT_SMALL, relief="flat",
                                  wrap="word", insertbackground=ACCENT,
                                  highlightthickness=1,
                                  highlightbackground=BORDER,
                                  highlightcolor=ACCENT,
                                  padx=6, pady=6)
        desc_vsb = ttk.Scrollbar(s6, orient="vertical",
                                  command=self.desc_text.yview)
        self.desc_text.configure(yscrollcommand=desc_vsb.set)
        desc_vsb.pack(side="right", fill="y")
        self.desc_text.pack(fill="x")

    # ── Logique ────────────────────────────────────────────────────────────────

    def _on_file_change(self):
        """Appelé quand un fichier est sélectionné — auto-remplit le titre."""
        video = self._video_var.get()
        if video and not self._title_var.get():
            stem = Path(video).stem
            self._title_var.set(stem)
            if not self._tmdb_search_var.get():
                # Tenter d'extraire le titre humain
                clean = re.sub(r'\.(19|20)\d{2}.*', '', stem).replace('.', ' ')
                self._tmdb_search_var.set(clean)

        # Validation nommage
        if video and SCANNER_OK:
            result = validate_filename(video)
            if result.is_valid:
                self.lbl_naming.configure(
                    text="✓ Nommage C411 conforme", fg=SUCCESS)
            else:
                errs = " | ".join(result.errors[:2])
                self.lbl_naming.configure(
                    text=f"⚠ {errs}", fg=WARNING)

    def _load_categories(self):
        key = self.config.get("c411_api_key", "")
        if not key:
            messagebox.showwarning("Clé API", "Configurez votre clé API C411 dans les Paramètres.")
            return
        self.lbl_cats.configure(text="Chargement...", fg=TEXT2)
        self.update()
        client = C411Client(key)
        cats = client.get_categories()
        if not cats:
            self.lbl_cats.configure(text="✗ Échec du chargement", fg=ERROR)
            return
        self._categories = cats
        self.cat_combo["values"] = [f"[{c.id}] {c.name}" for c in cats]
        self.lbl_cats.configure(
            text=f"✓ {len(cats)} catégorie(s) chargée(s)", fg=SUCCESS)

    def _on_cat_change(self, _=None):
        sel = self._cat_var.get()
        if not sel:
            return
        cat_id = int(re.match(r'\[(\d+)\]', sel).group(1))
        cat = next((c for c in self._categories if c.id == cat_id), None)
        if cat:
            self.subcat_combo["values"] = [
                f"[{s['id']}] {s['name']}" for s in cat.subcategories
            ]
            if cat.subcategories:
                self.subcat_combo.current(0)
                self._on_subcat_change()

    def _on_subcat_change(self, _=None):
        sel = self._subcat_var.get()
        if not sel:
            return
        subcat_id = int(re.match(r'\[(\d+)\]', sel).group(1))
        key = self.config.get("c411_api_key", "")
        if not key:
            return
        client = C411Client(key)
        self._options = client.get_options(subcat_id)
        self._render_options()

    def _render_options(self):
        for w in self.options_frame.winfo_children():
            w.destroy()
        self._option_widgets = {}

        for opt in self._options:
            grp = tk.Frame(self.options_frame, bg=BG2)
            grp.pack(fill="x", pady=4)

            label = opt.name
            if opt.is_required:
                label += " *"
            mk_label(grp, label, fg=TEXT, font=FONT_UI).pack(anchor="w")

            vals_frame = tk.Frame(grp, bg=BG2)
            vals_frame.pack(fill="x", padx=8)

            self._option_widgets[opt.type_id] = {}

            if opt.allows_multiple:
                # Checkboxes
                for v in opt.values:
                    var = tk.BooleanVar()
                    cb = tk.Checkbutton(
                        vals_frame, text=v["value"],
                        variable=var, bg=BG2, fg=TEXT2,
                        activebackground=BG2, activeforeground=TEXT,
                        selectcolor=BG3, font=FONT_SMALL,
                    )
                    cb.pack(side="left", padx=4)
                    self._option_widgets[opt.type_id][v["id"]] = var
            else:
                # Radiobuttons
                sel_var = tk.IntVar(value=-1)
                self._option_widgets[opt.type_id]["_selected"] = sel_var
                for v in opt.values:
                    rb = tk.Radiobutton(
                        vals_frame, text=v["value"],
                        variable=sel_var, value=v["id"],
                        bg=BG2, fg=TEXT2,
                        activebackground=BG2, activeforeground=TEXT,
                        selectcolor=BG3, font=FONT_SMALL,
                    )
                    rb.pack(side="left", padx=4)

    def _collect_options(self) -> dict:
        """Collecte les options sélectionnées en dict C411."""
        result = {}
        for type_id, widgets in self._option_widgets.items():
            if "_selected" in widgets:
                val = widgets["_selected"].get()
                if val != -1:
                    result[str(type_id)] = val
            else:
                selected = [vid for vid, var in widgets.items() if var.get()]
                if selected:
                    result[str(type_id)] = selected if len(selected) > 1 else selected[0]
        return result

    def _auto_detect_options(self):
        title = self._title_var.get().strip()
        if not title:
            messagebox.showinfo("Auto-détection",
                                "Renseignez d'abord le titre de la release.")
            return
        opts = auto_detect_options(title)
        # Appliquer dans les widgets
        for type_id_str, value in opts.items():
            type_id = int(type_id_str)
            if type_id not in self._option_widgets:
                continue
            widgets = self._option_widgets[type_id]
            if "_selected" in widgets:
                widgets["_selected"].set(value if isinstance(value, int) else value[0])
            else:
                if isinstance(value, list):
                    for vid in value:
                        if vid in widgets:
                            widgets[vid].set(True)
                else:
                    if value in widgets:
                        widgets[value].set(True)
        messagebox.showinfo("Auto-détection",
                            f"Options détectées depuis : {title}\n{opts}")

    def _search_tmdb(self):
        query = self._tmdb_search_var.get().strip()
        if not query:
            return
        key = self.config.get("tmdb_api_key", "")
        if not key:
            messagebox.showwarning("TMDB", "Configurez votre clé API TMDB dans les Paramètres.")
            return
        self.lbl_tmdb.configure(text="Recherche TMDB...", fg=TEXT2)
        self.update()
        client = TMDBClient(key)
        results = client.search_movie(query)
        self._tmdb_results_raw = results
        self.tmdb_listbox.delete(0, "end")
        for r in results[:8]:
            year = r.get("release_date", "")[:4]
            self.tmdb_listbox.insert(
                "end", f"{r.get('title', '?')} ({year})  [id:{r.get('id')}]")
        if results:
            self.lbl_tmdb.configure(
                text=f"✓ {len(results[:8])} résultat(s)", fg=SUCCESS)
        else:
            self.lbl_tmdb.configure(text="Aucun résultat", fg=WARNING)

    def _on_tmdb_select(self, _=None):
        sel = self.tmdb_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx >= len(self._tmdb_results_raw):
            return
        movie = self._tmdb_results_raw[idx]
        tmdb_id = movie.get("id")
        key = self.config.get("tmdb_api_key", "")
        if not key:
            return
        self.lbl_tmdb.configure(text="Chargement détails...", fg=TEXT2)
        self.update()
        client = TMDBClient(key)
        self._tmdb_result = client.build_tmdb_data_movie(tmdb_id)
        if self._tmdb_result:
            title = self._tmdb_result.get("title", "")
            year  = self._tmdb_result.get("releaseDate", "")[:4]
            self.lbl_tmdb.configure(
                text=f"✓ Sélectionné : {title} ({year})", fg=SUCCESS)
            # Pré-remplir le titre de release si vide
            if not self._title_var.get():
                self._title_var.set(f"{title}.{year}")
        else:
            self.lbl_tmdb.configure(text="✗ Échec chargement détails", fg=ERROR)

    def _get_nfo_content(self) -> str:
        nfo_path = self._nfo_var.get().strip()
        if nfo_path and Path(nfo_path).exists():
            try:
                return Path(nfo_path).read_text(encoding="utf-8", errors="replace")
            except Exception:
                pass
        return ""

    def _generate_description(self):
        tmdb = self._tmdb_result
        nfo = self._get_nfo_content()
        title_raw = self._title_var.get().strip()

        if not title_raw:
            messagebox.showwarning("Description",
                                   "Renseignez d'abord le titre de la release.")
            return

        # Extraire infos du titre si pas de TMDB
        title = tmdb.get("title", title_raw) if tmdb else title_raw
        year  = (tmdb.get("releaseDate", "")[:4] if tmdb else
                 re.search(r'\b(19|20)\d{2}\b', title_raw))
        if hasattr(year, "group"):
            year = year.group(0) if year else ""

        overview  = tmdb.get("overview", "") if tmdb else ""
        poster    = tmdb.get("posterPath", "") if tmdb else ""
        genres    = ", ".join(g["name"] for g in tmdb.get("genres", [])) if tmdb else ""
        rating    = tmdb.get("voteAverage", 0.0) if tmdb else 0.0
        cast      = (tmdb.get("credits", {}).get("cast", [])[:5] if tmdb else [])
        director  = next(
            (c["name"] for c in tmdb.get("credits", {}).get("crew", [])
             if c.get("job") == "Director"), ""
        ) if tmdb else ""

        # Infos techniques depuis le titre
        name_up = title_raw.upper()
        res     = next((r for r in ["2160p","1080p","720p","576p"] if r.upper() in name_up), "")
        vcodec  = next((c for c in ["x265","x264","H265","H264","HEVC","AVC"]
                        if c.upper() in name_up), "")
        acodec  = next((c for c in ["TrueHD","EAC3","DTS-HD","DTS","AC3","AAC"]
                        if c.upper() in name_up.replace("-","")), "")
        langs   = ""
        for l in ["MULTI","VFF","TRUEFRENCH","VOSTFR","FRENCH","VF2"]:
            if l in name_up:
                langs = l.replace("TRUEFRENCH","FRENCH (VFF)")
                break

        # Taille fichier
        video = self._video_var.get().strip()
        size  = Path(video).stat().st_size if video and Path(video).exists() else 0

        bbcode = generate_bbcode_movie(
            title=title, year=year or "", overview=overview,
            poster_url=poster, resolution=res, video_codec=vcodec,
            audio_codec=acodec, audio_channels="", languages=langs,
            subtitles="", file_size_bytes=size, genres=genres,
            director=director, cast=cast, nfo_content=nfo,
            rating=float(rating) if rating else 0.0,
        )

        self.desc_text.delete("1.0", "end")
        self.desc_text.insert("1.0", bbcode)
        self._update_preview()

    def _update_preview(self):
        content = self.desc_text.get("1.0", "end-1c")
        self.preview_text.configure(state="normal")
        self.preview_text.delete("1.0", "end")
        self.preview_text.insert("1.0", content)
        self.preview_text.configure(state="disabled")

    def _validate_job(self) -> bool:
        errors = []
        if not self._torrent_var.get():
            errors.append("Fichier .torrent manquant")
        elif not Path(self._torrent_var.get()).exists():
            errors.append("Fichier .torrent introuvable")
        if not self._nfo_var.get():
            errors.append("Fichier NFO manquant")
        elif not Path(self._nfo_var.get()).exists():
            errors.append("Fichier NFO introuvable")
        if not self._title_var.get().strip():
            errors.append("Titre vide")
        if not self.desc_text.get("1.0", "end-1c").strip():
            errors.append("Description vide")
        if not self._cat_var.get():
            errors.append("Catégorie non sélectionnée")
        if not self._subcat_var.get():
            errors.append("Sous-catégorie non sélectionnée")

        if errors:
            messagebox.showerror("Validation",
                                 "Champs manquants :\n" + "\n".join(f"• {e}" for e in errors))
            return False
        messagebox.showinfo("Validation", "✓ Tous les champs sont remplis.")
        return True

    def _build_job(self) -> Optional[UploadJob]:
        try:
            cat_id    = int(re.match(r'\[(\d+)\]', self._cat_var.get()).group(1))
            subcat_id = int(re.match(r'\[(\d+)\]', self._subcat_var.get()).group(1))
        except Exception:
            messagebox.showerror("Erreur", "Catégorie/Sous-catégorie invalide.")
            return None

        return UploadJob(
            torrent_path   = self._torrent_var.get().strip(),
            nfo_path       = self._nfo_var.get().strip(),
            title          = self._title_var.get().strip(),
            description    = self.desc_text.get("1.0", "end-1c"),
            category_id    = cat_id,
            subcategory_id = subcat_id,
            options        = self._collect_options(),
            uploader_note  = self._note_var.get().strip(),
            tmdb_data      = self._tmdb_result,
            source_file    = self._video_var.get().strip(),
        )

    def _start_upload(self):
        if not self._validate_job():
            return
        key = self.config.get("c411_api_key", "")
        if not key:
            messagebox.showwarning("Clé API",
                                   "Configurez votre clé API C411 dans les Paramètres.")
            return
        job = self._build_job()
        if not job:
            return

        self.upload_btn.configure(state="disabled")
        self.progress_var.set(0)

        def _progress(pct, msg=""):
            self.progress_var.set(pct)
            if msg:
                self.progress_lbl.configure(text=msg)
            self.update_idletasks()

        def _run():
            client = C411Client(key)
            result = client.upload(job, progress_callback=_progress)
            self.after(0, self._upload_done, result)

        threading.Thread(target=_run, daemon=True).start()

    def _upload_done(self, result: UploadResult):
        self.upload_btn.configure(state="normal")
        if result.success:
            msg = f"✓ Upload réussi !\n\nID : {result.torrent_id}"
            if result.torrent_url:
                msg += f"\nURL : {result.torrent_url}"
            messagebox.showinfo("Succès", msg)
            self.progress_lbl.configure(text="✓ Upload terminé !", fg=SUCCESS)
            self.log(f"[UPLOAD OK] {self._title_var.get()} → {result.torrent_url}")
        else:
            messagebox.showerror("Erreur upload", result.message)
            self.progress_lbl.configure(text=f"✗ {result.message}", fg=ERROR)
            self.progress_var.set(0)
            self.log(f"[UPLOAD ERREUR] {self._title_var.get()} → {result.message}")

    def _create_torrent_from_video(self):
        video = self._video_var.get().strip()
        if not video or not Path(video).exists():
            messagebox.showwarning("Torrent", "Sélectionnez d'abord un fichier vidéo.")
            return
        tracker = self.config.get("tracker_url", "")
        if not tracker or "passkey=" == tracker[-8:]:
            tracker, ok = _ask_string(self, "Tracker URL",
                                       "Entrez l'URL du tracker (avec passkey) :")
            if not ok or not tracker:
                return

        title = self._title_var.get().strip() or Path(video).stem
        out   = str(self.config.torrents_dir / f"{title}.torrent")

        self.lbl_torrent_status.configure(text="Création en cours...", fg=TEXT2)
        self.update()

        def _progress(pct):
            self.lbl_torrent_status.configure(
                text=f"Hachage : {pct}%", fg=TEXT2)
            self.update_idletasks()

        def _run():
            try:
                create_torrent(video, tracker, out,
                               source_tag=self.config.get("source_tag", "c411"),
                               progress_callback=_progress)
                self.after(0, lambda: (
                    self._torrent_var.set(out),
                    self.lbl_torrent_status.configure(
                        text="✓ Torrent créé", fg=SUCCESS)
                ))
            except Exception as e:
                self.after(0, lambda: self.lbl_torrent_status.configure(
                    text=f"✗ {e}", fg=ERROR))

        threading.Thread(target=_run, daemon=True).start()

    def _save_draft(self):
        job = self._build_job()
        if not job:
            return
        key = self.config.get("c411_api_key", "")
        if not key:
            messagebox.showwarning("Clé API", "Configurez votre clé API C411.")
            return
        # Lire les fichiers en base64
        import base64
        try:
            torrent_b64 = base64.b64encode(
                Path(job.torrent_path).read_bytes()).decode()
            nfo_b64     = base64.b64encode(
                Path(job.nfo_path).read_bytes()).decode()
        except Exception as e:
            messagebox.showerror("Erreur", f"Impossible de lire les fichiers : {e}")
            return

        payload = {
            "title":         job.title,
            "description":   job.description,
            "categoryId":    job.category_id,
            "subcategoryId": job.subcategory_id,
            "options":       job.options,
            "uploaderNote":  job.uploader_note,
            "torrentFile":   torrent_b64,
            "nfoFile":       nfo_b64,
        }
        if job.tmdb_data:
            payload["tmdbData"] = job.tmdb_data

        try:
            import requests as req
            r = req.post(
                "https://c411.org/api/user/drafts",
                headers={"Authorization": f"Bearer {key}",
                         "Content-Type": "application/json"},
                json=payload, timeout=30,
            )
            if r.status_code in (200, 201):
                messagebox.showinfo("Brouillon", "✓ Brouillon sauvegardé sur C411.")
            else:
                messagebox.showerror("Erreur", f"HTTP {r.status_code} : {r.text[:200]}")
        except Exception as e:
            messagebox.showerror("Erreur", str(e))


# ═══════════════════════════════════════════════════════════════════════════════
# Onglet File d'attente (Queue)
# ═══════════════════════════════════════════════════════════════════════════════

class QueueTab(tk.Frame):
    def __init__(self, parent, config: Config, log_fn=None):
        super().__init__(parent, bg=BG2)
        self.config = config
        self.log = log_fn or print
        self._queue: list[dict] = []
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=BG2, padx=12, pady=8)
        top.pack(fill="x")

        mk_label(top, "FILE D'ATTENTE D'UPLOAD",
                 fg=TEXT2, font=("Segoe UI Semibold", 9)).pack(side="left")

        self._btn_add    = mk_btn(top, "+ Ajouter dossier",
                                   self._add_folder, small=True)
        self._btn_add.pack(side="right", padx=2)
        self._btn_clear  = mk_btn(top, "🗑 Vider",
                                   self._clear_queue, small=True, danger=True)
        self._btn_clear.pack(side="right", padx=2)
        self._btn_start  = mk_btn(top, "▶ Lancer tout",
                                   self._run_queue, small=True, accent=True)
        self._btn_start.pack(side="right", padx=2)

        # Treeview
        cols = ("status", "title", "category", "options", "result")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                  selectmode="extended",
                                  style="Dark.Treeview")
        for col, w, label in [
            ("status",   50,  ""),
            ("title",    280, "Release"),
            ("category", 100, "Catégorie"),
            ("options",  80,  "Options"),
            ("result",   200, "Résultat"),
        ]:
            self.tree.heading(col, text=label)
            self.tree.column(col, width=w, minwidth=40)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y", pady=(0, 4))
        self.tree.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        self.tree.tag_configure("pending",  foreground=TEXT2)
        self.tree.tag_configure("running",  foreground=ACCENT)
        self.tree.tag_configure("success",  foreground=SUCCESS)
        self.tree.tag_configure("error",    foreground=ERROR)
        self.tree.tag_configure("skipped",  foreground=WARNING)

        # Barre statut
        self.status_lbl = mk_label(self, "Queue vide.", fg=TEXT2)
        self.status_lbl.pack(anchor="w", padx=12, pady=4)

    def add_job(self, job: UploadJob):
        self._queue.append({"job": job, "status": "pending", "result": None})
        self.tree.insert("", "end",
                         values=("⏳", job.title,
                                 f"{job.category_id}/{job.subcategory_id}",
                                 str(job.options)[:40],
                                 "En attente"),
                         tags=("pending",))
        self._update_status()

    def _add_folder(self):
        folder = filedialog.askdirectory(title="Choisir un dossier contenant les releases")
        if not folder:
            return
        # Chercher paires .torrent + .nfo
        added = 0
        for torrent in Path(folder).rglob("*.torrent"):
            nfo = torrent.with_suffix(".nfo")
            if not nfo.exists():
                # Chercher un NFO du même nom de base
                candidates = list(torrent.parent.glob("*.nfo"))
                nfo = candidates[0] if candidates else None
            if nfo and nfo.exists():
                job = UploadJob(
                    torrent_path   = str(torrent),
                    nfo_path       = str(nfo),
                    title          = torrent.stem,
                    description    = "",
                    category_id    = 1,
                    subcategory_id = 6,
                )
                self.add_job(job)
                added += 1
        messagebox.showinfo("Dossier ajouté",
                            f"{added} release(s) ajoutée(s) à la file.")

    def _clear_queue(self):
        if messagebox.askyesno("Vider", "Vider la file d'attente ?"):
            self._queue.clear()
            for item in self.tree.get_children():
                self.tree.delete(item)
            self._update_status()

    def _run_queue(self):
        key = self.config.get("c411_api_key", "")
        if not key:
            messagebox.showwarning("Clé API", "Configurez votre clé API C411.")
            return
        pending = [q for q in self._queue if q["status"] == "pending"]
        if not pending:
            messagebox.showinfo("File", "Aucun upload en attente.")
            return

        def _run():
            client = C411Client(key)
            items  = self.tree.get_children()
            for i, q in enumerate(self._queue):
                if q["status"] != "pending":
                    continue
                q["status"] = "running"
                if i < len(items):
                    self.tree.set(items[i], "status", "⟳")
                    self.tree.item(items[i], tags=("running",))
                self.after(0, self._update_status)

                result = client.upload(q["job"])
                q["result"] = result
                q["status"] = "success" if result.success else "error"

                if i < len(items):
                    icon = "✓" if result.success else "✗"
                    msg  = result.torrent_url or result.message
                    self.tree.set(items[i], "status", icon)
                    self.tree.set(items[i], "result", msg[:60])
                    tag = "success" if result.success else "error"
                    self.tree.item(items[i], tags=(tag,))

                self.after(0, self._update_status)
                self.log(f"[QUEUE] {q['job'].title} → {'OK' if result.success else result.message}")

        threading.Thread(target=_run, daemon=True).start()

    def _update_status(self):
        total   = len(self._queue)
        ok      = sum(1 for q in self._queue if q["status"] == "success")
        err     = sum(1 for q in self._queue if q["status"] == "error")
        pending = sum(1 for q in self._queue if q["status"] == "pending")
        self.status_lbl.configure(
            text=f"{total} total  •  {ok} succès  •  {err} erreurs  •  {pending} en attente")


# ═══════════════════════════════════════════════════════════════════════════════
# Onglet Historique
# ═══════════════════════════════════════════════════════════════════════════════

class HistoryTab(tk.Frame):
    def __init__(self, parent, config: Config):
        super().__init__(parent, bg=BG2)
        self.config = config
        self._log_lines = []
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=BG2, padx=12, pady=8)
        top.pack(fill="x")
        mk_label(top, "JOURNAL D'ACTIVITÉ",
                 fg=TEXT2, font=("Segoe UI Semibold", 9)).pack(side="left")
        mk_btn(top, "🗑 Effacer", self._clear, small=True,
               danger=True).pack(side="right", padx=2)
        mk_btn(top, "💾 Exporter", self._export, small=True).pack(side="right", padx=2)

        self.log_text = tk.Text(self, bg=BG3, fg=TEXT,
                                 font=FONT_MONO, relief="flat",
                                 state="disabled", wrap="none",
                                 highlightthickness=0,
                                 padx=10, pady=8)
        vsb = ttk.Scrollbar(self, orient="vertical",  command=self.log_text.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.log_text.xview)
        self.log_text.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.log_text.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        self.log_text.tag_config("ok",      foreground=SUCCESS)
        self.log_text.tag_config("err",     foreground=ERROR)
        self.log_text.tag_config("warn",    foreground=WARNING)
        self.log_text.tag_config("info",    foreground=ACCENT)
        self.log_text.tag_config("muted",   foreground=TEXT2)

    def append(self, message: str):
        ts   = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}]  {message}\n"
        self._log_lines.append(line)

        tag = "muted"
        if "[UPLOAD OK]" in message or "✓" in message:
            tag = "ok"
        elif "ERREUR" in message or "✗" in message or "[ERROR]" in message:
            tag = "err"
        elif "WARN" in message or "⚠" in message:
            tag = "warn"
        elif "[INFO]" in message:
            tag = "info"

        self.log_text.configure(state="normal")
        self.log_text.insert("end", line, tag)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear(self):
        self._log_lines.clear()
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _export(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Texte", "*.txt"), ("Tous", "*.*")],
            initialfile=f"c411_log_{datetime.now():%Y%m%d_%H%M%S}.txt",
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.writelines(self._log_lines)
            messagebox.showinfo("Export", f"Journal exporté :\n{path}")


# ═══════════════════════════════════════════════════════════════════════════════
# Onglet Brouillons (Drafts)
# ═══════════════════════════════════════════════════════════════════════════════

class DraftsTab(tk.Frame):
    def __init__(self, parent, config: Config, log_fn=None):
        super().__init__(parent, bg=BG2)
        self.config = config
        self.log = log_fn or print
        self._drafts = []
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=BG2, padx=12, pady=8)
        top.pack(fill="x")
        mk_label(top, "BROUILLONS C411",
                 fg=TEXT2, font=("Segoe UI Semibold", 9)).pack(side="left")
        mk_btn(top, "🔄 Rafraîchir", self._load_drafts,
               small=True, accent=True).pack(side="right", padx=2)
        mk_btn(top, "🗑 Supprimer", self._delete_draft,
               small=True, danger=True).pack(side="right", padx=2)

        cols = ("id", "title", "category", "updated")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                  selectmode="browse",
                                  style="Dark.Treeview")
        for col, w, label in [
            ("id",       60,  "ID"),
            ("title",    320, "Titre"),
            ("category", 100, "Catégorie"),
            ("updated",  150, "Modifié le"),
        ]:
            self.tree.heading(col, text=label)
            self.tree.column(col, width=w, minwidth=40)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        self.status_lbl = mk_label(self, "Cliquez sur Rafraîchir pour charger les brouillons.", fg=TEXT2)
        self.status_lbl.pack(anchor="w", padx=12, pady=4)

    def _load_drafts(self):
        key = self.config.get("c411_api_key", "")
        if not key:
            messagebox.showwarning("Clé API", "Configurez votre clé API C411.")
            return
        self.status_lbl.configure(text="Chargement...", fg=TEXT2)
        self.update()

        def _run():
            try:
                import requests as req
                r = req.get("https://c411.org/api/user/drafts",
                            headers={"Authorization": f"Bearer {key}"},
                            timeout=15)
                if r.status_code == 200:
                    self._drafts = r.json().get("data", r.json()
                                                if isinstance(r.json(), list) else [])
                    self.after(0, self._populate_drafts)
                else:
                    self.after(0, lambda: self.status_lbl.configure(
                        text=f"✗ HTTP {r.status_code}", fg=ERROR))
            except Exception as e:
                self.after(0, lambda: self.status_lbl.configure(
                    text=f"✗ {e}", fg=ERROR))

        threading.Thread(target=_run, daemon=True).start()

    def _populate_drafts(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for d in self._drafts:
            self.tree.insert("", "end", iid=str(d.get("id", "")),
                              values=(
                                  d.get("id", ""),
                                  d.get("title", "")[:60],
                                  d.get("categoryId", ""),
                                  d.get("updatedAt", d.get("createdAt", ""))[:16],
                              ))
        self.status_lbl.configure(
            text=f"✓ {len(self._drafts)} brouillon(s) — max 15", fg=SUCCESS)

    def _delete_draft(self):
        sel = self.tree.selection()
        if not sel:
            return
        draft_id = sel[0]
        if not messagebox.askyesno("Supprimer", f"Supprimer le brouillon #{draft_id} ?"):
            return
        key = self.config.get("c411_api_key", "")

        def _run():
            try:
                import requests as req
                r = req.delete(f"https://c411.org/api/user/drafts/{draft_id}",
                               headers={"Authorization": f"Bearer {key}"},
                               timeout=10)
                if r.status_code in (200, 204):
                    self.after(0, self._load_drafts)
                else:
                    self.after(0, lambda: messagebox.showerror(
                        "Erreur", f"HTTP {r.status_code}"))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Erreur", str(e)))

        threading.Thread(target=_run, daemon=True).start()


# ═══════════════════════════════════════════════════════════════════════════════
# Fenêtre principale
# ═══════════════════════════════════════════════════════════════════════════════

def _ask_string(parent, title, prompt) -> tuple[str, bool]:
    """Mini-dialogue de saisie."""
    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.configure(bg=BG2)
    dlg.resizable(False, False)
    dlg.grab_set()

    mk_label(dlg, prompt, fg=TEXT).pack(padx=20, pady=(16, 4))
    var = tk.StringVar()
    e = mk_entry(dlg, textvariable=var, width=50)
    e.pack(padx=20, pady=4, ipady=4)
    e.focus_set()

    result = [("", False)]

    def _ok():
        result[0] = (var.get(), True)
        dlg.destroy()

    def _cancel():
        dlg.destroy()

    btn_frame = tk.Frame(dlg, bg=BG2)
    btn_frame.pack(pady=(4, 16))
    mk_btn(btn_frame, "OK", _ok, accent=True).pack(side="left", padx=4)
    mk_btn(btn_frame, "Annuler", _cancel).pack(side="left", padx=4)

    dlg.bind("<Return>", lambda e: _ok())
    dlg.bind("<Escape>", lambda e: _cancel())
    dlg.wait_window()
    return result[0]


# ═══════════════════════════════════════════════════════════════════════════════
# Onglet Générateur de noms
# ═══════════════════════════════════════════════════════════════════════════════

class NamerTab(tk.Frame):
    """
    Onglet intégré de génération de nom C411.
    Le bouton '→ Utiliser dans Upload' pré-remplit le champ Titre de l'onglet Upload.
    """

    def __init__(self, parent, on_name_generated=None, **kw):
        super().__init__(parent, bg=BG2, **kw)
        self._on_generated = on_name_generated
        self._field_vars = {}
        self._current_cat = "film"

        if not NAMER_OK:
            tk.Label(self,
                     text="⚠  c411_namer.py introuvable.\nPlacez-le dans le même dossier que c411_uploader_gui.py.",
                     bg=BG2, fg=WARNING, font=FONT_UI, justify="center"
                     ).pack(expand=True)
            return

        self._build_ui()

    # ── UI principale ─────────────────────────────────────────────────────────
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        # En-tête
        hdr = tk.Frame(self, bg=BG2)
        hdr.grid(row=0, column=0, sticky="we", padx=16, pady=(12, 4))
        tk.Label(hdr, text="✏️  Générateur de nom de release",
                 font=FONT_TITLE, fg=ACCENT, bg=BG2).pack(side="left")
        tk.Label(hdr, text="Conforme à la nomenclature officielle c411.org",
                 font=FONT_SMALL, fg=TEXT2, bg=BG2).pack(side="left", padx=(12, 0))

        mk_sep(self).grid(row=1, column=0, sticky="we", padx=8, pady=(0, 8))

        # Sélecteur catégorie
        sel_frame = tk.Frame(self, bg=BG2)
        sel_frame.grid(row=2, column=0, sticky="we", padx=16, pady=(0, 8))

        mk_label(sel_frame, "Catégorie :", fg=TEXT2, font=FONT_UI).pack(side="left", padx=(0, 8))

        self._cat_var = tk.StringVar()
        cat_labels = list(NAMER_CATEGORIES.keys())
        self._cat_var.set(cat_labels[0])

        cat_combo = ttk.Combobox(sel_frame, textvariable=self._cat_var,
                                  values=cat_labels, font=FONT_UI,
                                  width=38, state="readonly")
        cat_combo.pack(side="left")
        cat_combo.bind("<<ComboboxSelected>>", self._on_cat_change)

        # Zone scrollable des champs
        scroll_outer = tk.Frame(self, bg=BG2)
        scroll_outer.grid(row=3, column=0, sticky="nswe", padx=8)
        scroll_outer.columnconfigure(0, weight=1)
        scroll_outer.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(scroll_outer, bg=BG2, highlightthickness=0)
        vsb = ttk.Scrollbar(scroll_outer, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=vsb.set)

        self._fields_frame = tk.Frame(self._canvas, bg=BG2)
        self._fields_frame.columnconfigure(1, weight=1)

        self._win_id = self._canvas.create_window(
            (0, 0), window=self._fields_frame, anchor="nw")

        self._fields_frame.bind("<Configure>", self._on_frame_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self._canvas.bind_all("<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-1*(e.delta/120)), "units"))

        self._canvas.grid(row=0, column=0, sticky="nswe")
        vsb.grid(row=0, column=1, sticky="ns")

        # Barre boutons + résultat
        bottom = tk.Frame(self, bg=BG3)
        bottom.grid(row=4, column=0, sticky="we", padx=0, pady=0)
        bottom.columnconfigure(1, weight=1)

        mk_btn(bottom, "⚡  Générer", self._on_generate, accent=True
               ).grid(row=0, column=0, padx=(12, 4), pady=8)
        mk_btn(bottom, "🗑 Effacer", self._clear_result
               ).grid(row=0, column=1, sticky="w", padx=4, pady=8)

        # Résultat
        res_inner = tk.Frame(bottom, bg=BG3)
        res_inner.grid(row=0, column=2, sticky="e", padx=8)

        mk_label(res_inner, "Nom :", fg=TEXT2).pack(side="left", padx=(0, 6))

        self._result_var = tk.StringVar()
        res_entry = tk.Entry(res_inner, textvariable=self._result_var,
                             bg=BG, fg=SUCCESS,
                             font=("Consolas", 10, "bold"),
                             relief="flat", state="readonly",
                             readonlybackground=BG,
                             width=52,
                             highlightthickness=1,
                             highlightbackground=BORDER,
                             highlightcolor=ACCENT)
        res_entry.pack(side="left", ipady=4)

        mk_btn(res_inner, "📋", self._copy_result, small=True
               ).pack(side="left", padx=(4, 0))

        if self._on_generated:
            mk_btn(res_inner, "→ Upload", self._use_result,
                   accent=True, small=True
                   ).pack(side="left", padx=(4, 8))

        # Barre d'avertissements
        self._warn_var = tk.StringVar()
        self._warn_bar = tk.Label(self, textvariable=self._warn_var,
                                   bg=BG2, fg=WARNING,
                                   font=FONT_SMALL, anchor="w",
                                   wraplength=900, justify="left")
        self._warn_bar.grid(row=5, column=0, sticky="we", padx=16, pady=(2, 8))

        # Charger les champs initiaux
        self._on_cat_change()

    def _on_frame_configure(self, event=None):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self._canvas.itemconfig(self._win_id, width=event.width)

    # ── Changement de catégorie ───────────────────────────────────────────────
    def _on_cat_change(self, event=None):
        for w in self._fields_frame.winfo_children():
            w.destroy()
        self._field_vars = {}
        cat_key = NAMER_CATEGORIES.get(self._cat_var.get(), "film")
        self._current_cat = cat_key
        self._build_fields(cat_key)
        self._result_var.set("")
        self._warn_var.set("")

    # ── Widgets helpers locaux ────────────────────────────────────────────────
    def _lbl(self, row, text):
        tk.Label(self._fields_frame, text=text,
                 bg=BG2, fg=TEXT2, font=FONT_SMALL,
                 anchor="e", width=22
                 ).grid(row=row, column=0, sticky="e", padx=(8, 6), pady=3)

    def _entry(self, row, label, default="", width=36):
        self._lbl(row, label)
        var = tk.StringVar(value=default)
        mk_entry(self._fields_frame, textvariable=var, width=width
                 ).grid(row=row, column=1, sticky="we", padx=(0, 16), pady=3)
        return var

    def _combo(self, row, label, values, default="", width=34):
        self._lbl(row, label)
        var = tk.StringVar(value=default)
        cb = ttk.Combobox(self._fields_frame, textvariable=var,
                          values=values, font=FONT_UI, width=width)
        cb.grid(row=row, column=1, sticky="we", padx=(0, 16), pady=3)
        return var

    def _spin(self, row, label, from_=1, to=99, default=1):
        self._lbl(row, label)
        var = tk.IntVar(value=default)
        sb = tk.Spinbox(self._fields_frame, textvariable=var,
                        from_=from_, to=to,
                        bg=BG3, fg=TEXT, buttonbackground=BG4,
                        insertbackground=ACCENT,
                        font=FONT_UI, relief="flat", width=8)
        sb.grid(row=row, column=1, sticky="w", padx=(0, 16), pady=3)
        return var

    def _check(self, row, label, default=False):
        self._lbl(row, label)
        var = tk.BooleanVar(value=default)
        tk.Checkbutton(self._fields_frame, variable=var,
                       bg=BG2, fg=TEXT2,
                       activebackground=BG2,
                       selectcolor=BG3
                       ).grid(row=row, column=1, sticky="w", padx=(0, 16), pady=3)
        return var

    # ── Construction des champs selon catégorie ───────────────────────────────
    def _build_fields(self, cat: str):
        v = self._field_vars

        def video_tech(start):
            v["langue"]        = self._combo(start,   "Langue",              LANGUES,       "MULTI")
            v["resolution"]    = self._combo(start+1, "Résolution",          RESOLUTIONS,   "1080p")
            v["source"]        = self._combo(start+2, "Source",              SOURCES,       "WEB-DL")
            v["source_qualif"] = self._combo(start+3, "Qualif. (opt.)",      [""]+SOURCES_QUALIF, "")
            v["hdr"]           = self._combo(start+4, "HDR / Profil (opt.)", HDR_PROFILS,   "")
            v["codec_audio"]   = self._combo(start+5, "Codec audio",         CODEC_AUDIO,   "EAC3")
            v["canaux"]        = self._combo(start+6, "Canaux",              CANAUX_AUDIO,  "5.1")
            v["codec_video"]   = self._combo(start+7, "Codec vidéo",         CODEC_VIDEO,   "H265")
            v["team"]          = self._entry(start+8, "TEAM  (NOTAG si inconnu)", "NOTAG", 18)

        MODIFS = ["", "PROPER", "REPACK", "CUSTOM", "IMAX", "UNRATED",
                  "EXTENDED", "THEATRICAL", "DIRECTORS.CUT", "UNCENSORED"]

        if cat == "film":
            v["titre"] = self._entry(0, "Titre *")
            v["annee"] = self._entry(1, "Année",  "", 8)
            v["modif"] = self._combo(2, "Modificateur (opt.)", MODIFS, "")
            video_tech(3)

        elif cat == "collection":
            v["titre"]       = self._entry(0, "Titre collection *")
            v["annee_debut"] = self._entry(1, "Année début", "", 8)
            v["annee_fin"]   = self._entry(2, "Année fin",   "", 8)
            video_tech(3)

        elif cat == "doc":
            v["titre"] = self._entry(0, "Titre *")
            v["annee"] = self._entry(1, "Année", "", 8)
            video_tech(2)

        elif cat == "concert":
            v["titre"] = self._entry(0, "Titre (Artiste.Événement) *")
            v["annee"] = self._entry(1, "Année", "", 8)
            video_tech(2)

        elif cat == "emission_tv":
            v["titre"]   = self._entry(0, "Nom émission *")
            v["saison"]  = self._spin(1,  "Saison",  1, 99, 1)
            v["episode"] = self._spin(2,  "Épisode", 1, 99, 1)
            v["date"]    = self._entry(3, "Date (JJ.MM.AAAA)", "", 14)
            video_tech(4)

        elif cat == "serie_ep":
            v["titre"]   = self._entry(0, "Nom série *")
            v["annee"]   = self._entry(1, "Année (si homonyme)", "", 8)
            v["saison"]  = self._spin(2,  "Saison",  1, 30, 1)
            v["episode"] = self._spin(3,  "Épisode", 1, 99, 1)
            video_tech(4)

        elif cat == "serie_saison":
            v["titre"]  = self._entry(0, "Nom série *")
            v["annee"]  = self._entry(1, "Année (si homonyme)", "", 8)
            v["saison"] = self._spin(2,  "Saison", 1, 30, 1)
            v["modif"]  = self._combo(3, "Modificateur (opt.)", MODIFS, "")
            video_tech(4)

        elif cat == "serie_multi_saisons":
            v["titre"]        = self._entry(0, "Nom série *")
            v["annee"]        = self._entry(1, "Année (si homonyme)", "", 8)
            v["saison_debut"] = self._spin(2,  "Saison début", 1, 30, 1)
            v["saison_fin"]   = self._spin(3,  "Saison fin",   2, 30, 3)
            video_tech(4)

        elif cat == "serie_integrale":
            v["titre"] = self._entry(0, "Nom série *")
            v["annee"] = self._entry(1, "Année (opt.)", "", 8)
            video_tech(2)

        elif cat == "musique":
            v["artiste"]           = self._entry(0, "Artiste / Groupe *")
            v["album"]             = self._entry(1, "Album *")
            v["annee"]             = self._entry(2, "Année", "", 8)
            v["codec_audio_music"] = self._combo(3, "Format audio",  FORMATS_AUDIO_MUSIC, "FLAC")
            v["bitrate"]           = self._combo(4, "Bitrate",
                                         ["","320kbps","256kbps","192kbps","128kbps","VBR.V0"], "")
            v["frequence"]         = self._combo(5, "Fréquence",
                                         ["","44.1kHz","48kHz","96kHz","192kHz"], "44.1kHz")
            v["bits"]              = self._combo(6, "Profondeur",
                                         ["","16bit","24bit","32bit"], "16bit")
            v["team"]              = self._entry(7, "TEAM  (-NOTAG)", "NOTAG", 18)

        elif cat == "jeu_pc":
            v["titre"]        = self._entry(0, "Nom du jeu / appli *")
            v["version"]      = self._entry(1, "Version  (ex: v1.2.3)", "", 20)
            v["os_jeu"]       = self._combo(2, "OS",       OS_JEUX, "WIN x64")
            v["langue_jeu"]   = self._combo(3, "Langue",   ["MULTI","FR","EN","MULTI FR"], "MULTI")
            v["type_release"] = self._combo(4, "Type release",
                                    ["","Crack","Précracké","Portable","GOG",
                                     "DRM FREE","Patch","ISO","Repack"], "")
            v["team"]         = self._entry(5, "TEAM (opt.)", "", 18)

        elif cat == "jeu_console":
            v["console"]    = self._combo(0, "Console",   CONSOLES, "PS5")
            v["titre"]      = self._entry(1, "Titre du jeu *")
            v["version"]    = self._entry(2, "Version  (ex: v1.02)", "", 16)
            v["ps_id"]      = self._entry(3, "ID PS  (PPSA/CUSA)  PS4/PS5", "", 16)
            v["firmware"]   = self._entry(4, "Firmware requis  (PS5)", "", 12)
            v["region"]     = self._combo(5, "Région",    REGIONS, "EUR")
            v["langue_jeu"] = self._combo(6, "Langue",    ["MULTI","FR","EN"], "MULTI")
            v["conteneur"]  = self._combo(7, "Conteneur",
                                  ["ISO","NSP","XCi","WUA","PKG","ZIP"], "ISO")
            v["team"]       = self._entry(8, "TEAM (opt.)", "", 18)

        elif cat == "ebook_unique":
            v["titre"]        = self._entry(0, "Titre *")
            v["auteur"]       = self._entry(1, "Auteur *")
            v["langue_ebook"] = self._combo(2, "Langue",  ["FR","FRENCH","EN","MULTI"], "FR")
            v["format_ebook"] = self._combo(3, "Format",  FORMATS_EBOOK, "PDF")
            v["team"]         = self._entry(4, "TEAM  (-NOTAG)", "NOTAG", 18)

        elif cat == "ebook_serie":
            v["titre"]        = self._entry(0, "Titre de la série *")
            v["tome"]         = self._entry(1, "Numéro  (ex: T01)", "", 16)
            v["auteur"]       = self._entry(2, "Auteur *")
            v["annee"]        = self._entry(3, "Année (opt.)", "", 8)
            v["langue_ebook"] = self._combo(4, "Langue",  ["FR","FRENCH","EN","MULTI"], "FR")
            v["format_ebook"] = self._combo(5, "Format",  FORMATS_EBOOK, "PDF")
            v["team"]         = self._entry(6, "TEAM  (-NOTAG)", "NOTAG", 18)

        elif cat == "ebook_pack":
            v["titre"]        = self._entry(0, "Titre *")
            v["pack_type"]    = self._combo(1, "Type pack",
                                    ["PACK","INTEGRALE","ANTHOLOGIE"], "PACK")
            v["contenu"]      = self._entry(2, "Contenu  (ex: T01 à T07)", "", 24)
            v["annee"]        = self._entry(3, "Année (opt.)", "", 10)
            v["langue_ebook"] = self._combo(4, "Langue",  ["FR","FRENCH","EN","MULTI"], "FR")
            v["format_ebook"] = self._combo(5, "Format",
                                    ["PDF","EPUB","CBZ","CBR","PDF & CBZ"], "PDF")
            v["team"]         = self._entry(6, "TEAM  (-NOTAG)", "NOTAG", 18)

        elif cat == "gps":
            v["marque"]  = self._entry(0, "Marque / Éditeur *")
            v["zone"]    = self._entry(1, "Zone  (ex: Europe)", "Europe", 24)
            v["annee"]   = self._entry(2, "Année / Version", "", 16)
            v["support"] = self._entry(3, "Support GPS  (ex: GARMIN)", "", 24)

        elif cat == "imprimante3d":
            v["titre"]     = self._entry(0, "Nom du modèle *")
            v["source"]    = self._entry(1, "Source  (ex: Thingiverse)", "", 24)
            v["format_3d"] = self._entry(2, "Format(s)  (ex: STL-OBJ-BLEND)", "STL", 20)
            v["is_pack"]   = self._check(3, "Pack ?", False)

    # ── Actions ───────────────────────────────────────────────────────────────
    def _on_generate(self):
        fields = {}
        for key, var in self._field_vars.items():
            try:
                fields[key] = var.get()
            except Exception:
                fields[key] = ""

        name, warnings = generate_name(self._current_cat, fields)
        self._result_var.set(name)

        if warnings:
            self._warn_var.set("⚠  " + "   |   ".join(warnings))
            self._warn_bar.config(fg=WARNING)
        else:
            self._warn_var.set("✓  Nom généré avec succès")
            self._warn_bar.config(fg=SUCCESS)
            self.after(3000, lambda: self._warn_var.set(""))

    def _clear_result(self):
        self._result_var.set("")
        self._warn_var.set("")

    def _copy_result(self):
        name = self._result_var.get()
        if not name:
            return
        self.clipboard_clear()
        self.clipboard_append(name)
        self._warn_var.set("📋  Copié dans le presse-papier !")
        self._warn_bar.config(fg=ACCENT)
        self.after(2000, lambda: self._warn_var.set(""))

    def _use_result(self):
        name = self._result_var.get()
        if name and self._on_generated:
            self._on_generated(name)
            self._warn_var.set(f"✓  Titre transféré → onglet Upload")
            self._warn_bar.config(fg=SUCCESS)
            self.after(2000, lambda: self._warn_var.set(""))


class C411UploaderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("C411 Uploader")
        self.configure(bg=BG)
        self.config_obj = Config()
        geom = self.config_obj.get("window_geometry", "1200x800")
        self.geometry(geom)
        self.minsize(900, 600)

        apply_ttk_styles(self)
        self._build_ui()
        self._check_requests()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        # ── Header ────────────────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=BG, pady=0)
        hdr.pack(fill="x", padx=16, pady=(12, 0))

        tk.Label(hdr, text="C411", font=("Segoe UI Black", 20),
                 fg=ACCENT, bg=BG).pack(side="left")
        tk.Label(hdr, text=" Uploader", font=("Segoe UI", 13),
                 fg=TEXT2, bg=BG).pack(side="left", pady=2)
        tk.Label(hdr, text="v1.0", font=FONT_SMALL, fg=BG,
                 bg=ACCENT2, padx=6, pady=2).pack(side="right")

        mk_sep(self).pack(fill="x", padx=16, pady=(8, 0))

        # ── Notebook ──────────────────────────────────────────────────────────
        self.notebook = ttk.Notebook(self, style="TNotebook")
        self.notebook.pack(fill="both", expand=True,
                           padx=8, pady=(8, 4))

        def _log(msg):
            self.history_tab.append(msg)

        self.upload_tab   = UploadTab(self.notebook,
                                       self.config_obj, log_fn=_log)
        self.queue_tab    = QueueTab(self.notebook,
                                      self.config_obj, log_fn=_log)
        self.drafts_tab   = DraftsTab(self.notebook,
                                       self.config_obj, log_fn=_log)
        self.history_tab  = HistoryTab(self.notebook, self.config_obj)
        self.settings_tab = SettingsTab(self.notebook, self.config_obj,
                                         on_save=self._on_settings_saved)
        self.namer_tab    = NamerTab(self.notebook,
                                     on_name_generated=self._on_name_generated)
        self.nfo_tab      = NfoTab(self.notebook,
                                    on_nfo_saved=self._on_nfo_saved) \
                            if NFO_OK else tk.Frame(self.notebook, bg=BG2)

        self.notebook.add(self.upload_tab,   text="  🚀 Upload  ")
        self.notebook.add(self.queue_tab,    text="  📋 File d'attente  ")
        self.notebook.add(self.drafts_tab,   text="  📝 Brouillons  ")
        self.notebook.add(self.history_tab,  text="  📜 Historique  ")
        self.notebook.add(self.namer_tab,    text="  ✏️ Nommage  ")
        self.notebook.add(self.nfo_tab,      text="  📄 NFO  ")
        self.notebook.add(self.settings_tab, text="  ⚙️ Paramètres  ")

        # ── Status bar ────────────────────────────────────────────────────────
        sbar = tk.Frame(self, bg=BG3, height=22)
        sbar.pack(fill="x", side="bottom")
        sbar.pack_propagate(False)

        self.status_var = tk.StringVar(value="Prêt.")
        tk.Label(sbar, textvariable=self.status_var,
                 font=FONT_SMALL, fg=TEXT2, bg=BG3,
                 anchor="w").pack(side="left", padx=10)

        api_key = self.config_obj.get("c411_api_key", "")
        api_status = "🔑 Clé API configurée" if api_key else "⚠ Clé API manquante"
        tk.Label(sbar, text=api_status, font=FONT_SMALL,
                 fg=SUCCESS if api_key else WARNING,
                 bg=BG3).pack(side="right", padx=10)

    def _check_requests(self):
        try:
            import requests
        except ImportError:
            messagebox.showwarning(
                "Dépendance manquante",
                "La bibliothèque 'requests' n'est pas installée.\n\n"
                "Lancez dans un terminal :\n"
                "    pip install requests\n\n"
                "Les fonctions réseau seront désactivées jusqu'à l'installation."
            )

    def _on_settings_saved(self):
        self.status_var.set("✓ Configuration sauvegardée")
        self.history_tab.append("[INFO] Configuration sauvegardée.")

    def _on_name_generated(self, name: str):
        """Callback appelé depuis NamerTab — pré-remplit le titre dans UploadTab."""
        self.upload_tab._title_var.set(name)
        self.notebook.select(self.upload_tab)
        self.status_var.set(f"✓ Titre importé depuis le générateur : {name[:60]}")

    def _on_nfo_saved(self, nfo_path: str):
        """Callback appelé depuis NfoTab — pré-remplit le champ NFO dans UploadTab."""
        self.upload_tab._nfo_var.set(nfo_path)
        self.notebook.select(self.upload_tab)
        self.status_var.set(f"✓ NFO importé depuis le générateur : {Path(nfo_path).name}")

    def _on_close(self):
        self.config_obj.set("window_geometry", self.geometry())
        self.config_obj.save()
        self.destroy()


# ═══════════════════════════════════════════════════════════════════════════════
# Entry point
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = C411UploaderApp()
    app.mainloop()
