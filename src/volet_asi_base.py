import os
import sqlite3
from datetime import date
import requests
from dotenv import load_dotenv

load_dotenv()
DB_PATH = os.getenv("DB_PATH", "data/observatoire.db")
AUJOURDHUI = date.today().isoformat()


def executer_volet_asi():
    if not os.path.exists(DB_PATH):
        print(f"Erreur : Base de données {DB_PATH} introuvable.")
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT libelle, version, serveur, exposition FROM inventaire_si")
    composants = cur.fetchall()
    conn.close()

    if not composants:
        print("La table inventaire_si est vide.")
        return

    slugs_eol = {
        "nginx": "nginx",
        "apache": "apache",
        "postgresql": "postgresql",
        "postgres": "postgresql",
        "mysql": "mysql",
        "mariadb": "mariadb",
        "php": "php",
        "python": "python",
        "ubuntu": "ubuntu",
        "debian": "debian",
        "redis": "redis",
        "nodejs": "nodejs",
        "node.js": "nodejs",
        "openssl": "openssl",
    }

    analyse = []
    for libelle, version, serveur, exposition in composants:
        nom_cle = libelle.lower().split()[0]
        slug = slugs_eol.get(nom_cle, nom_cle)
        cycle = ".".join(version.split(".")[:2])
        est_eol = False
        date_eol = "Inconnue"
        derniere_version = "N/A"

        try:
            resp = requests.get(f"https://endoflife.date{slug}.json", timeout=8)
            if resp.status_code == 200:
                cycles = resp.json()
                if cycles:
                    derniere_version = str(cycles[0].get("latest", cycles[0].get("cycle", "N/A")))
                for c in cycles:
                    c_str = str(c.get("cycle", ""))
                    if version.startswith(c_str) or cycle == c_str:
                        eol_val = c.get("eol")
                        if isinstance(eol_val, bool):
                            est_eol = eol_val
                            date_eol = "Dépassée" if eol_val else "Support actif"
                        elif isinstance(eol_val, str):
                            date_eol = eol_val
                            est_eol = eol_val < AUJOURDHUI
                        break
        except Exception:
            date_eol = "Erreur API"

        est_expose = any(mot in exposition.lower() for mot in ["internet", "public", "externe"])
        if est_eol and est_expose:
            priorite = 1
            niveau = "P1 - URGENT (Fin de vie + Exposé Internet)"
        elif est_eol:
            priorite = 2
            niveau = "P2 - ÉLEVÉE (Fin de vie + Réseau interne)"
        else:
            priorite = 3
            niveau = "P3 - NORMALE (Version maintenue)"

        analyse.append({
            "priorite": priorite,
            "niveau": niveau,
            "libelle": libelle,
            "version": version,
            "serveur": serveur,
            "exposition": exposition,
            "date_eol": date_eol,
            "cible": derniere_version,
        })

    analyse.sort(key=lambda x: x["priorite"])

    print("=================================================================")
    print("   PLAN DE MISE À JOUR ORDONNÉ — VOLET ASI (VERSION DE BASE)")
    print("=================================================================")
    for idx, item in enumerate(analyse, 1):
        print(f"{idx}. [{item['niveau']}]")
        print(f"   Composant : {item['libelle']} {item['version']} (Serveur : {item['serveur']} | Exposition : {item['exposition']})")
        print(f"   Fin de support (EOL) : {item['date_eol']} -> Migrer vers la branche {item['cible']}\n")

    print("Planification quotidienne recommandée (crontab) :")
    print("0 6 * * * cd /chemin/vers/observatoire-wouri && /chemin/vers/.venv/bin/python main.py >> logs/cron.log 2>&1")
    print("=================================================================")


if __name__ == "__main__":
    executer_volet_asi()
