"""
c411_namer.py — Générateur de noms C411 conforme à la nomenclature officielle
Couvre : Films/Vidéos, Séries, Audio, Jeux/Apps, eBook, GPS, Imprimante 3D
Usage standalone : python c411_namer.py
Intégration GUI  : from c411_namer import C411NamerFrame, generate_name
"""

import re
import unicodedata
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional


# ══════════════════════════════════════════════════════════════════════════════
#  UTILITAIRES
# ══════════════════════════════════════════════════════════════════════════════

def remove_accents(text: str) -> str:
    """Supprime les accents et caractères non-ASCII (règle C411)."""
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_text = nfkd.encode("ascii", "ignore").decode("ascii")
    return ascii_text

def to_dot(text: str) -> str:
    """Remplace espaces, tirets et underscores par des points."""
    text = text.strip()
    text = re.sub(r"[\s\-_]+", ".", text)
    text = re.sub(r"\.{2,}", ".", text)
    return text

def sanitize(text: str) -> str:
    """Supprime accents + normalise séparateurs."""
    return to_dot(remove_accents(text))

def fmt_season(n: int) -> str:
    return f"S{n:02d}"

def fmt_episode(n: int) -> str:
    return f"E{n:02d}"


# ══════════════════════════════════════════════════════════════════════════════
#  RÉFÉRENTIELS
# ══════════════════════════════════════════════════════════════════════════════

LANGUES = [
    "MULTI", "MULTi", "VFF", "TRUEFRENCH", "FRENCH", "VF2", "VFQ",
    "VOSTFR", "VO", "VOF", "VFI", "MULTI.VFF", "MULTI.TRUEFRENCH",
    "MULTI.VF2", "MULTI.VFQ",
]

RESOLUTIONS = ["576p", "720p", "1080p", "2160p", "4K", "7K"]

SOURCES = [
    "BluRay", "UHD.BluRay", "WEB-DL", "WEBRip", "WEB", "DVDRip",
    "HDTV", "BDRip", "REMUX", "BDMV", "ISO",
]

SOURCES_QUALIF = ["REMUX", "BDMV", "ISO"]  # variantes après source

HDR_PROFILS = [
    "", "HDR10", "HDR10PLUS", "DV", "DV.HDR10", "DV.HDR10PLUS",
    "DV.TrueHD", "4KLight", "HDLight",
]

CODEC_AUDIO = [
    "AAC", "AC3", "EAC3", "DTS", "DTS.HD.MA", "DTS.HD", "TrueHD",
    "TrueHD.Atmos", "EAC3.Atmos", "FLAC", "MP3",
]

CANAUX_AUDIO = ["", "2.0", "5.1", "7.1", "Atmos"]

CODEC_VIDEO = [
    "x264", "x265", "H264", "H265", "HEVC", "AVC", "AV1", "MPEG2",
]

FORMATS_AUDIO_MUSIC = [
    "FLAC", "MP3", "AAC", "OGG", "ALAC", "WAV", "OPUS",
]

FORMATS_EBOOK = [
    "PDF", "EPUB", "MOBI", "CBR", "CBZ", "AZW3",
]

OS_JEUX = ["WIN x64", "WIN x86", "MACOS", "MACOS-ARM", "LINUX", "MULTI"]

CONSOLES = ["PS4", "PS5", "SWITCH", "XBOX360", "XBOXONE", "WiiU", "3DS", "DS", "PSP", "PS3"]

REGIONS = ["EUR", "US", "JAP", "MULTI"]


# ══════════════════════════════════════════════════════════════════════════════
#  MOTEUR DE GÉNÉRATION
# ══════════════════════════════════════════════════════════════════════════════

