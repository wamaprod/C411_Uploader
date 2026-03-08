"""
c411_nfo.py — Générateur de NFO conforme aux standards C411
============================================================
Catégories : Films & Vidéos, Séries, Audio, Jeux/Apps, eBook

Dépendances optionnelles :
  pip install pymediainfo          # analyse MediaInfo locale
  pip install requests             # récupération TMDB (déjà dans le projet)

Usage standalone : python c411_nfo.py
Intégration GUI  : from c411_nfo import NfoTab
"""

import os
import re
import sys
import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# ── MediaInfo (optionnel) ─────────────────────────────────────────────────────
try:
    from pymediainfo import MediaInfo
    MEDIAINFO_OK = True
except ImportError:
    MEDIAINFO_OK = False

# ══════════════════════════════════════════════════════════════════════════════
#  PALETTE  (identique à c411_uploader_gui.py)
# ══════════════════════════════════════════════════════════════════════════════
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

FONT_MONO  = ("Consolas", 10)
FONT_UI    = ("Segoe UI", 10)
FONT_TITLE = ("Segoe UI Semibold", 11)
FONT_SMALL = ("Segoe UI", 9)

# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS WIDGETS  (autonomes si utilisé hors de l'app principale)
# ══════════════════════════════════════════════════════════════════════════════

def _mk_btn(parent, text, cmd, accent=False, danger=False, small=False, width=None):
    bg   = ACCENT2 if accent else (ERROR if danger else BG3)
    font = FONT_SMALL if small else FONT_UI
    kw   = dict(bg=bg, fg=TEXT, activebackground=ACCENT if accent else BG4,
                activeforeground=TEXT, relief="flat", font=font,
                cursor="hand2", bd=0,
                padx=8 if small else 12, pady=3 if small else 6)
    if width:
        kw["width"] = width
    btn = tk.Button(parent, text=text, command=cmd, **kw)
    hbg = ACCENT if accent else (ERROR if danger else BG4)
    btn.bind("<Enter>", lambda e, b=btn: b.configure(bg=hbg))
    btn.bind("<Leave>", lambda e, b=btn: b.configure(bg=bg))
    return btn

def _mk_entry(parent, textvariable=None, width=30, **kw):
    return tk.Entry(parent, textvariable=textvariable, width=width,
                    bg=BG3, fg=TEXT, insertbackground=ACCENT,
                    relief="flat", font=FONT_UI,
                    highlightthickness=1,
                    highlightcolor=ACCENT,
                    highlightbackground=BORDER, **kw)

def _mk_sep(parent):
    return tk.Frame(parent, bg=BORDER, height=1)

def _mk_lbl(parent, text, fg=TEXT2, font=FONT_SMALL, **kw):
    return tk.Label(parent, text=text, fg=fg, bg=parent["bg"], font=font, **kw)

def _mk_combo(parent, var, values, width=28):
    cb = ttk.Combobox(parent, textvariable=var, values=values,
                      font=FONT_UI, width=width)
    return cb

# ══════════════════════════════════════════════════════════════════════════════
#  ANALYSE MEDIAINFO
# ══════════════════════════════════════════════════════════════════════════════

def parse_mediainfo(filepath: str) -> dict:
    """
    Analyse un fichier avec pymediainfo.
    Retourne un dict structuré prêt pour le template NFO.
    """
    if not MEDIAINFO_OK:
        raise RuntimeError("pymediainfo non installé. Lancez : pip install pymediainfo")

    mi = MediaInfo.parse(filepath)
    result = {
        "filename":       Path(filepath).name,
        "filesize":       _filesize(filepath),
        # Général
        "container":      "",
        "duration":       "",
        "overall_bitrate":"",
        # Vidéo
        "video_codec":    "",
        "video_profile":  "",
        "resolution":     "",
        "width":          "",
        "height":         "",
        "dar":            "",
        "framerate":      "",
        "video_bitrate":  "",
        "color_space":    "",
        "hdr":            "",
        "bit_depth":      "",
        # Audio (liste de pistes)
        "audio_tracks":   [],
        # Sous-titres
        "subtitle_tracks":[],
        # Brut MediaInfo complet (pour bloc [MediaInfo] dans BBCode)
        "raw":            "",
    }

    # Collecte du texte brut
    try:
        result["raw"] = MediaInfo.parse(filepath, output="", full=False)
    except Exception:
        result["raw"] = ""

    for track in mi.tracks:
        if track.track_type == "General":
            result["container"]       = track.format or ""
            result["duration"]        = _fmt_duration(track.duration)
            result["overall_bitrate"] = _fmt_bitrate(track.overall_bit_rate)

        elif track.track_type == "Video":
            result["video_codec"]   = track.format or ""
            result["video_profile"] = track.format_profile or ""
            result["width"]         = str(track.width or "")
            result["height"]        = str(track.height or "")
            result["resolution"]    = f"{track.width}x{track.height}" if track.width else ""
            result["dar"]           = str(track.display_aspect_ratio or "")
            result["framerate"]     = str(track.frame_rate or "")
            result["video_bitrate"] = _fmt_bitrate(track.bit_rate)
            result["bit_depth"]     = str(track.bit_depth or "")
            # HDR
            hdr_parts = []
            if getattr(track, "hdr_format", None):
                hdr_parts.append(track.hdr_format)
            if getattr(track, "hdr_format_compatibility", None):
                hdr_parts.append(track.hdr_format_compatibility)
            result["hdr"] = " / ".join(hdr_parts)
            result["color_space"] = getattr(track, "color_space", "") or ""

        elif track.track_type == "Audio":
            lang = getattr(track, "language", "") or ""
            channels = getattr(track, "channel_s", "") or ""
            ch_str = _fmt_channels(channels)
            result["audio_tracks"].append({
                "codec":    track.format or "",
                "profile":  getattr(track, "format_profile", "") or "",
                "bitrate":  _fmt_bitrate(track.bit_rate),
                "channels": ch_str,
                "language": lang.upper() if lang else "",
                "default":  getattr(track, "default", "") == "Yes",
            })

        elif track.track_type == "Text":
            lang = getattr(track, "language", "") or ""
            result["subtitle_tracks"].append({
                "format":   track.format or "",
                "language": lang.upper() if lang else "",
                "forced":   getattr(track, "forced", "") == "Yes",
                "default":  getattr(track, "default", "") == "Yes",
            })

    return result


