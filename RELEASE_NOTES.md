# Release Notes — v1.2.0

**Date de publication :** 2026-03-08  
**Type :** Fonctionnalité majeure + correctifs

---

## ✨ Nouveautés

### 📄 Générateur de NFO intégré

Le point central de cette version est l'ajout d'un générateur de NFO complet directement dans l'application, accessible via le nouvel onglet **📄 NFO**.

**4 templates conformes aux standards C411 :**

| Catégorie | Contenu généré |
|---|---|
| 🎬 Film / Série | Informations générales, vidéo, pistes audio numérotées, sous-titres, source VOD |
| 🎶 Audio / Musique | Infos album, qualité (codec/bitrate/fréquence), tracklist complète |
| 🎮 Jeux / Applications | Configuration requise, instructions d'installation étape par étape, type de crack |
| 📚 eBook | Bibliographie complète, ISBN, liste de contenu pour les packs |

Tous les templates utilisent le format ASCII style scène avec le **header C411** officiel.

**Analyse MediaInfo automatique :**

Si `pymediainfo` est installé, un clic sur ⚡ Analyser extrait automatiquement depuis le fichier vidéo :
- Codec vidéo, profil, résolution, bitrate, fréquence d'images, profondeur de couleur
- Flags HDR (HDR10, HDR10+, Dolby Vision)
- Toutes les pistes audio avec codec, canaux, bitrate et langue
- Tous les sous-titres avec format, langue et indicateur forcé

Sans `pymediainfo`, tous les champs restent accessibles en saisie manuelle — un bandeau orange l'indique dans l'interface.

**Workflow intégré :**

Le bouton **→ Upload** sauvegarde le NFO généré dans un fichier temporaire, le pré-remplit dans le champ NFO de l'onglet Upload et y bascule automatiquement.

---

### ✅ Validation de l'ordre des tokens

Le validateur de nommage (`c411_scanner.py`) vérifie désormais non seulement la **présence** des éléments mais aussi leur **ordre** dans le nom de release.

**Template C411 contrôlé :**
```
Titre . Année . Langue . Résolution . Source . [HDR] . CodecAudio . CodecVidéo - TEAM
```

**Exemple de détection :**
```
Travail.D.Arabe.2002.TRUEFRENCH.DVDRip.XviD.AC3-CJS

  ❌  Ordre incorrect : 'XVID' (CodecVidéo) apparaît AVANT 'AC3' (CodecAudio)
      Template attendu : …CodecAudio.CodecVidéo…
  →   Travail.D.Arabe.2002.TRUEFRENCH.DVDRIP.AC3.XVID-CJS.mkv
```

La suggestion de nom corrigé est toujours générée dans le bon ordre.

---

## 🐛 Corrections

### Parsing `WEB-DL` dans c411_scanner
`WEB-DL` était fragmenté en deux tokens `["WEB", "DL"]` lors du split par point, empêchant la reconnaissance de la source. Correction : normalisation des sources composées (avec tiret) avant le découpage.

### Tag team collé au codec vidéo
Le token final `XviD-CJS` n'était pas correctement nettoyé du tag team lors de l'analyse des positions, provoquant une non-détection du codec vidéo. Correction : le tag team est retiré en amont avant la construction de `parts_lower`.

### Non-détection du codec audio en fin de nom
Lorsque le codec audio était le dernier élément avant le tag team (`...AC3-CJS`), il n'était pas reconnu. Correction liée au fix précédent.

---

## 📦 Installation / Mise à jour

```bash
# Nouvelle installation
git clone https://github.com/VOTRE_USER/c411-uploader.git
cd c411-uploader
pip install -r requirements.txt
python c411_uploader_gui.py

# Mise à jour depuis v1.1.0
git pull
# Aucune nouvelle dépendance obligatoire
# Optionnel : pip install pymediainfo  (pour l'analyse NFO automatique)
```

### Nouveau fichier à inclure

Cette version ajoute `c411_nfo.py`. Assurez-vous que ce fichier est présent dans le même dossier que `c411_uploader_gui.py`. Sans lui, l'onglet NFO affiche un panneau vide mais l'application reste pleinement fonctionnelle.

---

## 🔄 Compatibilité

| Élément | Statut |
|---|---|
| Config existante (`config.json`) | ✅ Compatible — aucune migration nécessaire |
| Python 3.10+ | ✅ Requis |
| Python 3.9 | ⚠️ Non testé |
| `pymediainfo` | ⬜ Optionnel — dégradation gracieuse si absent |

---

## 📋 Fichiers modifiés

| Fichier | Changement |
|---|---|
| `c411_nfo.py` | ✨ Nouveau |
| `c411_uploader_gui.py` | ✨ Import NfoTab, onglet NFO, callback `_on_nfo_saved` |
| `c411_scanner.py` | 🐛 Fix parsing WEB-DL + tag team, ✨ `_check_token_order()` |

---

## 🔮 Roadmap v1.3.0

- Intégration Radarr (récupération automatique des métadonnées depuis les fichiers)
- Seed automatique via qBittorrent après upload réussi
- Vérification des doublons avant soumission (recherche par hash ou titre)
- Templates NFO personnalisables
- Tests unitaires automatisés

---

*Pour l'historique complet, voir [CHANGELOG.md](CHANGELOG.md).*
