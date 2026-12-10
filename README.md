# Alerte invités Quotidien → s'inscrire dans le public

Envoie une notification sur le téléphone **dès qu'un invité est annoncé pour un prochain tournage**
de Quotidien sur [emissions-tv.com](https://emissions-tv.com/emissions/393/quotidien),
pour pouvoir s'inscrire à temps si l'invité intéresse.

Exemple de notif :
> **Invité Quotidien : Nordine Ganso**
> Tournage le Mercredi 16 Décembre 2026 à 17:30 — places dispo, inscris-toi vite !
> [S'inscrire]  [Qui c'est ?]

Notifie aussi quand une date avec un invité était **complète et redevient disponible**.

## Recevoir les notifs

1. Installer l'appli gratuite **ntfy** (Play Store / App Store).
2. Appuyer sur **+** et s'abonner au sujet **`quotidien-kiran-1b24d1d0`**.

C'est tout : GitHub Actions lance le script toutes les ~15 min (gratuit sur un dépôt public).

## Fonctionnement

- Les noms des invités ne sont pas sur la page de l'émission : ils sont dans la liste
  « Prochains tournages » des pages d'inscription. Le script les lit là.
- `etat_invites.json` garde ce qui a déjà été vu, pour ne notifier que les nouveautés.
- Pour changer de sujet ntfy sans le rendre public : Settings → Secrets and variables → Actions →
  New repository secret `NTFY_TOPIC` (prioritaire sur celui écrit dans le workflow).
- Onglet **Actions** → « Invités Quotidien » → **Run workflow** pour lancer une vérification à la main.

## En local

```bash
export NTFY_TOPIC=quotidien-kiran-1b24d1d0
python3 surveille_quotidien.py --test         # notif de test
python3 surveille_quotidien.py --liste        # prochains tournages et leurs invités
python3 surveille_quotidien.py --boucle 15    # vérifie toutes les 15 min
```

L'inscription elle-même se fait à la main sur emissions-tv.com (il faut un compte sur le site).
