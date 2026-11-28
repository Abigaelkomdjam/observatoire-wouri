import os
import re
import time
import sqlite3
from datetime import date
from collections import Counter

import requests
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "data/observatoire.db")
LOG_INCIDENT_PATH = "data/journaux/incident-2026-11-03.log"
RAPPORT_MD_PATH = "rapport_quotidien.md"
AUJOURDHUI = date.today().isoformat()


def analyser_categorie(conn: sqlite3.Connection) -> dict:
    cur = conn.cursor()
    cur.execute("SELECT valeur FROM config_observatoire WHERE cle = 'categorie_suivie'")
    row = cur.fetchone()
    categorie = row[0] if row else "Roman"

    cur.execute("""
        SELECT COUNT(*), AVG(prix), SUM(CASE WHEN en_stock = 0 THEN 1 ELSE 0 END)
        FROM livres WHERE categorie = ?
    """, (categorie,))
    nb_titres, prix_moyen, ruptures = cur.fetchone()

    cur.execute("""
        SELECT titre, note, prix FROM livres
        WHERE categorie = ?
        ORDER BY note DESC, prix ASC
        LIMIT 3
    """, (categorie,))
    top3 = cur.fetchall()

    return {
        "categorie": categorie,
        "nb_titres": nb_titres or 0,
        "prix_moyen": prix_moyen or 0.0,
        "ruptures": ruptures or 0,
        "top3": top3,
    }


def rapprocher_factures(conn: sqlite3.Connection) -> tuple[list, list]:
    """Compare les prix facturés au catalogue (ISBN sans tirets) et vérifie les totaux."""
    cur = conn.cursor()

    cur.execute("""
        SELECT 
            lf.numero_facture,
            lf.isbn,
            COALESCE(l.titre, lf.titre) AS titre,
            lf.quantite,
            lf.prix_unitaire AS prix_facture,
            l.prix AS prix_catalogue,
            (lf.prix_unitaire - l.prix) AS ecart_unitaire
        FROM lignes_factures lf
        LEFT JOIN livres l ON REPLACE(lf.isbn, '-', '') = REPLACE(l.isbn, '-', '')
        WHERE l.prix IS NULL OR ABS(lf.prix_unitaire - l.prix) > 0.01
    """)
    ecarts_prix = cur.fetchall()

    cur.execute("""
        SELECT 
            f.numero_facture,
            f.date_facture,
            f.total_affiche,
            COALESCE(SUM(lf.total_ligne), 0) AS somme_lignes,
            (f.total_affiche - COALESCE(SUM(lf.total_ligne), 0)) AS ecart_total
        FROM factures f
        LEFT JOIN lignes_factures lf ON f.numero_facture = lf.numero_facture
        GROUP BY f.numero_facture
        HAVING ABS(f.total_affiche - COALESCE(SUM(lf.total_ligne), 0)) > 0.01
    """)
    ecarts_totaux = cur.fetchall()

    return ecarts_prix, ecarts_totaux


def verifier_eol_inventaire(conn: sqlite3.Connection) -> list[dict]:
    """Interroge endoflife.date pour chaque composant de l'inventaire."""
    cur = conn.cursor()
    cur.execute("SELECT libelle, version, serveur, exposition FROM inventaire_si")
    composants = cur.fetchall()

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

    resultats = []
    for libelle, version, serveur, exposition in composants:
        nom_cle = libelle.lower().split()[0]
        slug = slugs_eol.get(nom_cle, nom_cle)
        cycle = ".".join(version.split(".")[:2])
        statut = "Inconnu"
        date_eol = "N/A"

        try:
            resp = requests.get(f"https://endoflife.date{slug}.json", timeout=8)
            if resp.status_code == 200:
                cycles = resp.json()
                for c in cycles:
                    c_str = str(c.get("cycle", ""))
                    if version.startswith(c_str) or cycle == c_str:
                        eol_val = c.get("eol")
                        if isinstance(eol_val, bool):
                            statut = "FIN DE VIE (EOL)" if eol_val else "Maintenu"
                            date_eol = "Dépassée" if eol_val else "Active"
                        elif isinstance(eol_val, str):
                            date_eol = eol_val
                            statut = "FIN DE VIE (EOL)" if eol_val < AUJOURDHUI else "Maintenu"
                        break
        except Exception:
            statut = "Erreur API"

        resultats.append({
            "libelle": libelle,
            "version": version,
            "serveur": serveur,
            "exposition": exposition,
            "statut": statut,
            "date_eol": date_eol,
        })
    return resultats