def generate_name(category: str, fields: dict) -> tuple[str, list[str]]:
    """
    Génère le nom de release C411 et retourne (nom, liste_avertissements).
    category : 'film' | 'serie_ep' | 'serie_saison' | 'serie_multi_saisons' |
               'serie_integrale' | 'doc' | 'concert' | 'emission_tv' |
               'collection' | 'musique' | 'jeu_pc' | 'jeu_console' |
               'ebook_unique' | 'ebook_serie' | 'ebook_pack' | 'gps' | 'imprimante3d'
    fields  : dict de champs selon la catégorie
    """
    warnings = []
    f = {k: (v.strip() if isinstance(v, str) else v) for k, v in fields.items()}

    def req(key, label):
        if not f.get(key):
            warnings.append(f"Champ obligatoire manquant : {label}")
            return ""
        return sanitize(f[key])

    def opt(key, default=""):
        v = f.get(key, default)
        if isinstance(v, str):
            return sanitize(v) if v else ""
        return v

    def _team():
        t = f.get("team", "").strip()
        return sanitize(t) if t else "NOTAG"

    def _video_tech():
        """Bloc technique commun : Résolution.Source.[HDR].CodecAudio.[Canaux].CodecVidéo"""
        parts = []
        res = f.get("resolution", "")
        src = f.get("source", "")
        qualif = f.get("source_qualif", "")  # REMUX / BDMV / ISO
        hdr = f.get("hdr", "")
        audio = f.get("codec_audio", "")
        canaux = f.get("canaux", "")
        video = f.get("codec_video", "")

        if res:
            parts.append(res)
        if src:
            parts.append(src.replace(" ", "."))
        if qualif:
            parts.append(qualif)
        if hdr:
            parts.append(hdr.replace(" ", "."))
        if audio:
            a = audio.replace(" ", ".")
            if canaux:
                a += f".{canaux}"
            parts.append(a)
        if video:
            parts.append(video)
        return ".".join(filter(None, parts))

    # ── Films, Spectacle, Sport ───────────────────────────────────────────────
    if category == "film":
        titre = req("titre", "Titre")
        annee = opt("annee")
        modif = opt("modif")           # PROPER / REPACK / CUSTOM / IMAX
        langue = f.get("langue", "")
        tech = _video_tech()
        team = _team()

        parts = [titre]
        if annee:
            parts.append(annee)
        if modif:
            parts.append(modif)
        if langue:
            parts.append(langue)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Collection / Pack ─────────────────────────────────────────────────────
    elif category == "collection":
        titre = req("titre", "Titre")
        annee_debut = opt("annee_debut")
        annee_fin = opt("annee_fin")
        langue = f.get("langue", "")
        tech = _video_tech()
        team = _team()

        annees = ""
        if annee_debut and annee_fin:
            annees = f"{annee_debut}.{annee_fin}"
        elif annee_debut:
            annees = annee_debut

        parts = [titre, "COLLECTION"]
        if annees:
            parts.append(annees)
        if langue:
            parts.append(langue)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Documentaire ─────────────────────────────────────────────────────────
    elif category == "doc":
        titre = req("titre", "Titre")
        annee = opt("annee")
        langue = f.get("langue", "")
        tech = _video_tech()
        team = _team()

        parts = [titre]
        if annee:
            parts.append(annee)
        parts.append("DOC")
        if langue:
            parts.append(langue)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Concert / Clip ────────────────────────────────────────────────────────
    elif category == "concert":
        titre = req("titre", "Titre")
        annee = opt("annee")
        tech = _video_tech()
        team = _team()

        parts = [titre]
        if annee:
            parts.append(annee)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Émission TV ───────────────────────────────────────────────────────────
    elif category == "emission_tv":
        titre = req("titre", "Titre")
        saison = f.get("saison", 0)
        episode = f.get("episode", 0)
        date = opt("date")             # format DD.MM.YYYY ou YYYY.MM.DD
        langue = f.get("langue", "")
        tech = _video_tech()
        team = _team()

        se = fmt_season(int(saison)) + fmt_episode(int(episode))
        parts = [titre, se]
        if date:
            parts.append(date.replace("/", ".").replace("-", "."))
        if langue:
            parts.append(langue)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Série — Épisode ───────────────────────────────────────────────────────
    elif category == "serie_ep":
        titre = req("titre", "Titre")
        annee = opt("annee")           # obligatoire si homonyme
        saison = f.get("saison", 1)
        episode = f.get("episode", 1)
        langue = f.get("langue", "")
        tech = _video_tech()
        team = _team()

        se = fmt_season(int(saison)) + fmt_episode(int(episode))
        parts = [titre]
        if annee:
            parts.append(annee)
        parts.append(se)
        if langue:
            parts.append(langue)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Série — Saison unique ─────────────────────────────────────────────────
    elif category == "serie_saison":
        titre = req("titre", "Titre")
        annee = opt("annee")
        saison = f.get("saison", 1)
        langue = f.get("langue", "")
        tech = _video_tech()
        team = _team()
        modif = opt("modif")

        parts = [titre]
        if annee:
            parts.append(annee)
        parts.append(fmt_season(int(saison)))
        if modif:
            parts.append(modif)
        if langue:
            parts.append(langue)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Série — Pack multi-saisons ────────────────────────────────────────────
    elif category == "serie_multi_saisons":
        titre = req("titre", "Titre")
        annee = opt("annee")
        saison_debut = f.get("saison_debut", 1)
        saison_fin = f.get("saison_fin", 2)
        langue = f.get("langue", "")
        tech = _video_tech()
        team = _team()

        s_range = fmt_season(int(saison_debut)) + fmt_season(int(saison_fin))
        parts = [titre]
        if annee:
            parts.append(annee)
        parts.append(s_range)
        if langue:
            parts.append(langue)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Série — Intégrale ─────────────────────────────────────────────────────
    elif category == "serie_integrale":
        titre = req("titre", "Titre")
        annee = opt("annee")
        langue = f.get("langue", "")
        tech = _video_tech()
        team = _team()

        parts = [titre]
        if annee:
            parts.append(annee)
        parts.append("INTEGRALE")
        if langue:
            parts.append(langue)
        if tech:
            parts.append(tech)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Musique ───────────────────────────────────────────────────────────────
    elif category == "musique":
        artiste = req("artiste", "Artiste")
        album = req("album", "Album")
        annee = opt("annee")
        codec = f.get("codec_audio_music", "FLAC")
        bitrate = opt("bitrate")       # ex: 320kbps
        freq = opt("frequence")        # ex: 44.1kHz
        bits = opt("bits")             # ex: 16bit
        team = _team()

        codec_tag = codec
        if codec == "FLAC":
            details = ".".join(filter(None, [bits, freq]))
            if details:
                codec_tag = f"{codec}[{details}]"
        elif codec == "MP3" and bitrate:
            codec_tag = f"{codec}[{bitrate}]"
        elif bitrate:
            codec_tag = f"{codec}[{bitrate}]"

        parts = [artiste, album]
        if annee:
            parts.append(annee)
        parts.append(codec_tag)
        name = ".".join(filter(None, parts)) + f"-{team}"

    # ── Jeu PC / App ─────────────────────────────────────────────────────────
    elif category == "jeu_pc":
        titre_raw = f.get("titre", "").strip()
        if not titre_raw:
            warnings.append("Champ obligatoire manquant : Titre")
        version = opt("version")
        os_val = f.get("os_jeu", "")
        langue = f.get("langue_jeu", "MULTI")
        type_rel = f.get("type_release", "")   # Crack / Portable / GOG / DRM FREE / Patch
        team = f.get("team", "").strip()

        # Les jeux PC ne sont PAS soumis au principe d'uniformité typographique
        nom = titre_raw
        if version:
            nom += f" {version}"
        tags = " ".join(filter(None, [os_val, langue, type_rel]))
        if tags:
            nom += f" [{tags}]"
        if team:
            nom += f"-{team}"
        name = nom

    # ── Jeu console ───────────────────────────────────────────────────────────
    elif category == "jeu_console":
        console = f.get("console", "")
        titre_raw = f.get("titre", "").strip()
        if not titre_raw:
            warnings.append("Champ obligatoire manquant : Titre")
        version = opt("version")
        region = f.get("region", "EUR")
        langue = f.get("langue_jeu", "MULTI")
        conteneur = f.get("conteneur", "ISO")
        team = f.get("team", "").strip()

        # PS4/PS5 : ID obligatoire
        ps_id = f.get("ps_id", "").strip()
        firmware = f.get("firmware", "").strip()

        nom = titre_raw
        if version:
            nom += f" ({version})"
        if console in ("PS4", "PS5") and firmware:
            nom += f" {firmware}"
        nom += f" [{region} - {langue}]"
        if console in ("PS4", "PS5") and ps_id:
            nom += f"-{ps_id}"
        elif team:
            nom += f"-{team}"

        prefix = f"[{console}] " if console else ""
        name = prefix + nom

    # ── eBook titre unique ────────────────────────────────────────────────────
    elif category == "ebook_unique":
        titre = req("titre", "Titre")
        auteur = req("auteur", "Auteur")
        langue = opt("langue_ebook", "FR")
        ext = f.get("format_ebook", "PDF")
        team = _team()

        name = f"{titre}.{auteur}.{langue}.[{ext}]-{team}"

    # ── eBook membre d'une série ──────────────────────────────────────────────
    elif category == "ebook_serie":
        titre = req("titre", "Titre de la série")
        tome = opt("tome")             # ex: T01 / Tome.23
        auteur = req("auteur", "Auteur")
        annee = opt("annee")
        langue = opt("langue_ebook", "FR")
        ext = f.get("format_ebook", "PDF")
        team = _team()

        parts = [titre]
        if tome:
            parts.append(sanitize(tome))
        parts.append(auteur)
        if annee:
            parts.append(annee)
        parts.append(langue)
        name = ".".join(filter(None, parts)) + f".[{ext}]-{team}"

    # ── eBook pack ────────────────────────────────────────────────────────────
    elif category == "ebook_pack":
        titre = req("titre", "Titre")
        contenu = opt("contenu")       # ex: T01 à T07
        annee = opt("annee")
        langue = opt("langue_ebook", "FR")
        ext = f.get("format_ebook", "PDF")
        pack_type = f.get("pack_type", "PACK")  # PACK / INTEGRALE / ANTHOLOGIE
        team = _team()

        if pack_type == "INTEGRALE":
            name = f"{titre}.[INTEGRALE].{langue}.[{ext}]-{team}"
        elif pack_type == "ANTHOLOGIE":
            name = f"{titre}.[ANTHOLOGIE].{langue}.[{ext}]-{team}"
        else:
            parts = [titre]
            if contenu:
                parts.append(f"[{contenu}]")
            if annee:
                parts.append(annee)
            parts.append(langue)
            name = ".".join(filter(None, parts)) + f".[{ext}]-{team}"

    # ── GPS ───────────────────────────────────────────────────────────────────
    elif category == "gps":
        marque = req("marque", "Marque/éditeur")
        zone = opt("zone", "Europe")
        annee = opt("annee")
        support = opt("support")

        parts = [marque, zone]
        if annee:
            parts.append(annee)
        if support:
            parts.append(sanitize(support))
        name = ".".join(filter(None, parts))

    # ── Imprimante 3D ─────────────────────────────────────────────────────────
    elif category == "imprimante3d":
        nom = req("titre", "Nom du modèle")
        source = opt("source")
        fmt = opt("format_3d")   # ex: STL-OBJ-BLEND
        is_pack = f.get("is_pack", False)

        if is_pack:
            name = f"{nom}.{source}.[PACK].{fmt}" if source else f"{nom}.[PACK].{fmt}"
        else:
            name = f"{nom}.{source}.{fmt}" if source else f"{nom}.{fmt}"

    else:
        warnings.append(f"Catégorie inconnue : {category}")
        name = ""

    # Nettoyage final : doubles points
    name = re.sub(r"\.{2,}", ".", name)
    return name, warnings


