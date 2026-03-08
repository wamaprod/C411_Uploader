# Politique de sécurité

## Versions supportées

| Version | Support sécurité |
|---|---|
| 1.2.x | ✅ Actif |
| 1.1.x | ⚠️ Correctifs critiques uniquement |
| < 1.1 | ❌ Non supporté |

## Signaler une vulnérabilité

**Ne pas ouvrir une issue publique pour un problème de sécurité.**

Si vous découvrez une vulnérabilité (ex: fuite de clé API, injection, exécution de code arbitraire), contactez-nous via les [Security Advisories](../../security/advisories) de GitHub, ou ouvrez un rapport privé.

Indiquez :
- La nature du problème
- Les étapes pour le reproduire
- L'impact potentiel

Nous nous engageons à répondre sous 72 heures et à publier un correctif dans les 14 jours si la vulnérabilité est confirmée.

## Bonnes pratiques pour les utilisateurs

- **Ne versionnez jamais `config.json`** — il contient vos clés API C411 et TMDB. Le `.gitignore` fourni l'exclut par défaut.
- Utilisez des clés API avec les permissions minimales nécessaires.
- Ne partagez pas votre clé API C411 — elle est personnelle et liée à votre compte.
