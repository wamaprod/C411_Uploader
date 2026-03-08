"""
c411_engine.py
--------------
Moteur principal C411 Uploader.
Gère : création torrent, TMDB, génération BBCode, upload API C411.
Aucune dépendance externe — stdlib uniquement sauf 'requests'.
"""

import hashlib
import json
import os
import re
import struct
import time
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    import requests
    REQUESTS_OK = True
except ImportError:
    REQUESTS_OK = False

# ── Constantes C411 ────────────────────────────────────────────────────────────
C411_BASE_URL   = "https://c411.org"
C411_API_UPLOAD = f"{C411_BASE_URL}/api/torrents"
C411_API_CATS   = f"{C411_BASE_URL}/api/categories"
TMDB_IMG_BASE   = "https://image.tmdb.org/t/p/w500"
TMDB_API_BASE   = "https://api.themoviedb.org/3"

# ── Options C411 connues (Films & Vidéos) ──────────────────────────────────────
# Type 1 : Langue
LANG_OPTIONS = {
    "anglais":     1,
    "vff":         2,
    "truefrench":  2,
    "french":      2,
    "vf":          2,
    "vf2":         422,
    "vfq":         6,
    "multi":       4,
    "vostfr":      8,
}
# Type 2 : Qualité
QUALITY_OPTIONS = {
    "bluray 4k":   10,
    "bluray remux":12,
    "web-dl 1080": 25,
    "web-dl 4k":   26,
    "webrip 1080": 11,
    "hdrip 1080":  16,
    "bluray 1080": 14,
    "dvdrip":      20,
    "hdtv":        22,
}


# ═══════════════════════════════════════════════════════════════════════════════
# Dataclasses
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class UploadJob:
    """Représente un upload à effectuer."""
    torrent_path: str           # chemin du .torrent
    nfo_path: str               # chemin du .nfo
    title: str                  # titre de la release (nom C411)
    description: str            # BBCode
    category_id: int
    subcategory_id: int
    options: dict = field(default_factory=dict)   # {"1": [2,4], "2": 25}
    uploader_note: str = ""
    tmdb_data: Optional[dict] = None
    rawg_data: Optional[dict] = None

    # Champs enrichis (remplis par le moteur)
    source_file: str = ""       # fichier vidéo source
    release_name: str = ""
    tmdb_id: Optional[int] = None
    year: str = ""
    poster_url: str = ""


@dataclass
class UploadResult:
    success: bool
    message: str
    torrent_url: str = ""
    torrent_id: str = ""
    http_code: int = 0
    raw_response: str = ""


@dataclass
class C411Category:
    id: int
    name: str
    subcategories: list = field(default_factory=list)


@dataclass
class C411Option:
    type_id: int
    name: str
    slug: str
    allows_multiple: bool
    is_required: bool
    values: list = field(default_factory=list)   # [{id, value, slug}]


# ═══════════════════════════════════════════════════════════════════════════════
# Création de torrent (pure Python, pas de dépendance)
# ═══════════════════════════════════════════════════════════════════════════════

def _bencode(v) -> bytes:
    if isinstance(v, int):
        return b"i" + str(v).encode() + b"e"
    if isinstance(v, (bytes, bytearray)):
        return str(len(v)).encode() + b":" + bytes(v)
    if isinstance(v, str):
        e = v.encode("utf-8")
        return str(len(e)).encode() + b":" + e
    if isinstance(v, list):
        return b"l" + b"".join(_bencode(i) for i in v) + b"e"
    if isinstance(v, dict):
        out = b"d"
        for k in sorted(v.keys()):
            bk = k.encode() if isinstance(k, str) else k
            out += str(len(bk)).encode() + b":" + bk + _bencode(v[k])
        return out + b"e"
    raise TypeError(f"Cannot bencode type {type(v)}")


def create_torrent(
    source_path: str,
    tracker_url: str,
    output_path: str,
    source_tag: str = "c411",
    piece_length: int = 512 * 1024,
    progress_callback=None,
) -> bool:
    """
    Crée un fichier .torrent pour source_path.
    progress_callback(pct: int) appelé pendant le hachage.
    Retourne True si succès.
    """
    src = Path(source_path)
    if not src.exists():
        raise FileNotFoundError(f"Fichier source introuvable : {source_path}")

    file_size = src.stat().st_size
    pieces = bytearray()
    read = 0

    with open(src, "rb") as f:
        while True:
            chunk = f.read(piece_length)
            if not chunk:
                break
            pieces += hashlib.sha1(chunk).digest()
            read += len(chunk)
            if progress_callback and file_size > 0:
                progress_callback(int(read * 100 / file_size))

    info = {
        "name":         src.name,
        "piece length": piece_length,
        "pieces":       bytes(pieces),
        "length":       file_size,
        "private":      1,
        "source":       source_tag,
    }
    torrent = {
        "announce":      tracker_url,
        "info":          info,
        "created by":    "C411Uploader/1.0",
        "creation date": int(time.time()),
        "comment":       "C411.org",
    }

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        f.write(_bencode(torrent))

    return True