def _filesize(path: str) -> str:
    try:
        s = os.path.getsize(path)
        for unit in ["B", "KB", "MB", "GB"]:
            if s < 1024:
                return f"{s:.1f} {unit}"
            s /= 1024
        return f"{s:.1f} TB"
    except Exception:
        return ""

def _fmt_duration(ms) -> str:
    if not ms:
        return ""
    try:
        s  = int(ms) // 1000
        h  = s // 3600
        m  = (s % 3600) // 60
        ss = s % 60
        return f"{h}h {m:02d}min {ss:02d}s" if h else f"{m}min {ss:02d}s"
    except Exception:
        return str(ms)

def _fmt_bitrate(bps) -> str:
    if not bps:
        return ""
    try:
        kbps = int(bps) / 1000
        if kbps >= 10000:
            return f"{kbps/1000:.1f} Mb/s"
        return f"{kbps:.0f} kb/s"
    except Exception:
        return str(bps)

def _fmt_channels(ch) -> str:
    try:
        n = int(ch)
        mapping = {1:"1.0", 2:"2.0", 6:"5.1", 8:"7.1"}
        return mapping.get(n, str(n))
    except Exception:
        return str(ch) if ch else ""


# ══════════════════════════════════════════════════════════════════════════════
#  TEMPLATES NFO
# ══════════════════════════════════════════════════════════════════════════════

_C411_HEADER = """\
 ██████╗██╗  ██╗ ██╗ ██╗
██╔════╝██║  ██║███║███║
██║     ███████║╚██║╚██║
██║     ╚════██║ ██║ ██║
╚██████╗     ██║ ██║ ██║
 ╚═════╝     ╚═╝ ╚═╝ ╚═╝   c411.org
"""

def _sep(char="─", width=70) -> str:
    return char * width

def _block(title: str, lines: list[str]) -> str:
    out = [f"  ┌─ {title} {'─'*(62-len(title))}┐"]
    for line in lines:
        # Tronquer si trop long
        padded = f"  │  {line}"
        out.append(padded)
    out.append("  └" + "─" * 67 + "┘")
    return "\n".join(out)


# ── Film / Série ──────────────────────────────────────────────────────────────

def generate_nfo_video(fields: dict, mi: Optional[dict] = None) -> str:
    """
    Génère un NFO au format scène pour Films & Vidéos.
    fields : dict avec les champs du formulaire
    mi     : dict retourné par parse_mediainfo() (optionnel)
    """
    f   = fields
    now = datetime.now().strftime("%Y-%m-%d")

    release = f.get("release_name", "").strip()
    titre   = f.get("titre", "").strip()
    annee   = f.get("annee", "").strip()
    team    = f.get("team", "NOTAG").strip()

    # Infos générales
    gen_lines = []
    if titre:    gen_lines.append(f"{'Titre':<18}: {titre}")
    if annee:    gen_lines.append(f"{'Année':<18}: {annee}")
    real       = f.get("realisateur", "").strip()
    genres     = f.get("genres", "").strip()
    duree      = f.get("duree", "").strip()
    pays       = f.get("pays", "").strip()
    source_vod = f.get("source_vod", "").strip()

    if real:      gen_lines.append(f"{'Réalisateur':<18}: {real}")
    if genres:    gen_lines.append(f"{'Genre(s)':<18}: {genres}")
    if duree:     gen_lines.append(f"{'Durée':<18}: {duree}")
    if pays:      gen_lines.append(f"{'Pays':<18}: {pays}")

    # Infos techniques — depuis MediaInfo ou saisie manuelle
    tech_lines = []

    container  = (mi or {}).get("container") or f.get("container", "")
    filesize   = (mi or {}).get("filesize")  or f.get("filesize", "")
    duration   = (mi or {}).get("duration")  or f.get("duree", "")
    nb_files   = f.get("nb_files", "1")
    source     = f.get("source", "").strip()
    if source_vod: source = f"{source} [{source_vod}]"

    if container:  tech_lines.append(f"{'Conteneur':<18}: {container}")
    if duration:   tech_lines.append(f"{'Durée totale':<18}: {duration}")
    if filesize:   tech_lines.append(f"{'Taille':<18}: {filesize}")
    if nb_files and nb_files != "1":
        tech_lines.append(f"{'Fichiers':<18}: {nb_files}")
    if source:     tech_lines.append(f"{'Source':<18}: {source}")

    # Vidéo
    vid_lines = []
    if mi:
        if mi.get("video_codec"):
            profile = f" ({mi['video_profile']})" if mi.get("video_profile") else ""
            vid_lines.append(f"{'Codec':<18}: {mi['video_codec']}{profile}")
        if mi.get("resolution"):
            vid_lines.append(f"{'Résolution':<18}: {mi['resolution']}")
        if mi.get("video_bitrate"):
            vid_lines.append(f"{'Débit vidéo':<18}: {mi['video_bitrate']}")
        if mi.get("framerate"):
            vid_lines.append(f"{'Fréq. images':<18}: {mi['framerate']} fps")
        if mi.get("bit_depth"):
            vid_lines.append(f"{'Prof. couleur':<18}: {mi['bit_depth']} bits")
        if mi.get("hdr"):
            vid_lines.append(f"{'HDR':<18}: {mi['hdr']}")
    else:
        codec_v  = f.get("codec_video", "").strip()
        res      = f.get("resolution", "").strip()
        bitrate_v= f.get("video_bitrate", "").strip()
        fps      = f.get("framerate", "").strip()
        hdr      = f.get("hdr", "").strip()
        if codec_v:   vid_lines.append(f"{'Codec':<18}: {codec_v}")
        if res:       vid_lines.append(f"{'Résolution':<18}: {res}")
        if bitrate_v: vid_lines.append(f"{'Débit vidéo':<18}: {bitrate_v}")
        if fps:       vid_lines.append(f"{'Fréq. images':<18}: {fps} fps")
        if hdr:       vid_lines.append(f"{'HDR':<18}: {hdr}")

    # Audio
    audio_lines = []
    if mi and mi.get("audio_tracks"):
        for i, t in enumerate(mi["audio_tracks"], 1):
            parts = [t["codec"]]
            if t.get("profile"):  parts.append(t["profile"])
            if t.get("channels"): parts.append(t["channels"])
            if t.get("bitrate"):  parts.append(t["bitrate"])
            lang = f" [{t['language']}]" if t.get("language") else ""
            default = " (défaut)" if t.get("default") else ""
            audio_lines.append(f"  Piste #{i:<3} : {', '.join(parts)}{lang}{default}")
    else:
        # Saisie manuelle — champs audio_1..audio_3
        for i in range(1, 4):
            a = f.get(f"audio_{i}", "").strip()
            if a:
                audio_lines.append(f"  Piste #{i:<3} : {a}")

    # Sous-titres
    sub_lines = []
    if mi and mi.get("subtitle_tracks"):
        for t in mi["subtitle_tracks"]:
            forced = " [FORCÉ]" if t.get("forced") else ""
            lang   = t.get("language", "")
            fmt    = t.get("format", "")
            sub_lines.append(f"  {fmt} {lang}{forced}".strip())
    else:
        subs = f.get("subtitles", "").strip()
        if subs:
            for s in subs.split(","):
                sub_lines.append(f"  {s.strip()}")

    # Composition du NFO
    lines = [
        _C411_HEADER,
        _sep("═"),
        f"  RELEASE : {release}" if release else "",
        f"  DATE    : {now}   TEAM : {team}",
        _sep("═"),
        "",
    ]

    if gen_lines:
        lines += [_block("INFORMATIONS GÉNÉRALES", gen_lines), ""]
    if tech_lines:
        lines += [_block("INFORMATIONS TECHNIQUES", tech_lines), ""]
    if vid_lines:
        lines += [_block("VIDÉO", vid_lines), ""]
    if audio_lines:
        lines += ["  ┌─ AUDIO " + "─"*60 + "┐"]
        lines += audio_lines
        lines += ["  └" + "─"*67 + "┘", ""]
    if sub_lines:
        lines += ["  ┌─ SOUS-TITRES " + "─"*53 + "┐"]
        lines += sub_lines
        lines += ["  └" + "─"*67 + "┘", ""]

    # Note uploader
    note = f.get("uploader_note", "").strip()
    if note:
        lines += [_block("NOTE UPLOADER", [note]), ""]

    lines += [
        _sep("─"),
        f"  Généré par C411 Uploader — c411.org",
        _sep("─"),
    ]

    return "\n".join(l for l in lines if l is not None)