# ══════════════════════════════════════════════════════════════════════════════
#  INTERFACE GRAPHIQUE TKINTER
# ══════════════════════════════════════════════════════════════════════════════

CATEGORIES = {
    "🎬 Film / Spectacle / Sport":   "film",
    "📦 Collection / Pack vidéo":    "collection",
    "📄 Documentaire":               "doc",
    "🎵 Concert / Clip":             "concert",
    "📺 Émission TV":                "emission_tv",
    "📺 Série — Épisode":            "serie_ep",
    "📺 Série — Saison unique":      "serie_saison",
    "📺 Série — Multi-saisons":      "serie_multi_saisons",
    "📺 Série — Intégrale":          "serie_integrale",
    "🎶 Musique":                    "musique",
    "🎮 Jeu PC / Application":       "jeu_pc",
    "🕹 Jeu Console":                "jeu_console",
    "📚 eBook — Titre unique":       "ebook_unique",
    "📚 eBook — Tome / Série":       "ebook_serie",
    "📚 eBook — Pack / Intégrale":   "ebook_pack",
    "🗺 GPS":                        "gps",
    "🖨 Imprimante 3D":              "imprimante3d",
}

STYLE = {
    "bg":         "#1e1e2e",
    "fg":         "#cdd6f4",
    "entry_bg":   "#313244",
    "entry_fg":   "#cdd6f4",
    "label_fg":   "#a6adc8",
    "accent":     "#89b4fa",
    "success":    "#a6e3a1",
    "warn":       "#f38ba8",
    "result_bg":  "#181825",
    "btn_bg":     "#89b4fa",
    "btn_fg":     "#1e1e2e",
    "select_bg":  "#45475a",
}


