#!/usr/bin/env python3
"""
Prévient dès qu'un INVITÉ est annoncé pour un prochain tournage de Quotidien
sur emissions-tv.com, pour pouvoir s'inscrire dans le public à temps.

Envoie une notification quand :
  - un invité est annoncé (ou change) pour une date de tournage ;
  - une date avec un invité était "complet" et redevient disponible.
La notif dit qui est l'invité, la date / l'heure, s'il reste des places,
et a deux boutons : « S'inscrire » et « Qui c'est ? » (recherche Google).

Où sont les invités : la page de l'émission n'affiche que les dates. Les noms
(« Avec Nordine Ganso ») sont dans la liste « Prochains tournages » des pages
d'inscription, donc le script lit la page de l'émission puis une page d'inscription.

Aucune dépendance : Python 3.8+ suffit.

Notifications (au choix, on peut mettre les deux) :
  - ntfy.sh  : appli gratuite iOS/Android, pas de compte. Variable NTFY_TOPIC.
  - Discord  : webhook d'un salon. Variable DISCORD_WEBHOOK.

Utilisation :
  python3 surveille_quotidien.py               # une vérification (cron, GitHub Actions)
  python3 surveille_quotidien.py --boucle 15   # vérifie toutes les 15 min sans s'arrêter
  python3 surveille_quotidien.py --liste       # affiche les prochains tournages + invités
  python3 surveille_quotidien.py --test        # envoie une notification de test
"""

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://emissions-tv.com"
PAGE_EMISSION = BASE + "/emissions/393/quotidien"
FICHIER_ETAT = Path(os.environ.get("FICHIER_ETAT", Path(__file__).with_name("etat_invites.json")))
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK", "").strip()

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def telecharger(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "fr-FR,fr"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def texte(fragment: str) -> str:
    """Retire les balises, décode les &#039; etc., et nettoie les espaces."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def lien_inscription(tid: str) -> str:
    return f"{BASE}/shootings/placements/{tid}/quotidien"


def extraire_tournages(page_inscription: str) -> dict:
    """Lit la liste « Prochains tournages » d'une page d'inscription.
    Renvoie {id: {jour, heure, invite, statut, lien}}."""
    tournages = {}
    for bloc in page_inscription.split('class="emission-item"')[1:]:
        bloc = bloc.split('class="emission-item"')[0]
        m_id = re.search(r'data-testid="sidebar-next-(?:register|full)-(\d+)"', bloc)
        m_nom = re.search(r'class="name"[^>]*>(.*?)</div>', bloc, re.S)
        if not m_id or not m_nom or "QUOTIDIEN" not in texte(m_nom.group(1)).upper():
            continue
        m_jour = re.search(r'class="day"[^>]*>(.*?)</div>', bloc, re.S)
        m_heure = re.search(r'class="date"[^>]*>(.*?)</div>', bloc, re.S)
        # Texte entre le nom de l'émission et l'adresse : « Avec X - Emission enregistrée »
        apres_nom = bloc[m_nom.end():].split('class="location"')[0]
        m_avec = re.search(r"\bAvec\s+(.+?)\s*(?:-\s*Emission|$)", texte(apres_nom), re.I)
        tid = m_id.group(1)
        tournages[tid] = {
            "jour": texte(m_jour.group(1)) if m_jour else "?",
            "heure": texte(m_heure.group(1)) if m_heure else "?",
            "invite": m_avec.group(1).strip() if m_avec else "",
            "statut": "complet" if 'class="full"' in bloc else "ouvert",
            "lien": lien_inscription(tid),
        }
    return tournages


def recuperer_tournages() -> dict:
    page = telecharger(PAGE_EMISSION)
    ids = re.findall(r'data-testid="next-shooting-(\d+)"', page)
    if not ids:
        raise RuntimeError("Aucun tournage trouvé sur la page de l'émission (page changée ?).")
    # N'importe quelle page d'inscription contient la liste complète avec les invités.
    for tid in ids:
        try:
            tournages = extraire_tournages(telecharger(lien_inscription(tid)))
        except Exception as e:
            print(f"  page d'inscription {tid} illisible : {e}", file=sys.stderr)
            continue
        if tournages:
            return tournages
    raise RuntimeError("Impossible de lire la liste des tournages avec les invités (page changée ?).")


def notifier(titre: str, message: str, lien: str, invite: str = "") -> None:
    print(f"[NOTIF] {titre}\n        {message}\n        {lien}")
    if NTFY_TOPIC:
        actions = f"view, S'inscrire, {lien}"
        if invite:
            google = "https://www.google.com/search?q=" + urllib.parse.quote(invite)
            actions += f"; view, Qui c'est ?, {google}"
        try:
            req = urllib.request.Request(
                f"https://ntfy.sh/{NTFY_TOPIC}",
                data=message.encode("utf-8"),
                headers={
                    "Title": titre.encode("utf-8"),
                    "Click": lien,
                    "Actions": actions.encode("utf-8"),
                    "Tags": "tv,star",
                    "Priority": "high",
                },
            )
            urllib.request.urlopen(req, timeout=15).close()
        except Exception as e:
            print(f"  ! ntfy a échoué : {e}", file=sys.stderr)
    if DISCORD_WEBHOOK:
        try:
            corps = json.dumps({"content": f"**{titre}**\n{message}\n{lien}"}).encode("utf-8")
            req = urllib.request.Request(
                DISCORD_WEBHOOK, data=corps, headers={"Content-Type": "application/json", "User-Agent": UA}
            )
            urllib.request.urlopen(req, timeout=15).close()
        except Exception as e:
            print(f"  ! Discord a échoué : {e}", file=sys.stderr)
    if not NTFY_TOPIC and not DISCORD_WEBHOOK:
        print("  (aucune notification envoyée : définis NTFY_TOPIC ou DISCORD_WEBHOOK)")


def details(t: dict) -> str:
    places = "places dispo, inscris-toi vite !" if t["statut"] == "ouvert" else "complet pour l'instant"
    return f"Tournage le {t['jour']} à {t['heure']} — {places}"


def verifier() -> None:
    actuels = recuperer_tournages()
    premier_lancement = not FICHIER_ETAT.exists()
    anciens = {} if premier_lancement else json.loads(FICHIER_ETAT.read_text(encoding="utf-8"))

    if premier_lancement:
        print(f"Premier lancement : {len(actuels)} tournage(s) mémorisé(s), pas de notification.")
        print("Astuce : --liste pour voir les invités déjà annoncés.")
    else:
        nb = 0
        for tid, t in actuels.items():
            avant = anciens.get(tid, {})
            if t["invite"] and t["invite"] != avant.get("invite"):
                notifier(f"Invité Quotidien : {t['invite']}", details(t), t["lien"], t["invite"])
                nb += 1
            elif t["invite"] and avant.get("statut") == "complet" and t["statut"] == "ouvert":
                notifier(f"Places libérées : {t['invite']}", details(t), t["lien"], t["invite"])
                nb += 1
        print(f"{time.strftime('%d/%m %H:%M')} — {len(actuels)} tournage(s) vérifié(s), {nb} notification(s).")

    FICHIER_ETAT.write_text(json.dumps(actuels, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description="Prévient quand un invité est annoncé pour un tournage de Quotidien")
    p.add_argument("--boucle", type=float, metavar="MINUTES", help="vérifier en continu toutes les N minutes")
    p.add_argument("--liste", action="store_true", help="afficher les prochains tournages et leurs invités")
    p.add_argument("--test", action="store_true", help="envoyer une notification de test puis quitter")
    args = p.parse_args()

    if args.test:
        notifier("Test Quotidien", "Si tu vois ça, les notifications marchent.", PAGE_EMISSION, "Yann Barthès")
    elif args.liste:
        for t in recuperer_tournages().values():
            print(f"{t['jour']} {t['heure']:>5}  [{t['statut']:7}]  {t['invite'] or '(invité pas encore annoncé)'}")
    elif not args.boucle:
        verifier()
    else:
        while True:
            try:
                verifier()
            except Exception as e:  # une coupure réseau ne doit pas arrêter la surveillance
                print(f"Erreur : {e}", file=sys.stderr)
            time.sleep(max(args.boucle, 5) * 60)


if __name__ == "__main__":
    main()