# ── Audio / Musique ───────────────────────────────────────────────────────────

def generate_nfo_audio(fields: dict) -> str:
    f   = fields
    now = datetime.now().strftime("%Y-%m-%d")
    team    = f.get("team", "NOTAG").strip()
    release = f.get("release_name", "").strip()

    info_lines = [
        f"{'Artiste':<16}: {f.get('artiste','')}",
        f"{'Album':<16}: {f.get('album','')}",
        f"{'Année':<16}: {f.get('annee','')}",
        f"{'Genre':<16}: {f.get('genre','')}",
        f"{'Label':<16}: {f.get('label','')}",
    ]

    tech_lines = [
        f"{'Format':<16}: {f.get('codec_audio','')}",
        f"{'Bitrate':<16}: {f.get('bitrate','')}",
        f"{'Fréquence':<16}: {f.get('frequence','')}",
        f"{'Profondeur':<16}: {f.get('bits','')}",
        f"{'Source':<16}: {f.get('source','')}",
        f"{'Nb pistes':<16}: {f.get('nb_tracks','')}",
        f"{'Taille totale':<16}: {f.get('filesize','')}",
    ]

    info_lines  = [l for l in info_lines  if not l.endswith(": ")]
    tech_lines  = [l for l in tech_lines  if not l.endswith(": ")]

    # Tracklist
    tracklist_raw = f.get("tracklist", "").strip()
    track_lines = []
    if tracklist_raw:
        for line in tracklist_raw.splitlines():
            line = line.strip()
            if line:
                track_lines.append(f"  {line}")

    lines = [
        _C411_HEADER,
        _sep("═"),
        f"  RELEASE : {release}" if release else "",
        f"  DATE    : {now}   TEAM : {team}",
        _sep("═"),
        "",
    ]
    if info_lines:
        lines += [_block("INFORMATIONS", info_lines), ""]
    if tech_lines:
        lines += [_block("QUALITÉ", tech_lines), ""]
    if track_lines:
        lines += ["  ┌─ TRACKLIST " + "─"*55 + "┐"]
        lines += track_lines
        lines += ["  └" + "─"*67 + "┘", ""]

    note = f.get("uploader_note", "").strip()
    if note:
        lines += [_block("NOTE UPLOADER", [note]), ""]

    lines += [
        _sep("─"),
        "  Généré par C411 Uploader — c411.org",
        _sep("─"),
    ]
    return "\n".join(l for l in lines if l is not None)


# ── Jeux / Applications ───────────────────────────────────────────────────────

def generate_nfo_game(fields: dict) -> str:
    f   = fields
    now = datetime.now().strftime("%Y-%m-%d")
    team    = f.get("team", "NOTAG").strip()
    release = f.get("release_name", "").strip()

    info_lines = [
        f"{'Titre':<20}: {f.get('titre','')}",
        f"{'Version':<20}: {f.get('version','')}",
        f"{'Plateforme/OS':<20}: {f.get('os_platform','')}",
        f"{'Année sortie':<20}: {f.get('annee','')}",
        f"{'Développeur':<20}: {f.get('developpeur','')}",
        f"{'Éditeur':<20}: {f.get('editeur','')}",
        f"{'Langues (texte)':<20}: {f.get('langue_texte','')}",
        f"{'Langues (voix)':<20}: {f.get('langue_voix','')}",
        f"{'Taille install.':<20}: {f.get('taille_install','')}",
        f"{'Type de crack':<20}: {f.get('crack_type','')}",
    ]
    info_lines = [l for l in info_lines if not l.endswith(": ")]

    # Config requise
    sysreq_lines = []
    for label, key in [
        ("Processeur min.", "cpu_min"), ("Processeur rec.", "cpu_rec"),
        ("RAM",             "ram"),
        ("GPU min.",        "gpu_min"), ("GPU rec.",        "gpu_rec"),
        ("Espace disque",   "disk"),
        ("OS",              "os_req"),
    ]:
        val = f.get(key, "").strip()
        if val:
            sysreq_lines.append(f"  {'  '+label:<20}: {val}")

    # Instructions d'installation
    install_raw = f.get("install_instructions", "").strip()
    install_lines = []
    if install_raw:
        for i, step in enumerate(install_raw.splitlines(), 1):
            step = step.strip()
            if step:
                install_lines.append(f"  {i:>2}. {step}")

    lines = [
        _C411_HEADER,
        _sep("═"),
        f"  RELEASE : {release}" if release else "",
        f"  DATE    : {now}   TEAM : {team}",
        _sep("═"),
        "",
    ]
    if info_lines:
        lines += [_block("INFORMATIONS GÉNÉRALES", info_lines), ""]
    if sysreq_lines:
        lines += ["  ┌─ CONFIGURATION REQUISE " + "─"*43 + "┐"]
        lines += sysreq_lines
        lines += ["  └" + "─"*67 + "┘", ""]
    if install_lines:
        lines += ["  ┌─ INSTRUCTIONS D'INSTALLATION " + "─"*37 + "┐"]
        lines += install_lines
        lines += ["  └" + "─"*67 + "┘", ""]

    note = f.get("uploader_note", "").strip()
    if note:
        lines += [_block("NOTE UPLOADER", [note]), ""]

    lines += [
        _sep("─"),
        "  Généré par C411 Uploader — c411.org",
        _sep("─"),
    ]
    return "\n".join(l for l in lines if l is not None)


