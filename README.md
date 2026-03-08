# C411 Uploader

> Outil d'automatisation des uploads sur **[c411.org](https://c411.org)** — interface graphique Python/Tkinter pour la gestion complète du workflow torrent.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)
![License](https://img.shields.io/badge/License-MIT-green)
![Lines](https://img.shields.io/badge/Code-5344%20lignes-informational)
![Status](https://img.shields.io/badge/Status-Beta-orange)

---

## Présentation

C411 Uploader est une application de bureau qui centralise toutes les étapes nécessaires à la publication d'un torrent sur C411 :

- Validation du nommage selon les standards C411 en temps réel
- Génération du NFO conforme par catégorie (vidéo, audio, jeux, ebook)
- Analyse automatique MediaInfo des fichiers vidéo
- Récupération des métadonnées TMDB/RAWG
- Génération de la description BBCode
- Création du fichier `.torrent`
- Upload via l'API C411 avec gestion des brouillons
- Upload en lot depuis un dossier (queue)
- Générateur de noms de release multi-catégories

---

## Captures d'écran

> *À ajouter : captures de chaque onglet*

---

## Prérequis

| Dépendance | Obligatoire | Usage |
|---|---|---|
| Python 3.10+ | ✅ | Runtime |
| `requests` | ✅ | Upload API, TMDB |
| `pymediainfo` | ⬜ Optionnel | Analyse MediaInfo automatique dans le générateur NFO |

```bash
pip install requests
pip install pymediainfo   # optionnel mais recommandé
```

> **Note Windows** : MediaInfo doit également être installé sur le système pour que `pymediainfo` fonctionne.  
> Téléchargement : https://mediaarea.net/fr/MediaInfo/Download/Windows

---

## Installation

```bash
# 1. Cloner le dépôt
git clone https://github.com/VOTRE_USER/c411-uploader.git
cd c411-uploader

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Lancer l'application
python c411_uploader_gui.py
```

### Lancement des modules standalone

```bash
# Générateur de NFO seul
python c411_nfo.py

# Générateur de noms seul
python c411_namer.py

# Validateur de nommage en ligne de commande
python c411_scanner.py /chemin/vers/dossier
```

---

## Structure du projet

```
c411-uploader/
├── c411_uploader_gui.py   # Interface principale — point d'entrée (1861 lignes)
├── c411_engine.py         # Moteur : création torrent, TMDB, BBCode, API C411
├── c411_nfo.py            # Générateur de NFO par catégorie (4 templates)
├── c411_namer.py          # Générateur de noms C411 (17 catégories)
├── c411_scanner.py        # Validateur de nommage avec vérification d'ordre
├── c411_config.py         # Configuration persistante JSON
├── requirements.txt       # Dépendances pip
├── README.md
├── CHANGELOG.md
├── CONTRIBUTING.md
└── .gitignore
```

---

## Fonctionnalités détaillées

### 🚀 Onglet Upload
- Sélection fichier vidéo, `.torrent`, `.nfo`
- Création automatique du `.torrent` depuis la vidéo
- Validation du nommage en temps réel (conforme aux standards C411)
- Recherche TMDB avec génération automatique de la description BBCode
- Sélection des options C411 (langue, qualité, saison, épisode) chargées dynamiquement depuis l'API
- Sauvegarde en brouillon avant soumission
- Note uploader

### 📋 File d'attente
- Scan automatique d'un dossier
- Upload en lot séquentiel
- Suivi de progression par job

### 📝 Brouillons
- Liste des brouillons sauvegardés via l'API C411
- Reprise, modification, suppression

### 📜 Historique
- Journal coloré de toutes les actions
- Export en fichier texte

### ✏️ Nommage
- Génération de noms conformes pour 17 catégories :
  Films, Collections, Documentaires, Concerts, Émissions TV,
  Séries (épisode / saison / multi-saisons / intégrale),
  Musique, Jeux PC, Jeux console, eBook (unique / série / pack),
  GPS, Imprimante 3D
- Bouton **→ Upload** : transfert direct du nom vers l'onglet Upload

### 📄 NFO
- 4 templates ASCII style scène avec header C411 :
  - **Vidéo** — Films & Séries : général, technique, vidéo, pistes audio, sous-titres
  - **Audio** — Musique : infos album, qualité, tracklist
  - **Jeux/Apps** — infos, config requise, instructions d'installation
  - **eBook** — infos bibliographiques, liste de pack
- Analyse automatique via **MediaInfo** (si `pymediainfo` installé) : pré-remplit tous les champs techniques en un clic
- Bouton **→ Upload** : sauvegarde le NFO et bascule sur l'onglet Upload

### ⚙️ Paramètres
- Clé API C411
- Clé API TMDB
- Configuration Radarr et qBittorrent
- Tracker personnalisé
- Chemins par défaut

---

## Validation du nommage

Le validateur `c411_scanner.py` vérifie l'ordre strict du template C411 :

```
Titre.Année.Langue.Résolution.Source.[HDR.]CodecAudio.CodecVidéo-TEAM
```

Exemple de détection :
```
❌  Travail.D.Arabe.2002.TRUEFRENCH.DVDRip.XviD.AC3-CJS
    Ordre incorrect : 'XVID' (CodecVidéo) apparaît AVANT 'AC3' (CodecAudio)
    Suggestion     : Travail.D.Arabe.2002.TRUEFRENCH.DVDRIP.AC3.XVID-CJS.mkv

✅  Inception.2010.MULTI.1080p.BluRay.AC3.x264-GROUPE
```

---

## Configuration

La configuration est stockée dans :
- **Windows** : `%APPDATA%\C411Uploader\config.json`
- **Linux/macOS** : `~/.config/C411Uploader/config.json`

```json
{
  "api_key": "VOTRE_CLE_API_C411",
  "tmdb_api_key": "VOTRE_CLE_TMDB",
  "tracker_url": "https://c411.org/announce/...",
  "default_upload_path": "",
  "radarr_url": "",
  "radarr_api_key": "",
  "qbittorrent_url": "http://localhost:8080",
  "qbittorrent_user": "",
  "qbittorrent_password": ""
}
```

---

## Contribution

Voir [CONTRIBUTING.md](CONTRIBUTING.md).

---

## Licence

MIT — voir [LICENSE](LICENSE).

---

## Remerciements

- Communauté **C411** pour la documentation des standards
- **Fervex** pour FervexPrez, référence de la communauté P2P
- Projet **MediaInfo** / **pymediainfo**
- Équipe **TMDB** pour l'API de métadonnées
