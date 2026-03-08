# Guide de contribution

Merci de votre intérêt pour C411 Uploader. Ce document décrit comment contribuer efficacement au projet.

---

## Table des matières

- [Signaler un bug](#signaler-un-bug)
- [Proposer une fonctionnalité](#proposer-une-fonctionnalité)
- [Contribuer du code](#contribuer-du-code)
- [Standards de code](#standards-de-code)
- [Architecture du projet](#architecture-du-projet)
- [Tests](#tests)

---

## Signaler un bug

Avant d'ouvrir une issue, vérifiez qu'elle n'existe pas déjà dans les [issues ouvertes](../../issues).

**Une bonne issue de bug contient :**
- La version Python utilisée (`python --version`)
- Le système d'exploitation
- Le message d'erreur complet (copier/coller depuis la console)
- Les étapes pour reproduire le problème
- Le comportement attendu vs le comportement observé

**Template suggéré :**
```
**Environnement**
- Python : 3.x.x
- OS : Windows 11 / Ubuntu 24.04 / macOS 14
- pymediainfo : installé / non installé

**Description**
[Description claire du bug]

**Étapes pour reproduire**
1. ...
2. ...
3. ...

**Comportement attendu**
[Ce qui devrait se passer]

**Comportement observé**
[Ce qui se passe réellement]

**Message d'erreur**
```
[Traceback complet]
```
```

---

## Proposer une fonctionnalité

Ouvrez une issue avec le label `enhancement` et décrivez :
- Le problème que la fonctionnalité résoudrait
- La solution envisagée
- Les alternatives considérées
- Si possible, un exemple d'utilisation

---

## Contribuer du code

### Workflow

```bash
# 1. Fork du dépôt sur GitHub

# 2. Cloner votre fork
git clone https://github.com/VOTRE_USER/c411-uploader.git
cd c411-uploader

# 3. Créer une branche descriptive
git checkout -b fix/order-validation-webdl
git checkout -b feat/nfo-audio-templates
git checkout -b docs/update-readme

# 4. Développer et commiter
git add .
git commit -m "fix: correction parsing WEB-DL dans c411_scanner"

# 5. Pousser et ouvrir une Pull Request
git push origin fix/order-validation-webdl
```

### Convention de nommage des branches

| Préfixe | Usage |
|---|---|
| `feat/` | Nouvelle fonctionnalité |
| `fix/` | Correction de bug |
| `docs/` | Documentation uniquement |
| `refactor/` | Refactoring sans changement de comportement |
| `test/` | Ajout ou modification de tests |
| `chore/` | Maintenance (dépendances, CI, etc.) |

### Convention des messages de commit

Format : `type(scope): description courte`

```
feat(nfo): ajout template NFO pour catégorie adulte
fix(scanner): correction détection WEB-DL avec tiret
docs(readme): mise à jour section installation
refactor(engine): extraction logique TMDB dans classe dédiée
test(scanner): ajout tests ordre tokens pour séries
chore: mise à jour requirements.txt
```

Types valides : `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`

---

## Standards de code

### Style Python

- **PEP 8** — style général
- **Type hints** pour les fonctions publiques
- **Docstrings** pour les modules, classes et fonctions publiques
- Longueur de ligne : 100 caractères maximum
- Encodage : UTF-8

```python
# ✅ Bien
def generate_nfo(category: str, fields: dict, mi: Optional[dict] = None) -> str:
    """
    Point d'entrée unique du générateur NFO.
    
    Args:
        category: 'video' | 'audio' | 'game' | 'ebook'
        fields:   dict des champs du formulaire
        mi:       dict retourné par parse_mediainfo() (optionnel)
    
    Returns:
        Contenu NFO formaté en ASCII
    """
    ...

# ❌ À éviter
def gen(cat, f, m=None):
    ...
```

### Imports optionnels

Toutes les dépendances non-stdlib doivent être importées avec un guard :

```python
try:
    from pymediainfo import MediaInfo
    MEDIAINFO_OK = True
except ImportError:
    MEDIAINFO_OK = False
```

### Palette visuelle

Si vous modifiez l'interface Tkinter, utilisez **exclusivement** les constantes de palette définies en haut de chaque fichier GUI :

```python
BG, BG2, BG3, BG4     # Fonds
ACCENT, ACCENT2        # Bleu
SUCCESS, WARNING, ERROR # États
TEXT, TEXT2, BORDER    # Texte et bordures
```

N'introduisez pas de couleurs hardcodées (`"#ffffff"`, `"blue"`, etc.).

---

## Architecture du projet

```
┌─────────────────────────────────────────┐
│         c411_uploader_gui.py            │  Interface principale
│  ┌──────────┬────────┬────────────────┐ │
│  │UploadTab │NfoTab  │NamerTab  ...   │ │
│  └────┬─────┴───┬────┴────────────────┘ │
└───────┼─────────┼───────────────────────┘
        │         │
        ▼         ▼
┌───────────┐  ┌──────────┐  ┌──────────────┐  ┌─────────────┐
│c411_engine│  │c411_nfo  │  │c411_namer    │  │c411_scanner │
│           │  │          │  │              │  │             │
│ • torrent │  │ • vidéo  │  │ • 17 catég.  │  │ • parse     │
│ • TMDB    │  │ • audio  │  │ • templates  │  │ • validate  │
│ • BBCode  │  │ • game   │  │ • generate() │  │ • ordre     │
│ • API     │  │ • ebook  │  │              │  │ • suggest   │
└─────┬─────┘  └────┬─────┘  └──────────────┘  └─────────────┘
      │              │
      ▼              ▼
┌──────────────────────────┐
│      c411_config.py      │  Config JSON persistante
└──────────────────────────┘
```

**Règles d'architecture :**
- `c411_engine.py`, `c411_nfo.py`, `c411_namer.py`, `c411_scanner.py` sont **standalone** — ils fonctionnent sans l'interface GUI
- Aucun import circulaire
- La GUI ne contient pas de logique métier — elle délègue aux modules

---

## Tests

Il n'existe pas encore de suite de tests formelle. Les contributions incluant des tests sont les bienvenues.

Pour tester manuellement le validateur :

```bash
python - << 'EOF'
import sys; sys.path.insert(0, '.')
from c411_scanner import parse_release_name, _check_token_order, _build_suggested_name

name = "Votre.Release.2024.MULTI.1080p.BluRay.AC3.x264-TEAM"
p    = parse_release_name(name)
errs = _check_token_order(name, p)

if errs:
    for e in errs: print(f"❌ {e}")
    print(f"→ {_build_suggested_name(p, '.mkv')}")
else:
    print("✅ Nommage conforme")
EOF
```

Pour tester le générateur de NFO :

```bash
python c411_nfo.py   # Lance l'interface standalone
```

---

## Questions

Pour toute question, ouvrez une [Discussion](../../discussions) plutôt qu'une issue.