# ═══════════════════════════════════════════════════════════════════════════════
# TMDB
# ═══════════════════════════════════════════════════════════════════════════════

class TMDBClient:
    def __init__(self, api_key: str):
        self.api_key = api_key

    def _get(self, endpoint: str, params: dict = None) -> Optional[dict]:
        if not REQUESTS_OK:
            return None
        p = {"api_key": self.api_key, "language": "fr-FR"}
        if params:
            p.update(params)
        try:
            r = requests.get(f"{TMDB_API_BASE}{endpoint}", params=p, timeout=10)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        return None

    def search_movie(self, title: str, year: str = "") -> list:
        p = {"query": title}
        if year:
            p["year"] = year
        data = self._get("/search/movie", p)
        return data.get("results", []) if data else []

    def get_movie(self, tmdb_id: int) -> Optional[dict]:
        return self._get(f"/movie/{tmdb_id}", {"append_to_response": "credits"})

    def search_tv(self, title: str, year: str = "") -> list:
        p = {"query": title}
        if year:
            p["first_air_date_year"] = year
        data = self._get("/search/tv", p)
        return data.get("results", []) if data else []

    def get_tv(self, tmdb_id: int) -> Optional[dict]:
        return self._get(f"/tv/{tmdb_id}", {"append_to_response": "credits"})

    def build_tmdb_data_movie(self, tmdb_id: int) -> Optional[dict]:
        """Construit le dict tmdbData attendu par l'API C411."""
        d = self.get_movie(tmdb_id)
        if not d:
            return None
        return {
            "id":               d.get("id"),
            "title":            d.get("title", ""),
            "originalTitle":    d.get("original_title", ""),
            "overview":         d.get("overview", ""),
            "releaseDate":      d.get("release_date", ""),
            "runtime":          d.get("runtime"),
            "voteAverage":      d.get("vote_average"),
            "voteCount":        d.get("vote_count"),
            "popularity":       d.get("popularity"),
            "posterPath":       d.get("poster_path", ""),
            "backdropPath":     d.get("backdrop_path", ""),
            "genres":           d.get("genres", []),
            "productionCountries": d.get("production_countries", []),
            "credits": {
                "cast": [
                    {"id": a["id"], "name": a["name"], "character": a.get("character", "")}
                    for a in d.get("credits", {}).get("cast", [])[:10]
                ],
                "crew": [
                    {"id": c["id"], "name": c["name"], "job": c.get("job", "")}
                    for c in d.get("credits", {}).get("crew", [])
                    if c.get("job") in ("Director", "Writer", "Screenplay")
                ],
            },
        }


# ═══════════════════════════════════════════════════════════════════════════════
# Génération BBCode
# ═══════════════════════════════════════════════════════════════════════════════

def _fmt_size(size_bytes: int) -> str:
    if size_bytes >= 1_073_741_824:
        return f"{size_bytes / 1_073_741_824:.2f} GiB"
    return f"{size_bytes / 1_048_576:.2f} MiB"