# ── eBook ─────────────────────────────────────────────────────────────────────

def generate_nfo_ebook(fields: dict) -> str:
    f   = fields
    now = datetime.now().strftime("%Y-%m-%d")
    team    = f.get("team", "NOTAG").strip()
    release = f.get("release_name", "").strip()

    info_lines = [
        f"{'Titre':<18}: {f.get('titre','')}",
        f"{'Auteur':<18}: {f.get('auteur','')}",
        f"{'Éditeur':<18}: {f.get('editeur','')}",
        f"{'Année':<18}: {f.get('annee','')}",
        f"{'ISBN':<18}: {f.get('isbn','')}",
        f"{'Langue':<18}: {f.get('langue','')}",
        f"{'Format':<18}: {f.get('format_ebook','')}",
        f"{'Nb pages':<18}: {f.get('nb_pages','')}",
        f"{'Taille':<18}: {f.get('filesize','')}",
    ]
    info_lines = [l for l in info_lines if not l.endswith(": ")]

    # Pack — liste des titres
    pack_raw = f.get("pack_contents", "").strip()
    pack_lines = []
    if pack_raw:
        for line in pack_raw.splitlines():
            line = line.strip()
            if line:
                pack_lines.append(f"  • {line}")

    lines = [
        _C411_HEADER,
        _sep("═"),
        f"  RELEASE : {release}" if release else "",
        f"  DATE    : {now}   TEAM : {team}",
        _sep("═"),
        "",
    ]
    if info_lines:
        lines += [_block("INFORMATIONS", info_lines), ""]
    if pack_lines:
        lines += ["  ┌─ CONTENU DU PACK " + "─"*49 + "┐"]
        lines += pack_lines
        lines += ["  └" + "─"*67 + "┘", ""]

    note = f.get("uploader_note", "").strip()
    if note:
        lines += [_block("NOTE UPLOADER", [note]), ""]

    lines += [
        _sep("─"),
        "  Généré par C411 Uploader — c411.org",
        _sep("─"),
    ]
    return "\n".join(l for l in lines if l is not None)


# ── Dispatch ──────────────────────────────────────────────────────────────────

NFO_GENERATORS = {
    "video":  generate_nfo_video,
    "audio":  generate_nfo_audio,
    "game":   generate_nfo_game,
    "ebook":  generate_nfo_ebook,
}

def generate_nfo(category: str, fields: dict, mi: Optional[dict] = None) -> str:
    """Point d'entrée unique. category : 'video' | 'audio' | 'game' | 'ebook'"""
    if category == "video":
        return generate_nfo_video(fields, mi)
    return NFO_GENERATORS.get(category, generate_nfo_video)(fields)


# ══════════════════════════════════════════════════════════════════════════════
#  ONGLET TKINTER
# ══════════════════════════════════════════════════════════════════════════════

CATEGORY_LABELS = {
    "🎬 Film / Série TV":     "video",
    "🎶 Audio / Musique":     "audio",
    "🎮 Jeux / Applications": "game",
    "📚 eBook":               "ebook",
}

SOURCES_VIDEO = [
    "BluRay", "UHD.BluRay", "WEB-DL", "WEBRip", "WEB", "DVDRip",
    "HDTV", "BDRip", "REMUX",
]
CODECS_VIDEO  = ["x264","x265","H264","H265","HEVC","AVC","AV1","MPEG2"]
CODECS_AUDIO  = ["AAC","AC3","EAC3","DTS","DTS-HD MA","TrueHD","TrueHD Atmos","FLAC","MP3"]
RESOLUTIONS   = ["576x320","720x576","1280x720","1920x1080","3840x2160"]
HDR_PROFILES  = ["","HDR10","HDR10+","Dolby Vision","DV + HDR10","DV + HDR10+"]
FORMATS_AUDIO = ["FLAC","MP3","AAC","OGG","ALAC","WAV","OPUS"]
FORMATS_EBOOK = ["PDF","EPUB","MOBI","CBR","CBZ","AZW3"]


