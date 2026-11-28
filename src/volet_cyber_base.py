import os
import re
from collections import Counter

LOG_PATH = "data/journaux/incident-2026-11-03.log"


def analyser_incident_cyber():
    if not os.path.exists(LOG_PATH):
        print(f"Erreur : Le fichier {LOG_PATH} est introuvable.")
        return

    pattern = re.compile(
        r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) (\S+) [^"]+" (\d{3}) \S+ "[^"]*" "([^"]*)"'
    )

    requetes_par_ip = Counter()
    donnees_ips = {}

    with open(LOG_PATH, "r", encoding="utf-8", errors="ignore") as f:
        for ligne in f:
            m = pattern.match(ligne)
            if not m:
                continue
            ip, ts_str, methode, url, code, ua = m.groups()
            requetes_par_ip[ip] += 1

            if ip not in donnees_ips:
                donnees_ips[ip] = {
                    "user_agent": ua,
                    "horodatages": [],
                    "secondes": Counter(),
                    "pages": Counter(),
                    "codes": Counter(),
                }

            seconde_exacte = ts_str.split()[0]
            donnees_ips[ip]["horodatages"].append(ts_str)
            donnees_ips[ip]["secondes"][seconde_exacte] += 1
            donnees_ips[ip]["pages"][url] += 1
            donnees_ips[ip]["codes"][code] += 1

    if not requetes_par_ip:
        print("Aucune ligne valide trouvée dans le journal.")
        return

    ip_attaquant, total_req = requetes_par_ip.most_common(1)[0]
    infos = donnees_ips[ip_attaquant]

    seconde_pic, debit_max = infos["secondes"].most_common(1)[0]
    debut = infos["horodatages"][0]
    fin = infos["horodatages"][-1]

    print("=================================================================")
    print("   ANALYSE DU VOLET CYBERSÉCURITÉ (VERSION DE BASE)")
    print("=================================================================")
    print(f"1. Adresse IP suspecte      : {ip_attaquant}")
    print(f"2. User-Agent utilisé       : {infos['user_agent']}")
    print(f"3. Période d'activité       : Du {debut} au {fin}")
    print(f"4. Nombre total de requêtes : {total_req} requêtes")
    print(f"5. Débit maximal atteint    : {debit_max} requêtes/seconde (à {seconde_pic})")
    print(f"6. Codes HTTP reçus         : {dict(infos['codes'])}")
    print("\n7. Top 5 des pages les plus visées :")
    for page, count in infos["pages"].most_common(5):
        print(f"   - {page} ({count} requêtes)")

    print("\n8. Trois mesures de protection recommandées :")
    print("   - Mesure 1 (Rate Limiting) : Limiter les requêtes par IP et par minute sur Nginx (limit_req_zone) avec renvoi HTTP 429.")
    print("   - Mesure 2 (Filtrage WAF / User-Agent) : Bloquer ou soumettre à un CAPTCHA les User-Agents automatisés ou débits anormaux.")
    print("   - Mesure 3 (Mise en cache) : Mettre en cache les pages du catalogue (/catalogue/*, /livre/*) via reverse-proxy.")
    print("=================================================================")


if __name__ == "__main__":
    analyser_incident_cyber()