def generate_bbcode_movie(
    title: str,
    year: str,
    overview: str,
    poster_url: str,
    resolution: str,
    video_codec: str,
    audio_codec: str,
    audio_channels: str,
    languages: str,
    subtitles: str,
    file_size_bytes: int,
    genres: str,
    director: str,
    cast: list,          # [{"name": ..., "character": ...}]
    nfo_content: str,
    rating: float = 0.0,
    hdr: str = "",
    source: str = "",
) -> str:
    """Génère la description BBCode complète pour un film."""

    # Poster
    if poster_url and not poster_url.startswith("http"):
        poster_url = f"{TMDB_IMG_BASE}{poster_url}"

    # Casting (5 premiers)
    cast_lines = "\n".join(
        f"[b]{a['name']}[/b] ({a.get('character', '')})"
        for a in cast[:5]
        if a.get("name")
    )

    # Qualité ligne
    quality_line = resolution
    if hdr:
        quality_line += f" {hdr}"
    if source:
        quality_line += f" — {source}"

    size_hr = _fmt_size(file_size_bytes) if file_size_bytes else "Variable"
    rating_str = f"{rating:.1f}/10" if rating else "N/A"

    parts = []

    # Poster centré
    if poster_url:
        parts.append(f"[center][img]{poster_url}[/img][/center]\n")

    # Titre
    parts.append(f"[center][h2]{title} ({year})[/h2][/center]\n")

    # Métadonnées rapides
    if rating_str != "N/A":
        parts.append(f"[b]Note TMDB :[/b] {rating_str}\n")
    if genres:
        parts.append(f"[b]Genre :[/b] {genres}\n")
    if director:
        parts.append(f"[b]Réalisateur :[/b] {director}\n")

    # Synopsis
    if overview:
        parts.append(f"\n[h3]Synopsis[/h3]\n[quote]{overview}[/quote]\n")

    # Casting
    if cast_lines:
        parts.append(f"\n[h3]Casting[/h3]\n{cast_lines}\n")

    # Qualité technique
    parts.append("\n[h3]Informations techniques[/h3]\n[list]\n")
    parts.append(f"[*][b]Qualité :[/b] {quality_line}\n")
    parts.append(f"[*][b]Codec vidéo :[/b] {video_codec or 'N/A'}\n")
    parts.append(f"[*][b]Codec audio :[/b] {audio_codec or 'N/A'} {audio_channels or ''}\n")
    parts.append(f"[*][b]Langue(s) :[/b] {languages or 'N/A'}\n")
    if subtitles:
        parts.append(f"[*][b]Sous-titres :[/b] {subtitles}\n")
    parts.append(f"[*][b]Taille :[/b] {size_hr}\n")
    parts.append("[/list]\n")

    # MediaInfo en spoiler
    if nfo_content and len(nfo_content) > 20:
        parts.append(f"\n[spoiler=MediaInfo / NFO][code]{nfo_content[:3000]}[/code][/spoiler]\n")

    return "".join(parts)


# ═══════════════════════════════════════════════════════════════════════════════
# Détection automatique des options C411
# ═══════════════════════════════════════════════════════════════════════════════

def auto_detect_options(release_name: str, parsed=None) -> dict:
    """
    Détecte automatiquement les options C411 depuis le nom de release.
    Retourne un dict {"1": [...], "2": value, ...}
    """
    name_up = release_name.upper()
    options = {}

    # ── Type 1 : Langue ───────────────────────────────────────────────────────
    lang_ids = []
    if "MULTI" in name_up:
        if "VFF" in name_up or "TRUEFRENCH" in name_up:
            lang_ids = [4, 2]   # Multi + VFF
        elif "VF2" in name_up:
            lang_ids = [422]    # Multi VF2
        else:
            lang_ids = [4]      # Multi générique
    elif "TRUEFRENCH" in name_up or "VFF" in name_up:
        lang_ids = [2]
    elif "VFQ" in name_up:
        lang_ids = [6]
    elif "VOSTFR" in name_up:
        lang_ids = [8]
    elif "FRENCH" in name_up or "VF" in name_up:
        lang_ids = [2]
    else:
        lang_ids = [1]  # Anglais par défaut

    if lang_ids:
        options["1"] = lang_ids

    # ── Type 2 : Qualité ─────────────────────────────────────────────────────
    quality_id = None
    if "2160" in name_up or "4K" in name_up or "UHD" in name_up:
        if "BLURAY" in name_up or "BLU-RAY" in name_up:
            quality_id = 10   # BluRay 4K
        else:
            quality_id = 26   # WEB-DL 4K
    elif "1080" in name_up:
        if "REMUX" in name_up:
            quality_id = 12   # BluRay Remux
        elif "BLURAY" in name_up or "BLU-RAY" in name_up:
            quality_id = 14   # BluRay 1080
        elif "WEB" in name_up:
            quality_id = 25   # WEB-DL 1080
        else:
            quality_id = 16   # HDRip 1080
    elif "720" in name_up:
        quality_id = 15       # Proche 720p
    elif "576" in name_up or "DVD" in name_up:
        quality_id = 20

    if quality_id:
        options["2"] = quality_id

    return options


# ═══════════════════════════════════════════════════════════════════════════════
# Client API C411
# ═══════════════════════════════════════════════════════════════════════════════

