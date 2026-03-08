# Changelog

Toutes les modifications notables de ce projet sont documentées dans ce fichier.

Format basé sur [Keep a Changelog](https://keepachangelog.com/fr/1.0.0/),
versionnement selon [Semantic Versioning](https://semver.org/lang/fr/).

---

## [1.2.0] — 2026-03-08

### Ajouté
- **Générateur de NFO** (`c411_nfo.py`) — nouvel onglet dédié `📄 NFO`
  - 4 templates ASCII style scène avec header C411 : vidéo, audio, jeux/apps, ebook
  - Analyse automatique MediaInfo via `pymediainfo` (optionnel) : codec vidéo/audio, résolution, HDR, pistes, sous-titres
  - Pré-remplissage automatique des champs depuis l'analyse
  - Prévisualisation en temps réel dans l'interface
  - Copie presse-papier, sauvegarde `.nfo`, transfert direct vers l'onglet Upload
  - Fonctionne aussi en standalone : `python c411_nfo.py`

### Modifié
- Onglet NFO intégré entre Nommage et Paramètres dans le notebook
- Callback `_on_nfo_saved` ajouté dans `C411UploaderApp` — pré-remplit le champ NFO de l'onglet Upload et y bascule automatiquement
- Import optionnel avec guard `NFO_OK` (pas de crash si `c411_nfo.py` absent)

---

## [1.1.0] — 2026-03-08

### Ajouté
- **Validation d'ordre des tokens** dans `c411_scanner.py`
  - Vérification de la séquence stricte : `Titre > Année > Langue > Résolution > Source > HDR > CodecAudio > CodecVidéo`
  - Message d'erreur précis indiquant les deux éléments mal ordonnés et le template attendu
  - Fonction `_check_token_order()` indépendante et testable
- `_build_suggested_name()` reconstruit toujours le nom dans le bon ordre — sert de correction automatique

### Corrigé
- `WEB-DL` fragmenté en `["WEB", "DL"]` lors du split par point — normalisation des sources composées avant parsing
- Dernier token `CodecVidéo-TEAM` (ex: `XviD-CJS`) mal nettoyé du tag team lors de l'analyse des positions
- Détection manquante de `AC3` quand collé au tag team en fin de nom

---

## [1.0.0] — 2026-03-08

### Ajouté
- **Interface principale** `c411_uploader_gui.py` — 6 onglets Tkinter
  - `🚀 Upload` — formulaire complet avec validation temps réel
  - `📋 File d'attente` — batch upload depuis dossier
  - `📝 Brouillons` — API `/api/user/drafts` (liste, reprise, suppression)
  - `📜 Historique` — journal coloré exportable
  - `✏️ Nommage` — générateur de noms intégré
  - `⚙️ Paramètres` — configuration API, TMDB, Radarr, qBittorrent

- **Moteur** `c411_engine.py`
  - Création de fichier `.torrent` (hachage pièces, announce, flag privé)
  - Intégration TMDB : recherche film/série, récupération métadonnées complètes
  - Génération description BBCode (synopsis, affiche, informations, qualité, spoiler MediaInfo)
  - Upload multipart/form-data vers `POST https://c411.org/api/torrents`
  - Sauvegarde/récupération brouillons (base64 torrent/NFO)

- **Générateur de noms** `c411_namer.py` — 17 catégories
  - Films, Collections, Documentaires, Concerts, Émissions TV
  - Séries : épisode, saison unique, multi-saisons, intégrale
  - Musique (albums, podcasts, samples)
  - Jeux PC (Scene, Repack, Portable, GOG, VR), Jeux console (PlayStation, Xbox, Nintendo)
  - eBook (titre unique, membre de série, pack), Presse/Magazines
  - GPS, Imprimante 3D
  - Callback `on_name_generated` → transfert vers onglet Upload

- **Validateur** `c411_scanner.py`
  - Vérification : séparateur point, pas d'accents, tag TEAM, présence langue/codec/source
  - Parseur complet `parse_release_name()` → `ParsedRelease` dataclass
  - Scanner de dossier récursif avec rapport coloré
  - Export JSON des résultats
  - Résolution optionnelle pour sources < 720p

- **Configuration** `c411_config.py`
  - Stockage JSON persistant (`%APPDATA%` Windows / `~/.config` Linux/macOS)
  - Champs : clés API C411 et TMDB, tracker URL, Radarr, qBittorrent, chemins

---

## Types de changements

| Type | Description |
|---|---|
| `Ajouté` | Nouvelles fonctionnalités |
| `Modifié` | Modifications de fonctionnalités existantes |
| `Déprécié` | Fonctionnalités qui seront supprimées dans les prochaines versions |
| `Supprimé` | Fonctionnalités supprimées |
| `Corrigé` | Corrections de bugs |
| `Sécurité` | Corrections de vulnérabilités |