class LabeledWidget:
    """Helpers pour créer rapidement des widgets labelisés."""

    def __init__(self, parent, row, label, **kw):
        self.row = row
        lbl = tk.Label(parent, text=label, bg=STYLE["bg"], fg=STYLE["label_fg"],
                       font=("Consolas", 9), anchor="e")
        lbl.grid(row=row, column=0, sticky="e", padx=(8, 4), pady=3)

    @staticmethod
    def entry(parent, row, label, default="", width=36):
        LabeledWidget(parent, row, label)
        var = tk.StringVar(value=default)
        e = tk.Entry(parent, textvariable=var, bg=STYLE["entry_bg"], fg=STYLE["entry_fg"],
                     insertbackground=STYLE["fg"], font=("Consolas", 10),
                     relief="flat", width=width)
        e.grid(row=row, column=1, sticky="we", padx=(0, 8), pady=3)
        return var

    @staticmethod
    def combo(parent, row, label, values, default="", width=34):
        LabeledWidget(parent, row, label)
        var = tk.StringVar(value=default)
        cb = ttk.Combobox(parent, textvariable=var, values=values,
                          font=("Consolas", 10), width=width, state="normal")
        cb.grid(row=row, column=1, sticky="we", padx=(0, 8), pady=3)
        return var

    @staticmethod
    def spinbox(parent, row, label, from_=1, to=99, default=1, width=8):
        LabeledWidget(parent, row, label)
        var = tk.IntVar(value=default)
        sb = tk.Spinbox(parent, textvariable=var, from_=from_, to=to,
                        bg=STYLE["entry_bg"], fg=STYLE["entry_fg"],
                        buttonbackground=STYLE["select_bg"],
                        insertbackground=STYLE["fg"],
                        font=("Consolas", 10), relief="flat", width=width)
        sb.grid(row=row, column=1, sticky="w", padx=(0, 8), pady=3)
        return var

    @staticmethod
    def check(parent, row, label, default=False):
        LabeledWidget(parent, row, label)
        var = tk.BooleanVar(value=default)
        cb = tk.Checkbutton(parent, variable=var, bg=STYLE["bg"],
                            fg=STYLE["label_fg"], activebackground=STYLE["bg"],
                            selectcolor=STYLE["entry_bg"])
        cb.grid(row=row, column=1, sticky="w", padx=(0, 8), pady=3)
        return var