class C411Client:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.session = requests.Session() if REQUESTS_OK else None
        if self.session:
            self.session.headers.update({
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "C411Uploader/1.0",
            })

    def _get(self, url: str) -> Optional[dict]:
        if not self.session:
            return None
        try:
            r = self.session.get(url, timeout=15)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        return None

    def get_categories(self) -> list[C411Category]:
        data = self._get(C411_API_CATS)
        if not data:
            return []
        cats = []
        items = data if isinstance(data, list) else data.get("data", [])
        for c in items:
            subs = [
                {"id": s.get("id"), "name": s.get("name")}
                for s in c.get("subcategories", [])
            ]
            cats.append(C411Category(
                id=c.get("id", 0),
                name=c.get("name", ""),
                subcategories=subs,
            ))
        return cats

    def get_options(self, subcategory_id: int) -> list[C411Option]:
        url = f"{C411_BASE_URL}/api/categories/{subcategory_id}/options"
        data = self._get(url)
        if not data:
            return []
        opts = []
        items = data if isinstance(data, list) else data.get("data", [])
        for o in items:
            opts.append(C411Option(
                type_id=o.get("id", 0),
                name=o.get("name", ""),
                slug=o.get("slug", ""),
                allows_multiple=o.get("allowsMultiple", False),
                is_required=o.get("isRequired", False),
                values=o.get("values", []),
            ))
        return opts

    def upload(self, job: UploadJob, progress_callback=None) -> UploadResult:
        """Lance l'upload vers C411 API."""
        if not self.session:
            return UploadResult(False, "requests non installé")

        if not Path(job.torrent_path).exists():
            return UploadResult(False, f"Torrent introuvable : {job.torrent_path}")
        if not Path(job.nfo_path).exists():
            return UploadResult(False, f"NFO introuvable : {job.nfo_path}")

        if progress_callback:
            progress_callback(10, "Préparation de l'upload...")

        try:
            with open(job.torrent_path, "rb") as tf, \
                 open(job.nfo_path,    "rb") as nf:

                files = {
                    "torrent": (Path(job.torrent_path).name, tf, "application/x-bittorrent"),
                    "nfo":     (Path(job.nfo_path).name,    nf, "text/plain"),
                }

                data = {
                    "title":       job.title,
                    "description": job.description,
                    "categoryId":  str(job.category_id),
                    "subcategoryId": str(job.subcategory_id),
                }

                if job.options:
                    data["options"] = json.dumps(job.options)
                if job.uploader_note:
                    data["uploaderNote"] = job.uploader_note
                if job.tmdb_data:
                    data["tmdbData"] = json.dumps(job.tmdb_data)
                if job.rawg_data:
                    data["rawgData"] = json.dumps(job.rawg_data)

                if progress_callback:
                    progress_callback(30, "Envoi en cours...")

                resp = self.session.post(
                    C411_API_UPLOAD,
                    files=files,
                    data=data,
                    timeout=120,
                )

            if progress_callback:
                progress_callback(90, "Traitement de la réponse...")

            raw = resp.text
            http_code = resp.status_code

            try:
                j = resp.json()
            except Exception:
                j = {}

            # Succès
            if http_code in (200, 201):
                torrent_url = j.get("url", j.get("link", j.get("slug", "")))
                torrent_id  = str(j.get("id", j.get("torrentId", "")))
                if torrent_url and not torrent_url.startswith("http"):
                    torrent_url = f"{C411_BASE_URL}/torrents/{torrent_url}"
                if progress_callback:
                    progress_callback(100, "Upload terminé !")
                return UploadResult(
                    success=True,
                    message="Upload réussi",
                    torrent_url=torrent_url,
                    torrent_id=torrent_id,
                    http_code=http_code,
                    raw_response=raw[:500],
                )

            # Erreur API
            err_msg = j.get("message", j.get("error", raw[:300]))
            return UploadResult(
                success=False,
                message=f"Erreur API ({http_code}) : {err_msg}",
                http_code=http_code,
                raw_response=raw[:500],
            )

        except requests.exceptions.ConnectionError:
            return UploadResult(False, "Impossible de joindre C411.org — vérifiez votre connexion.")
        except requests.exceptions.Timeout:
            return UploadResult(False, "Timeout — l'upload a pris trop de temps.")
        except Exception as e:
            return UploadResult(False, f"Erreur inattendue : {e}")

    def test_connection(self) -> tuple[bool, str]:
        """Teste la clé API en appelant /api/categories."""
        if not self.session:
            return False, "requests non installé (pip install requests)"
        try:
            r = self.session.get(C411_API_CATS, timeout=10)
            if r.status_code == 200:
                return True, "Connexion OK"
            if r.status_code == 401:
                return False, "Clé API invalide (401 Unauthorized)"
            return False, f"HTTP {r.status_code}"
        except requests.exceptions.ConnectionError:
            return False, "Impossible de joindre C411.org"
        except Exception as e:
            return False, str(e)
