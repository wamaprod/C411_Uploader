"""
c411_config.py
--------------
Gestion de la configuration persistante (JSON).
Stockée dans %APPDATA%/C411Uploader/config.json (Windows)
ou ~/.config/C411Uploader/config.json (Linux/Mac).
"""

import json
import os
import sys
from pathlib import Path


def _config_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA", Path.home())
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")
    d = Path(base) / "C411Uploader"
    d.mkdir(parents=True, exist_ok=True)
    return d


CONFIG_PATH = _config_dir() / "config.json"

DEFAULTS = {
    # API
    "c411_api_key":    "",
    "tmdb_api_key":    "",

    # Radarr
    "radarr_url":      "http://localhost:7878",
    "radarr_api_key":  "",

    # qBittorrent
    "qb_url":          "http://localhost:8080",
    "qb_user":         "admin",
    "qb_pass":         "",

    # Tracker
    "tracker_url":     "https://tracker.c411.org/announce?passkey=",

    # Chemins
    "output_dir":      str(Path.home() / "C411Uploads"),
    "source_tag":      "c411",

    # Comportement
    "auto_tmdb":       True,
    "max_uploads":     5,
    "piece_length_kb": 512,

    # Fenêtre
    "window_geometry": "1200x800",
}


class Config:
    def __init__(self):
        self._data = dict(DEFAULTS)
        self.load()

    def load(self):
        if CONFIG_PATH.exists():
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                self._data.update(saved)
            except Exception:
                pass

    def save(self):
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[Config] Erreur sauvegarde : {e}")

    def get(self, key: str, default=None):
        return self._data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value):
        self._data[key] = value

    def update(self, d: dict):
        self._data.update(d)
        self.save()

    def __getitem__(self, key):
        return self._data.get(key, DEFAULTS.get(key))

    def __setitem__(self, key, value):
        self._data[key] = value

    @property
    def output_dir(self) -> Path:
        p = Path(self._data.get("output_dir", DEFAULTS["output_dir"]))
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def torrents_dir(self) -> Path:
        d = self.output_dir / "torrents"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def nfo_dir(self) -> Path:
        d = self.output_dir / "nfo"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def logs_dir(self) -> Path:
        d = self.output_dir / "logs"
        d.mkdir(parents=True, exist_ok=True)
        return d