class C411NamerFrame(tk.Frame):
    """
    Widget Tkinter autonome — peut être intégré dans n'importe quelle fenêtre.
    Exemple d'intégration dans c411_uploader_gui.py :
        from c411_namer import C411NamerFrame
        namer = C411NamerFrame(notebook)
        notebook.add(namer, text="✏️ Nommage")
    """

    def __init__(self, parent, on_name_generated=None, **kw):
        """
        on_name_generated : callback(name: str) appelé quand un nom est généré.
                            Utile pour pré-remplir le champ "Titre" de l'onglet Upload.
        """
        super().__init__(parent, bg=STYLE["bg"], **kw)
        self._on_generated = on_name_generated
        self._fields_frame = None
        self._field_vars = {}
        self._build_ui()

    # ── Construction principale ───────────────────────────────────────────────
    def _build_ui(self):
        self.columnconfigure(0, weight=1)

        # Titre
        hdr = tk.Label(self, text="✏️  Générateur de nom C411",
                       bg=STYLE["bg"], fg=STYLE["accent"],
                       font=("Consolas", 13, "bold"))
        hdr.grid(row=0, column=0, sticky="w", padx=12, pady=(12, 4))

        sub = tk.Label(self,
                       text="Génère un nom conforme à la nomenclature officielle c411.org",
                       bg=STYLE["bg"], fg=STYLE["label_fg"],
                       font=("Consolas", 9))
        sub.grid(row=1, column=0, sticky="w", padx=12, pady=(0, 8))

        # Sélecteur de catégorie
        cat_frame = tk.Frame(self, bg=STYLE["bg"])
        cat_frame.grid(row=2, column=0, sticky="we", padx=8)

        tk.Label(cat_frame, text="Catégorie :", bg=STYLE["bg"],
                 fg=STYLE["label_fg"], font=("Consolas", 10, "bold")).pack(side="left", padx=(4, 6))

        self._cat_var = tk.StringVar()
        cat_labels = list(CATEGORIES.keys())
        self._cat_var.set(cat_labels[0])
        cat_combo = ttk.Combobox(cat_frame, textvariable=self._cat_var,
                                 values=cat_labels, font=("Consolas", 10),
                                 width=40, state="readonly")
        cat_combo.pack(side="left")
        cat_combo.bind("<<ComboboxSelected>>", self._on_cat_change)

        # Séparateur
        sep = tk.Frame(self, bg=STYLE["select_bg"], height=1)
        sep.grid(row=3, column=0, sticky="we", padx=8, pady=8)

        # Zone scrollable pour les champs
        container = tk.Frame(self, bg=STYLE["bg"])
        container.grid(row=4, column=0, sticky="nswe", padx=8)
        container.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)

        canvas = tk.Canvas(container, bg=STYLE["bg"], highlightthickness=0, height=340)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        self._scroll_frame = tk.Frame(canvas, bg=STYLE["bg"])

        self._scroll_frame.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self._scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>",
            lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))

        # Bouton générer
        sep2 = tk.Frame(self, bg=STYLE["select_bg"], height=1)
        sep2.grid(row=5, column=0, sticky="we", padx=8, pady=(8, 4))

        btn_frame = tk.Frame(self, bg=STYLE["bg"])
        btn_frame.grid(row=6, column=0, sticky="we", padx=8, pady=4)

        self._btn_gen = tk.Button(
            btn_frame, text="⚡  Générer le nom",
            command=self._on_generate,
            bg=STYLE["btn_bg"], fg=STYLE["btn_fg"],
            font=("Consolas", 11, "bold"),
            relief="flat", padx=16, pady=6, cursor="hand2"
        )
        self._btn_gen.pack(side="left", padx=4)

        btn_clear = tk.Button(
            btn_frame, text="🗑 Effacer",
            command=self._clear_result,
            bg=STYLE["select_bg"], fg=STYLE["fg"],
            font=("Consolas", 10), relief="flat",
            padx=10, pady=6, cursor="hand2"
        )
        btn_clear.pack(side="left", padx=4)

        # Zone résultat
        res_frame = tk.Frame(self, bg=STYLE["bg"])
        res_frame.grid(row=7, column=0, sticky="we", padx=8, pady=(4, 2))
        res_frame.columnconfigure(0, weight=1)

        tk.Label(res_frame, text="Nom généré :", bg=STYLE["bg"],
                 fg=STYLE["label_fg"], font=("Consolas", 9)).grid(
                     row=0, column=0, sticky="w")

        self._result_var = tk.StringVar()
        result_entry = tk.Entry(res_frame, textvariable=self._result_var,
                                bg=STYLE["result_bg"], fg=STYLE["success"],
                                font=("Consolas", 11, "bold"),
                                relief="flat", state="readonly",
                                readonlybackground=STYLE["result_bg"])
        result_entry.grid(row=1, column=0, sticky="we", pady=2)

        btn_copy = tk.Button(res_frame, text="📋 Copier",
                             command=self._copy_result,
                             bg=STYLE["select_bg"], fg=STYLE["fg"],
                             font=("Consolas", 9), relief="flat",
                             padx=8, pady=4, cursor="hand2")
        btn_copy.grid(row=1, column=1, padx=(6, 0))

        if self._on_generated:
            btn_use = tk.Button(res_frame, text="→ Utiliser dans Upload",
                                command=self._use_result,
                                bg=STYLE["accent"], fg=STYLE["btn_fg"],
                                font=("Consolas", 9, "bold"), relief="flat",
                                padx=8, pady=4, cursor="hand2")
            btn_use.grid(row=1, column=2, padx=(4, 0))

        # Zone avertissements
        self._warn_var = tk.StringVar()
        self._warn_label = tk.Label(self, textvariable=self._warn_var,
                                    bg=STYLE["bg"], fg=STYLE["warn"],
                                    font=("Consolas", 9), justify="left",
                                    wraplength=560)
        self._warn_label.grid(row=8, column=0, sticky="w", padx=12, pady=(2, 8))

        # Charger les champs initiaux
        self._on_cat_change()

    # ── Changement de catégorie ───────────────────────────────────────────────
    def _on_cat_change(self, event=None):
        # Vider l'ancien frame
        for w in self._scroll_frame.winfo_children():
            w.destroy()
        self._field_vars = {}

        cat_label = self._cat_var.get()
        cat_key = CATEGORIES.get(cat_label, "film")
        self._current_cat = cat_key
        self._build_fields(cat_key)

    def _build_fields(self, cat: str):
        f = self._scroll_frame
        f.columnconfigure(1, weight=1)
        v = self._field_vars
        W = LabeledWidget

        # ── Champs communs vidéo ──────────────────────────────────────────────
        def video_tech_fields(start_row: int):
            v["langue"]       = W.combo(f, start_row,   "Langue",       LANGUES,    "MULTI")
            v["resolution"]   = W.combo(f, start_row+1, "Résolution",   RESOLUTIONS,"1080p")
            v["source"]       = W.combo(f, start_row+2, "Source",       SOURCES,    "WEB-DL")
            v["source_qualif"]= W.combo(f, start_row+3, "Qualif. source (opt.)", [""] + SOURCES_QUALIF, "")
            v["hdr"]          = W.combo(f, start_row+4, "HDR / Profil (opt.)",   HDR_PROFILS, "")
            v["codec_audio"]  = W.combo(f, start_row+5, "Codec audio",   CODEC_AUDIO,  "EAC3")
            v["canaux"]       = W.combo(f, start_row+6, "Canaux audio",  CANAUX_AUDIO, "5.1")
            v["codec_video"]  = W.combo(f, start_row+7, "Codec vidéo",   CODEC_VIDEO,  "H265")
            v["team"]         = W.entry(f, start_row+8, "TEAM (-NOTAG si inconnu)", "NOTAG", 20)

        if cat == "film":
            v["titre"]  = W.entry(f, 0, "Titre *")
            v["annee"]  = W.entry(f, 1, "Année",  "", 8)
            v["modif"]  = W.combo(f, 2, "Modificateur (opt.)",
                                  ["", "PROPER", "REPACK", "CUSTOM", "IMAX", "UNRATED",
                                   "EXTENDED", "THEATRICAL", "DIRECTORS.CUT"], "")
            video_tech_fields(3)

        elif cat == "collection":
            v["titre"]       = W.entry(f, 0, "Titre collection *")
            v["annee_debut"] = W.entry(f, 1, "Année début", "", 8)
            v["annee_fin"]   = W.entry(f, 2, "Année fin",   "", 8)
            video_tech_fields(3)

        elif cat == "doc":
            v["titre"] = W.entry(f, 0, "Titre *")
            v["annee"] = W.entry(f, 1, "Année", "", 8)
            video_tech_fields(2)

        elif cat == "concert":
            v["titre"] = W.entry(f, 0, "Titre (Artiste.Événement) *")
            v["annee"] = W.entry(f, 1, "Année", "", 8)
            video_tech_fields(2)

        elif cat == "emission_tv":
            v["titre"]   = W.entry(f, 0, "Nom émission *")
            v["saison"]  = W.spinbox(f, 1, "Saison", 1, 99, 1)
            v["episode"] = W.spinbox(f, 2, "Épisode", 1, 99, 1)
            v["date"]    = W.entry(f, 3, "Date diffusion (JJ.MM.AAAA)", "", 14)
            video_tech_fields(4)

        elif cat == "serie_ep":
            v["titre"]   = W.entry(f, 0, "Nom série *")
            v["annee"]   = W.entry(f, 1, "Année (si homonyme)", "", 8)
            v["saison"]  = W.spinbox(f, 2, "Saison", 1, 30, 1)
            v["episode"] = W.spinbox(f, 3, "Épisode", 1, 99, 1)
            video_tech_fields(4)

        elif cat == "serie_saison":
            v["titre"]  = W.entry(f, 0, "Nom série *")
            v["annee"]  = W.entry(f, 1, "Année (si homonyme)", "", 8)
            v["saison"] = W.spinbox(f, 2, "Saison", 1, 30, 1)
            v["modif"]  = W.combo(f, 3, "Modificateur (opt.)",
                                  ["", "UNCENSORED", "EXTENDED", "PROPER", "REPACK"], "")
            video_tech_fields(4)

        elif cat == "serie_multi_saisons":
            v["titre"]        = W.entry(f, 0, "Nom série *")
            v["annee"]        = W.entry(f, 1, "Année (si homonyme)", "", 8)
            v["saison_debut"] = W.spinbox(f, 2, "Saison début", 1, 30, 1)
            v["saison_fin"]   = W.spinbox(f, 3, "Saison fin",   2, 30, 3)
            video_tech_fields(4)

        elif cat == "serie_integrale":
            v["titre"] = W.entry(f, 0, "Nom série *")
            v["annee"] = W.entry(f, 1, "Année (opt.)", "", 8)
            video_tech_fields(2)

        elif cat == "musique":
            v["artiste"]          = W.entry(f, 0, "Artiste / Groupe *")
            v["album"]            = W.entry(f, 1, "Album *")
            v["annee"]            = W.entry(f, 2, "Année", "", 8)
            v["codec_audio_music"]= W.combo(f, 3, "Format audio",
                                            FORMATS_AUDIO_MUSIC, "FLAC")
            v["bitrate"]          = W.combo(f, 4, "Bitrate",
                                            ["", "320kbps", "256kbps", "192kbps", "128kbps", "VBR.V0"], "")
            v["frequence"]        = W.combo(f, 5, "Fréquence",
                                            ["", "44.1kHz", "48kHz", "96kHz", "192kHz"], "44.1kHz")
            v["bits"]             = W.combo(f, 6, "Profondeur",
                                            ["", "16bit", "24bit", "32bit"], "16bit")
            v["team"]             = W.entry(f, 7, "TEAM (-NOTAG)", "NOTAG", 20)

        elif cat == "jeu_pc":
            v["titre"]       = W.entry(f, 0, "Nom du jeu / appli *")
            v["version"]     = W.entry(f, 1, "Version (ex: v1.2.3)", "", 20)
            v["os_jeu"]      = W.combo(f, 2, "OS", OS_JEUX, "WIN x64")
            v["langue_jeu"]  = W.combo(f, 3, "Langue", ["MULTI", "FR", "EN", "MULTI FR"], "MULTI")
            v["type_release"]= W.combo(f, 4, "Type release",
                                       ["", "Crack", "Précracké", "Portable", "GOG",
                                        "DRM FREE", "Patch", "ISO", "Repack"], "")
            v["team"]        = W.entry(f, 5, "TEAM (opt.)", "", 20)

        elif cat == "jeu_console":
            v["console"]   = W.combo(f, 0, "Console", CONSOLES, "PS5")
            v["titre"]     = W.entry(f, 1, "Titre du jeu *")
            v["version"]   = W.entry(f, 2, "Version (ex: v1.02)", "", 16)
            v["ps_id"]     = W.entry(f, 3, "ID PS (PPSA/CUSA) — PS4/PS5", "", 16)
            v["firmware"]  = W.entry(f, 4, "Firmware requis — PS5 (ex: 4.xx)", "", 12)
            v["region"]    = W.combo(f, 5, "Région", REGIONS, "EUR")
            v["langue_jeu"]= W.combo(f, 6, "Langue", ["MULTI", "FR", "EN"], "MULTI")
            v["conteneur"] = W.combo(f, 7, "Conteneur",
                                     ["ISO", "NSP", "XCi", "WUA", "PKG", "ZIP"], "ISO")
            v["team"]      = W.entry(f, 8, "TEAM (opt.)", "", 20)

        elif cat == "ebook_unique":
            v["titre"]        = W.entry(f, 0, "Titre *")
            v["auteur"]       = W.entry(f, 1, "Auteur *")
            v["langue_ebook"] = W.combo(f, 2, "Langue", ["FR", "FRENCH", "EN", "MULTI"], "FR")
            v["format_ebook"] = W.combo(f, 3, "Format", FORMATS_EBOOK, "PDF")
            v["team"]         = W.entry(f, 4, "TEAM (-NOTAG)", "NOTAG", 20)

        elif cat == "ebook_serie":
            v["titre"]        = W.entry(f, 0, "Titre de la série *")
            v["tome"]         = W.entry(f, 1, "Numéro (ex: T01 / Tome.23)", "", 16)
            v["auteur"]       = W.entry(f, 2, "Auteur *")
            v["annee"]        = W.entry(f, 3, "Année (opt.)", "", 8)
            v["langue_ebook"] = W.combo(f, 4, "Langue", ["FR", "FRENCH", "EN", "MULTI"], "FR")
            v["format_ebook"] = W.combo(f, 5, "Format", FORMATS_EBOOK, "PDF")
            v["team"]         = W.entry(f, 6, "TEAM (-NOTAG)", "NOTAG", 20)

        elif cat == "ebook_pack":
            v["titre"]        = W.entry(f, 0, "Titre *")
            v["pack_type"]    = W.combo(f, 1, "Type pack",
                                        ["PACK", "INTEGRALE", "ANTHOLOGIE"], "PACK")
            v["contenu"]      = W.entry(f, 2, "Contenu (ex: T01 à T07)", "", 24)
            v["annee"]        = W.entry(f, 3, "Année (opt.)", "", 10)
            v["langue_ebook"] = W.combo(f, 4, "Langue", ["FR", "FRENCH", "EN", "MULTI"], "FR")
            v["format_ebook"] = W.combo(f, 5, "Format (ex: PDF & CBZ)", ["PDF", "EPUB", "CBZ", "CBR", "PDF & CBZ"], "PDF")
            v["team"]         = W.entry(f, 6, "TEAM (-NOTAG)", "NOTAG", 20)

        elif cat == "gps":
            v["marque"] = W.entry(f, 0, "Marque / Éditeur *")
            v["zone"]   = W.entry(f, 1, "Zone (ex: Europe, France)", "Europe", 24)
            v["annee"]  = W.entry(f, 2, "Année / Version", "", 16)
            v["support"]= W.entry(f, 3, "Support GPS (ex: GARMIN, RNEG)", "", 24)

        elif cat == "imprimante3d":
            v["titre"]      = W.entry(f, 0, "Nom du modèle *")
            v["source"]     = W.entry(f, 1, "Source (ex: TurboSquid, Thingiverse)", "", 24)
            v["format_3d"]  = W.entry(f, 2, "Format(s) (ex: STL-OBJ-BLEND)", "STL", 20)
            v["is_pack"]    = W.check(f, 3, "Pack ?", False)

    # ── Génération ────────────────────────────────────────────────────────────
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
            self._warn_var.set("⚠ " + "  |  ".join(warnings))
        else:
            self._warn_var.set("✓ Nom généré avec succès")
            self._warn_label.config(fg=STYLE["success"])
            self.after(3000, lambda: self._warn_var.set(""))

    def _clear_result(self):
        self._result_var.set("")
        self._warn_var.set("")

    def _copy_result(self):
        name = self._result_var.get()
        if name:
            self.clipboard_clear()
            self.clipboard_append(name)
            self._warn_var.set("📋 Copié dans le presse-papier !")
            self._warn_label.config(fg=STYLE["accent"])
            self.after(2000, lambda: self._warn_var.set(""))

    def _use_result(self):
        name = self._result_var.get()
        if name and self._on_generated:
            self._on_generated(name)


# ══════════════════════════════════════════════════════════════════════════════
#  LANCEMENT STANDALONE
# ══════════════════════════════════════════════════════════════════════════════

def main():
    root = tk.Tk()
    root.title("C411 — Générateur de nom de release")
    root.configure(bg=STYLE["bg"])
    root.geometry("640x680")
    root.resizable(True, True)

    # Style ttk
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure("TCombobox",
                    fieldbackground=STYLE["entry_bg"],
                    background=STYLE["entry_bg"],
                    foreground=STYLE["entry_fg"],
                    selectbackground=STYLE["select_bg"],
                    selectforeground=STYLE["entry_fg"])
    style.configure("TScrollbar",
                    background=STYLE["select_bg"],
                    troughcolor=STYLE["bg"])

    frame = C411NamerFrame(root)
    frame.pack(fill="both", expand=True)

    root.mainloop()


if __name__ == "__main__":
    main()