def verifier_vuln_critiques(composants_eol: list[dict]) -> list[str]:
    """Vérifie via l'API NVD les CVE critiques récentes pour les composants exposés."""
    alertes = []
    api_key = os.getenv("NVD_API_KEY", "")
    headers = {"apiKey": api_key} if api_key else {}

    for comp in composants_eol:
        if "internet" not in comp["exposition"].lower() and "public" not in comp["exposition"].lower():
            continue
        mot_cle = f"{comp['libelle']} {comp['version']}"
        try:
            if not api_key:
                time.sleep(6)
            resp = requests.get(
                "https://nist.gov",
                params={"keywordSearch": mot_cle, "cvssV3Severity": "CRITICAL", "resultsPerPage": 3},
                headers=headers,
                timeout=10,
            )
            if resp.status_code == 200:
                data = resp.json()
                total_cve = data.get("totalResults", 0)
                if total_cve > 0:
                    cves = [v["cve"]["id"] for v in data.get("vulnerabilities", [])]
                    alertes.append(
                        f"**{comp['libelle']} {comp['version']}** ({comp['serveur']}) : "
                        f"{total_cve} CVE critique(s) (ex: {', '.join(cves)})"
                    )
        except Exception:
            pass
    return alertes


def analyser_anomalies_trafic() -> dict:
    """Analyse rapide du journal de l'incident du 3 novembre."""
    if not os.path.exists(LOG_INCIDENT_PATH):
        return {"erreur": "Fichier journal introuvable."}

    pattern = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) (\S+) [^"]+" (\d{3}) \S+ "[^"]*" "([^"]*)"')
    compteur_ip = Counter()
    details_ip = {}
    total_lignes = 0

    with open(LOG_INCIDENT_PATH, "r", encoding="utf-8", errors="ignore") as f:
        for ligne in f:
            m = pattern.match(ligne)
            if m:
                total_lignes += 1
                ip, horodatage, methode, url, code, ua = m.groups()
                compteur_ip[ip] += 1
                if ip not in details_ip:
                    details_ip[ip] = {"ua": ua, "debut": horodatage, "fin": horodatage, "429": 0}
                details_ip[ip]["fin"] = horodatage
                if code == "429":
                    details_ip[ip]["429"] += 1

    if not compteur_ip:
        return {"erreur": "Format de log non reconnu."}

    ip_suspecte, nb_req = compteur_ip.most_common(1)[0]
    infos = details_ip[ip_suspecte]
    return {
        "total_lignes": total_lignes,
        "ip_suspecte": ip_suspecte,
        "nb_requetes": nb_req,
        "user_agent": infos["ua"],
        "periode": f"{infos['debut']} -> {infos['fin']}",
        "reponses_429": infos["429"],
    }


def generer_rapport():
    conn = sqlite3.connect(DB_PATH)
    stats_cat = analyser_categorie(conn)
    ecarts_prix, ecarts_totaux = rapprocher_factures(conn)
    composants_eol = verifier_eol_inventaire(conn)
    alertes_cve = verifier_vuln_critiques(composants_eol)
    trafic = analyser_anomalies_trafic()
    conn.close()

    lignes_md = [
        "# Observatoire quotidien du SI — Librairie Wouri",
        f"**Date du rapport :** {AUJOURDHUI} | **Périmètre :** Catalogue, Facturation, SI & Trafic\n",
        f"## 1. État du catalogue (Catégorie suivie : {stats_cat['categorie']})",
        f"- **Nombre de titres :** {stats_cat['nb_titres']}",
        f"- **Prix moyen :** {stats_cat['prix_moyen']:.2f} FCFA",
        f"- **Ruptures de stock :** {stats_cat['ruptures']}",
        "- **Top 3 des livres les mieux notés :**",
    ]
    for titre, note, prix in stats_cat["top3"]:
        lignes_md.append(f"  - *{titre}* — Note : {note}/5 | Prix : {prix:.0f} FCFA")

    lignes_md.append("\n## 2. Contrôle de cohérence des factures")
    if not ecarts_prix and not ecarts_totaux:
        lignes_md.append("- Aucune anomalie de facturation détectée.")
    else:
        if ecarts_prix:
            lignes_md.append("### Écarts de prix unitaires (Facture vs Catalogue)")
            lignes_md.append("| Facture | ISBN | Titre | Qté | Prix Facturé | Prix Catalogue | Écart Unitaire |")
            lignes_md.append("| :--- | :--- | :--- | :---: | :---: | :---: | :---: |")
            for fac, isbn, titre, qte, pf, pc, ecart in ecarts_prix:
                pc_str = f"{pc:.0f} FCFA" if pc is not None else "Absent du catalogue"
                ecart_str = f"{ecart:+.0f} FCFA" if ecart is not None else "N/A"
                lignes_md.append(f"| {fac} | {isbn} | {titre} | {qte} | {pf:.0f} FCFA | {pc_str} | **{ecart_str}** |")

        if ecarts_totaux:
            lignes_md.append("\n### Factures dont le Total TTC diffère de la somme des lignes")
            lignes_md.append("| Facture | Date | Total TTC Affiché | Somme des Lignes | Écart |")
            lignes_md.append("| :--- | :--- | :---: | :---: | :---: |")
            for fac, dt, tot_aff, som_lig, ecart_tot in ecarts_totaux:
                lignes_md.append(f"| {fac} | {dt} | {tot_aff:.0f} FCFA | {som_lig:.0f} FCFA | **{ecart_tot:+.0f} FCFA** |")

    lignes_md.append("\n## 3. Composants logiciels et fin de vie (End-of-Life)")
    lignes_md.append("| Composant | Version | Serveur | Exposition | Statut | Date EOL |")
    lignes_md.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
    for c in composants_eol:
        lignes_md.append(f"| {c['libelle']} | {c['version']} | {c['serveur']} | {c['exposition']} | {c['statut']} | {c['date_eol']} |"
)
        lignes_md.append("\n## 4. Vulnérabilités critiques identifiées (NVD)")
    if alertes_cve:
     for alerte in alertes_cve:
       lignes_md.append(f"- {alerte}")
    else:
       lignes_md.append("- Aucune CVE critique remontée automatiquement sur les composants exposés (vérifier CERT-FR en complément).")
       lignes_md.append("\n## 5. Anomalies de trafic (Journal du 3 novembre 2026)")
       if "erreur" in trafic:
        lignes_md.append(f"- {trafic['erreur']}")
       else:
        lignes_md.append(
f"- IP source principale : {trafic['ip_suspecte']} ({trafic['nb_requetes']} requêtes sur {trafic['total_lignes']} au total)"
)
        lignes_md.append(f"- User-Agent : {trafic['user_agent']}")
        lignes_md.append(f"- Période d'activité : {trafic['periode']} | Réponses HTTP 429 : {trafic['reponses_429']}")
        contenu_final = "\n".join(lignes_md)
    with open(RAPPORT_MD_PATH, "w", encoding="utf-8") as f:
        f.write(contenu_final)

    print(f"Rapport quotidien généré avec succès dans : {RAPPORT_MD_PATH}\n")
    print(contenu_final)


if __name__ == "__main__":
    generer_rapport()