class NfoTab(tk.Frame):
    """
    Onglet de génération NFO intégrable dans c411_uploader_gui.py.

    Intégration :
        from c411_nfo import NfoTab
        nfo_tab = NfoTab(notebook, on_nfo_saved=lambda path: nfo_var.set(path))
        notebook.add(nfo_tab, text="  📄 NFO  ")
    """

    def __init__(self, parent, on_nfo_saved=None, **kw):
        super().__init__(parent, bg=BG2, **kw)
        self._on_nfo_saved = on_nfo_saved   # callback(nfo_path: str)
        self._mi_data:  Optional[dict] = None
        self._field_vars: dict = {}
        self._mediainfo_file = tk.StringVar()
        self._build_ui()

    # ── UI principale ─────────────────────────────────────────────────────────
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # En-tête
        hdr = tk.Frame(self, bg=BG2)
        hdr.grid(row=0, column=0, sticky="we", padx=16, pady=(12, 4))
        tk.Label(hdr, text="📄  Générateur de NFO",
                 font=FONT_TITLE, fg=ACCENT, bg=BG2).pack(side="left")
        tk.Label(hdr,
                 text="Conforme aux standards C411  —  champs obligatoires marqués *",
                 font=FONT_SMALL, fg=TEXT2, bg=BG2).pack(side="left", padx=(12, 0))

        _mk_sep(self).grid(row=1, column=0, sticky="we", padx=8, pady=(0, 4))

        # PanedWindow : formulaire gauche | prévisualisation droite
        paned = tk.PanedWindow(self, orient="horizontal",
                               bg=BORDER, sashwidth=4,
                               sashrelief="flat")
        paned.grid(row=2, column=0, sticky="nswe", padx=4, pady=0)

        # ── Panneau gauche : formulaire ───────────────────────────────────────
        left = tk.Frame(paned, bg=BG2)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(2, weight=1)
        paned.add(left, minsize=380, stretch="always")

        # Sélecteur catégorie + zone MediaInfo
        top_left = tk.Frame(left, bg=BG2)
        top_left.grid(row=0, column=0, sticky="we", padx=8, pady=(4, 0))
        top_left.columnconfigure(1, weight=1)

        _mk_lbl(top_left, "Catégorie *", fg=TEXT2).grid(
            row=0, column=0, sticky="e", padx=(0, 6), pady=3)
        self._cat_var = tk.StringVar(value=list(CATEGORY_LABELS.keys())[0])
        cat_cb = ttk.Combobox(top_left, textvariable=self._cat_var,
                              values=list(CATEGORY_LABELS.keys()),
                              font=FONT_UI, width=28, state="readonly")
        cat_cb.grid(row=0, column=1, sticky="w", pady=3)
        cat_cb.bind("<<ComboboxSelected>>", self._on_cat_change)

        # MediaInfo
        mi_frame = tk.LabelFrame(left, text="  MediaInfo (optionnel)  ",
                                  bg=BG2, fg=ACCENT, font=FONT_SMALL,
                                  bd=1, relief="groove")
        mi_frame.grid(row=1, column=0, sticky="we", padx=8, pady=(4, 0))
        mi_frame.columnconfigure(1, weight=1)

        _mk_lbl(mi_frame, "Fichier vidéo", fg=TEXT2).grid(
            row=0, column=0, sticky="e", padx=(6, 4), pady=4)
        _mk_entry(mi_frame, textvariable=self._mediainfo_file, width=30
                  ).grid(row=0, column=1, sticky="we", padx=(0, 4), pady=4)

        mi_btn_frame = tk.Frame(mi_frame, bg=BG2)
        mi_btn_frame.grid(row=0, column=2, padx=(0, 6))
        _mk_btn(mi_btn_frame, "📂", self._browse_media_file,
                small=True).pack(side="left", padx=1)
        self._mi_btn = _mk_btn(mi_btn_frame, "⚡ Analyser", self._run_mediainfo,
                                accent=True, small=True)
        self._mi_btn.pack(side="left", padx=1)

        self._mi_status_var = tk.StringVar(value="")
        _mk_lbl(mi_frame, "", fg=SUCCESS
                ).grid(row=1, column=0, columnspan=3, sticky="w", padx=8)
        self._mi_status_lbl = tk.Label(mi_frame, textvariable=self._mi_status_var,
                                        bg=BG2, fg=SUCCESS, font=FONT_SMALL, anchor="w")
        self._mi_status_lbl.grid(row=1, column=0, columnspan=3, sticky="we",
                                  padx=8, pady=(0, 4))

        if not MEDIAINFO_OK:
            self._mi_status_var.set(
                "⚠  pymediainfo non installé  —  pip install pymediainfo")
            self._mi_status_lbl.config(fg=WARNING)
            self._mi_btn.config(state="disabled")

        _mk_sep(left).grid(row=2, column=0, sticky="we", padx=8, pady=(6, 0))

        # Zone scrollable pour les champs
        scroll_outer = tk.Frame(left, bg=BG2)
        scroll_outer.grid(row=3, column=0, sticky="nswe", padx=4)
        scroll_outer.columnconfigure(0, weight=1)
        left.rowconfigure(3, weight=1)

        self._canvas = tk.Canvas(scroll_outer, bg=BG2, highlightthickness=0)
        vsb = ttk.Scrollbar(scroll_outer, orient="vertical",
                             command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=vsb.set)
        self._fields_frame = tk.Frame(self._canvas, bg=BG2)
        self._fields_frame.columnconfigure(1, weight=1)
        self._win_id = self._canvas.create_window(
            (0, 0), window=self._fields_frame, anchor="nw")
        self._fields_frame.bind("<Configure>",
            lambda e: self._canvas.configure(
                scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>",
            lambda e: self._canvas.itemconfig(self._win_id, width=e.width))
        self._canvas.bind_all("<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
        self._canvas.grid(row=0, column=0, sticky="nswe")
        vsb.grid(row=0, column=1, sticky="ns")
        scroll_outer.rowconfigure(0, weight=1)

        # Barre boutons bas gauche
        btn_bar = tk.Frame(left, bg=BG3)
        btn_bar.grid(row=4, column=0, sticky="we")
        _mk_btn(btn_bar, "⚡  Générer le NFO", self._on_generate,
                accent=True).pack(side="left", padx=(8, 4), pady=6)
        _mk_btn(btn_bar, "🗑 Effacer", self._clear
                ).pack(side="left", padx=4, pady=6)

        # ── Panneau droit : prévisualisation + sauvegarde ─────────────────────
        right = tk.Frame(paned, bg=BG)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        paned.add(right, minsize=340, stretch="always")

        top_right = tk.Frame(right, bg=BG)
        top_right.grid(row=0, column=0, sticky="we", padx=8, pady=(6, 0))
        _mk_lbl(top_right, "Aperçu NFO", fg=ACCENT, font=FONT_TITLE
                ).pack(side="left")

        btn_r = tk.Frame(top_right, bg=BG)
        btn_r.pack(side="right")
        _mk_btn(btn_r, "📋 Copier", self._copy_nfo, small=True
                ).pack(side="left", padx=2)
        _mk_btn(btn_r, "💾 Enregistrer .nfo", self._save_nfo,
                accent=True, small=True).pack(side="left", padx=2)
        if self._on_nfo_saved:
            _mk_btn(btn_r, "→ Upload", self._use_nfo,
                    accent=True, small=True).pack(side="left", padx=2)

        self._preview = scrolledtext.ScrolledText(
            right, font=("Consolas", 9),
            bg=BG, fg=TEXT, insertbackground=ACCENT,
            relief="flat", wrap="none",
            state="normal"
        )
        self._preview.grid(row=1, column=0, sticky="nswe", padx=4, pady=(4, 0))

        # Barre de statut bas droite
        self._status_var = tk.StringVar(value="")
        tk.Label(right, textvariable=self._status_var,
                 bg=BG, fg=SUCCESS, font=FONT_SMALL, anchor="w"
                 ).grid(row=2, column=0, sticky="we", padx=8, pady=(2, 6))

        # Charger les champs initiaux
        self._on_cat_change()

    # ── Changement catégorie ──────────────────────────────────────────────────
    def _on_cat_change(self, event=None):
        for w in self._fields_frame.winfo_children():
            w.destroy()
        self._field_vars = {}
        cat_key = CATEGORY_LABELS.get(self._cat_var.get(), "video")
        self._current_cat = cat_key
        self._build_fields(cat_key)
        self._mi_data = None
        self._mi_status_var.set("")

    # ── Helpers widgets formulaire ────────────────────────────────────────────
    def _row(self, row, label, widget_fn, *args, **kwargs):
        tk.Label(self._fields_frame, text=label,
                 bg=BG2, fg=TEXT2, font=FONT_SMALL,
                 anchor="e", width=20
                 ).grid(row=row, column=0, sticky="e", padx=(8, 6), pady=2)
        var = widget_fn(row, *args, **kwargs)
        return var

    def _entry(self, row, label, default="", width=34):
        var = tk.StringVar(value=default)
        _mk_entry(self._fields_frame, textvariable=var, width=width
                  ).grid(row=row, column=1, sticky="we",
                         padx=(0, 8), pady=2)
        tk.Label(self._fields_frame, text=label,
                 bg=BG2, fg=TEXT2, font=FONT_SMALL,
                 anchor="e", width=20
                 ).grid(row=row, column=0, sticky="e", padx=(8, 6), pady=2)
        return var

    def _combo(self, row, label, values, default="", width=32):
        tk.Label(self._fields_frame, text=label,
                 bg=BG2, fg=TEXT2, font=FONT_SMALL,
                 anchor="e", width=20
                 ).grid(row=row, column=0, sticky="e", padx=(8, 6), pady=2)
        var = tk.StringVar(value=default)
        _mk_combo(self._fields_frame, var, values, width
                  ).grid(row=row, column=1, sticky="we",
                         padx=(0, 8), pady=2)
        return var

    def _textarea(self, row, label, height=4):
        tk.Label(self._fields_frame, text=label,
                 bg=BG2, fg=TEXT2, font=FONT_SMALL,
                 anchor="ne", width=20
                 ).grid(row=row, column=0, sticky="ne", padx=(8, 6), pady=2)
        var = tk.StringVar()
        # On utilise un Text et on expose une StringVar synthétique via trace
        txt = tk.Text(self._fields_frame, height=height,
                      bg=BG3, fg=TEXT, insertbackground=ACCENT,
                      font=FONT_MONO, relief="flat", wrap="word",
                      highlightthickness=1, highlightcolor=ACCENT,
                      highlightbackground=BORDER)
        txt.grid(row=row, column=1, sticky="we", padx=(0, 8), pady=2)

        # Proxy StringVar <-> Text
        class TextVar:
            def get(self_inner):
                return txt.get("1.0", "end-1c")
            def set(self_inner, val):
                txt.delete("1.0", "end")
                txt.insert("1.0", val)
        return TextVar()

    def _sep_row(self, row, label=""):
        if label:
            tk.Label(self._fields_frame,
                     text=f"── {label} ",
                     bg=BG2, fg=ACCENT, font=("Segoe UI Semibold", 9)
                     ).grid(row=row, column=0, columnspan=2,
                            sticky="we", padx=8, pady=(8, 2))
        else:
            tk.Frame(self._fields_frame, bg=BORDER, height=1
                     ).grid(row=row, column=0, columnspan=2,
                            sticky="we", padx=8, pady=4)

    # ── Champs par catégorie ──────────────────────────────────────────────────
    def _build_fields(self, cat: str):
        v = self._field_vars
        r = 0

        if cat == "video":
            self._sep_row(r, "Général"); r+=1
            v["release_name"] = self._entry(r, "Nom de release *");   r+=1
            v["titre"]        = self._entry(r, "Titre *");            r+=1
            v["annee"]        = self._entry(r, "Année", "", 8);       r+=1
            v["realisateur"]  = self._entry(r, "Réalisateur");        r+=1
            v["genres"]       = self._entry(r, "Genre(s)");           r+=1
            v["duree"]        = self._entry(r, "Durée  (ex: 2h 28min)","",16); r+=1
            v["pays"]         = self._entry(r, "Pays");               r+=1
            self._sep_row(r, "Technique"); r+=1
            v["source"]       = self._combo(r, "Source",  SOURCES_VIDEO, "WEB-DL"); r+=1
            v["source_vod"]   = self._entry(r, "Plateforme VOD", "", 20); r+=1
            v["container"]    = self._combo(r, "Conteneur", ["MKV","MP4","AVI","BDMV","ISO","M2TS"], "MKV"); r+=1
            v["filesize"]     = self._entry(r, "Taille totale", "", 16); r+=1
            v["nb_files"]     = self._entry(r, "Nb fichiers", "1", 6); r+=1
            self._sep_row(r, "Vidéo (si pas MediaInfo)"); r+=1
            v["codec_video"]  = self._combo(r, "Codec vidéo",  CODECS_VIDEO,  "H265"); r+=1
            v["resolution"]   = self._combo(r, "Résolution",   RESOLUTIONS,   "1920x1080"); r+=1
            v["video_bitrate"]= self._entry(r, "Débit vidéo", "", 16); r+=1
            v["framerate"]    = self._entry(r, "Fréq. images", "", 10); r+=1
            v["hdr"]          = self._combo(r, "HDR", HDR_PROFILES, ""); r+=1
            self._sep_row(r, "Audio (si pas MediaInfo)"); r+=1
            v["audio_1"]      = self._entry(r, "Piste audio #1  (ex: EAC3 5.1 French)"); r+=1
            v["audio_2"]      = self._entry(r, "Piste audio #2"); r+=1
            v["audio_3"]      = self._entry(r, "Piste audio #3"); r+=1
            self._sep_row(r, "Sous-titres (si pas MediaInfo)"); r+=1
            v["subtitles"]    = self._entry(r, "Sous-titres  (séparés par ,)"); r+=1
            self._sep_row(r); r+=1
            v["team"]         = self._entry(r, "TEAM", "NOTAG", 16); r+=1
            v["uploader_note"]= self._entry(r, "Note uploader"); r+=1

        elif cat == "audio":
            self._sep_row(r, "Général"); r+=1
            v["release_name"] = self._entry(r, "Nom de release *"); r+=1
            v["artiste"]      = self._entry(r, "Artiste *");        r+=1
            v["album"]        = self._entry(r, "Album *");          r+=1
            v["annee"]        = self._entry(r, "Année", "", 8);     r+=1
            v["genre"]        = self._entry(r, "Genre");            r+=1
            v["label"]        = self._entry(r, "Label");            r+=1
            self._sep_row(r, "Qualité"); r+=1
            v["codec_audio"]  = self._combo(r, "Format", FORMATS_AUDIO, "FLAC"); r+=1
            v["bitrate"]      = self._combo(r, "Bitrate",
                ["","320kbps","256kbps","192kbps","128kbps","Lossless","VBR V0"], "Lossless"); r+=1
            v["frequence"]    = self._combo(r, "Fréquence",
                ["","44.1kHz","48kHz","96kHz","192kHz"], "44.1kHz"); r+=1
            v["bits"]         = self._combo(r, "Profondeur",
                ["","16bit","24bit","32bit"], "16bit"); r+=1
            v["source"]       = self._combo(r, "Source",
                ["CD-Rip","WEB","Vinyl","Cassette","DVD","Blu-Ray"], "CD-Rip"); r+=1
            v["nb_tracks"]    = self._entry(r, "Nb pistes", "", 6); r+=1
            v["filesize"]     = self._entry(r, "Taille totale", "", 16); r+=1
            self._sep_row(r, "Tracklist"); r+=1
            v["tracklist"]    = self._textarea(r, "Tracklist\n(1 piste / ligne)", height=8); r+=1
            self._sep_row(r); r+=1
            v["team"]         = self._entry(r, "TEAM", "NOTAG", 16); r+=1
            v["uploader_note"]= self._entry(r, "Note uploader"); r+=1

        elif cat == "game":
            self._sep_row(r, "Général"); r+=1
            v["release_name"] = self._entry(r, "Nom de release *"); r+=1
            v["titre"]        = self._entry(r, "Titre *");          r+=1
            v["version"]      = self._entry(r, "Version", "", 16);  r+=1
            v["annee"]        = self._entry(r, "Année sortie", "", 8); r+=1
            v["developpeur"]  = self._entry(r, "Développeur");      r+=1
            v["editeur"]      = self._entry(r, "Éditeur");          r+=1
            v["os_platform"]  = self._combo(r, "Plateforme / OS",
                ["WIN x64","WIN x86","MACOS","LINUX","PS4","PS5","SWITCH","XBOX"], "WIN x64"); r+=1
            v["langue_texte"] = self._entry(r, "Langues (texte)");  r+=1
            v["langue_voix"]  = self._entry(r, "Langues (voix)");   r+=1
            v["taille_install"]= self._entry(r, "Taille d'installation", "", 16); r+=1
            v["crack_type"]   = self._combo(r, "Type crack/activation",
                ["","Steam Emu","Goldberg","EMPRESS","FitGirl","CODEX","SKIDROW",
                 "GOG DRM-Free","Sans DRM","Patch","Loader"], ""); r+=1
            self._sep_row(r, "Configuration requise"); r+=1
            v["os_req"]       = self._entry(r, "OS requis"); r+=1
            v["cpu_min"]      = self._entry(r, "CPU minimum"); r+=1
            v["cpu_rec"]      = self._entry(r, "CPU recommandé"); r+=1
            v["ram"]          = self._entry(r, "RAM", "", 12);      r+=1
            v["gpu_min"]      = self._entry(r, "GPU minimum"); r+=1
            v["gpu_rec"]      = self._entry(r, "GPU recommandé"); r+=1
            v["disk"]         = self._entry(r, "Espace disque", "", 16); r+=1
            self._sep_row(r, "Instructions d'installation"); r+=1
            v["install_instructions"] = self._textarea(r,
                "Étapes\n(1 étape / ligne)", height=5); r+=1
            self._sep_row(r); r+=1
            v["team"]         = self._entry(r, "TEAM", "NOTAG", 16); r+=1
            v["uploader_note"]= self._entry(r, "Note uploader"); r+=1

        elif cat == "ebook":
            self._sep_row(r, "Général"); r+=1
            v["release_name"] = self._entry(r, "Nom de release *"); r+=1
            v["titre"]        = self._entry(r, "Titre *");          r+=1
            v["auteur"]       = self._entry(r, "Auteur *");         r+=1
            v["editeur"]      = self._entry(r, "Éditeur");          r+=1
            v["annee"]        = self._entry(r, "Année", "", 8);     r+=1
            v["isbn"]         = self._entry(r, "ISBN", "", 20);     r+=1
            v["langue"]       = self._combo(r, "Langue",
                ["FR","FRENCH","EN","MULTI","ES","DE","IT"], "FR"); r+=1
            v["format_ebook"] = self._combo(r, "Format",
                FORMATS_EBOOK, "PDF"); r+=1
            v["nb_pages"]     = self._entry(r, "Nb pages", "", 8);  r+=1
            v["filesize"]     = self._entry(r, "Taille totale", "", 16); r+=1
            self._sep_row(r, "Contenu du pack (si applicable)"); r+=1
            v["pack_contents"]= self._textarea(r,
                "Liste des titres\n(1 titre / ligne)", height=5); r+=1
            self._sep_row(r); r+=1
            v["team"]         = self._entry(r, "TEAM", "NOTAG", 16); r+=1
            v["uploader_note"]= self._entry(r, "Note uploader"); r+=1

    # ── MediaInfo ─────────────────────────────────────────────────────────────
    def _browse_media_file(self):
        path = filedialog.askopenfilename(
            title="Sélectionner un fichier vidéo",
            filetypes=[("Vidéo", "*.mkv *.mp4 *.avi *.m2ts *.ts *.mov *.flv"),
                       ("Tous", "*.*")]
        )
        if path:
            self._mediainfo_file.set(path)

    def _run_mediainfo(self):
        path = self._mediainfo_file.get().strip()
        if not path or not os.path.isfile(path):
            self._mi_status_var.set("⚠  Sélectionnez d'abord un fichier valide")
            self._mi_status_lbl.config(fg=WARNING)
            return

        self._mi_status_var.set("⟳  Analyse en cours…")
        self._mi_status_lbl.config(fg=ACCENT)
        self._mi_btn.config(state="disabled")

        def _worker():
            try:
                mi = parse_mediainfo(path)
                self._mi_data = mi
                # Pré-remplir les champs depuis MediaInfo
                self.after(0, lambda: self._fill_from_mi(mi))
                self.after(0, lambda: self._mi_status_var.set(
                    f"✓  Analysé : {mi['resolution']}  {mi['video_codec']}  "
                    f"{len(mi['audio_tracks'])} piste(s) audio  "
                    f"{len(mi['subtitle_tracks'])} sous-titre(s)"))
                self.after(0, lambda: self._mi_status_lbl.config(fg=SUCCESS))
            except Exception as exc:
                self.after(0, lambda: self._mi_status_var.set(f"✗  {exc}"))
                self.after(0, lambda: self._mi_status_lbl.config(fg=ERROR))
            finally:
                self.after(0, lambda: self._mi_btn.config(state="normal"))

        threading.Thread(target=_worker, daemon=True).start()

    def _fill_from_mi(self, mi: dict):
        """Pré-remplit les champs manuels depuis l'analyse MediaInfo."""
        fv = self._field_vars
        if "filesize" in fv and mi.get("filesize"):
            fv["filesize"].set(mi["filesize"])
        if "container" in fv and mi.get("container"):
            fv["container"].set(mi["container"])
        if "codec_video" in fv and mi.get("video_codec"):
            fv["codec_video"].set(mi["video_codec"])
        if "resolution" in fv and mi.get("resolution"):
            fv["resolution"].set(mi["resolution"])
        if "framerate" in fv and mi.get("framerate"):
            fv["framerate"].set(mi["framerate"])
        if "video_bitrate" in fv and mi.get("video_bitrate"):
            fv["video_bitrate"].set(mi["video_bitrate"])
        if "hdr" in fv and mi.get("hdr"):
            fv["hdr"].set(mi["hdr"])
        if "duree" in fv and mi.get("duration"):
            fv["duree"].set(mi["duration"])
        # Audio pistes manuelles
        for i, track in enumerate(mi.get("audio_tracks", [])[:3], 1):
            key = f"audio_{i}"
            if key in fv:
                parts = [track.get("codec","")]
                if track.get("channels"): parts.append(track["channels"])
                if track.get("bitrate"):  parts.append(track["bitrate"])
                if track.get("language"): parts.append(f"[{track['language']}]")
                fv[key].set("  ".join(filter(None, parts)))
        # Sous-titres
        if "subtitles" in fv and mi.get("subtitle_tracks"):
            subs = []
            for t in mi["subtitle_tracks"]:
                s = f"{t.get('format','')} {t.get('language','')}"
                if t.get("forced"): s += " FORCÉ"
                subs.append(s.strip())
            fv["subtitles"].set(", ".join(subs))

    # ── Génération ────────────────────────────────────────────────────────────
    def _on_generate(self):
        fields = {}
        for key, var in self._field_vars.items():
            try:
                fields[key] = var.get()
            except Exception:
                fields[key] = ""

        nfo_text = generate_nfo(
            self._current_cat, fields,
            mi=self._mi_data if self._current_cat == "video" else None
        )
        self._set_preview(nfo_text)
        self._status_var.set("✓  NFO généré")

    def _set_preview(self, text: str):
        self._preview.config(state="normal")
        self._preview.delete("1.0", "end")
        self._preview.insert("1.0", text)
        self._preview.config(state="disabled")

    def _get_preview(self) -> str:
        self._preview.config(state="normal")
        text = self._preview.get("1.0", "end-1c")
        self._preview.config(state="disabled")
        return text

    def _clear(self):
        self._set_preview("")
        self._mi_data = None
        self._mi_status_var.set("")
        self._status_var.set("")

    def _copy_nfo(self):
        text = self._get_preview()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._status_var.set("📋  Copié dans le presse-papier !")
            self.after(2000, lambda: self._status_var.set(""))

    def _save_nfo(self):
        text = self._get_preview()
        if not text:
            messagebox.showwarning("NFO vide", "Générez d'abord un NFO.")
            return
        # Proposer un nom par défaut depuis le champ release_name
        default_name = (self._field_vars.get("release_name", tk.StringVar()).get() or "release") + ".nfo"
        path = filedialog.asksaveasfilename(
            title="Enregistrer le NFO",
            defaultextension=".nfo",
            initialfile=default_name,
            filetypes=[("NFO", "*.nfo"), ("Texte", "*.txt"), ("Tous", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            self._status_var.set(f"✓  Enregistré : {Path(path).name}")
            if self._on_nfo_saved:
                self._on_nfo_saved(path)
        except Exception as exc:
            messagebox.showerror("Erreur d'écriture", str(exc))

    def _use_nfo(self):
        """Déclenche le callback → pré-remplit le champ NFO dans l'onglet Upload."""
        text = self._get_preview()
        if not text:
            messagebox.showwarning("NFO vide", "Générez d'abord un NFO.")
            return
        # On sauvegarde dans un fichier temporaire et on passe le chemin
        import tempfile
        release = (self._field_vars.get("release_name", tk.StringVar()).get() or "release")
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".nfo",
            prefix=f"{release}_",
            delete=False, encoding="utf-8"
        )
        tmp.write(text)
        tmp.close()
        if self._on_nfo_saved:
            self._on_nfo_saved(tmp.name)
        self._status_var.set(f"✓  NFO transmis à l'onglet Upload")


# ══════════════════════════════════════════════════════════════════════════════
#  LANCEMENT STANDALONE
# ══════════════════════════════════════════════════════════════════════════════

def main():
    root = tk.Tk()
    root.title("C411 — Générateur de NFO")
    root.configure(bg=BG)
    root.geometry("1200x760")
    root.resizable(True, True)

    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure("TCombobox",
                    fieldbackground=BG3, background=BG3,
                    foreground=TEXT, selectbackground=ACCENT2,
                    borderwidth=0, relief="flat")
    style.configure("TScrollbar",
                    background=BG3, troughcolor=BG2,
                    borderwidth=0, arrowsize=12)
    style.map("TScrollbar", background=[("active", BG4)])

    tab = NfoTab(root)
    tab.pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()
