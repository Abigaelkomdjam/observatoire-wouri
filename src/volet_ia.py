import os
import re
import time
import csv
import random
from datetime import date

import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field, ValidationError

os.makedirs("data", exist_ok=True)
BASE_CERT = "https://www.cert.cyber.gouv.fr"
HEADERS = {"User-Agent": "ObservatoireWouri/1.0 (+KIA-24-1M-383; abigaelkomdjam@gmail.com)"}


class AvisCertFR(BaseModel):
    reference: str = Field(..., pattern=r"^CERTFR-\d{4}-[A-Z]{3}-\d{3,}$")
    titre: str = Field(..., min_length=5)
    date_publication: str
    produits: list[str] = Field(..., min_length=1)
    risques: list[str] = Field(..., min_length=1)
    cve: list[str] = Field(default_factory=list)
    correctif: str = Field(..., min_length=5)
    url_source: str


def extraire_avis_depuis_json_ou_html(url_avis: str) -> dict:
    """Tente d'abord l'export JSON officiel du CERT-FR, puis bascule sur les règles HTML."""
    url_json = url_avis.rstrip("/") + "/json/"
    resp = requests.get(url_json, headers=HEADERS, timeout=10)

    if resp.status_code == 200 and "application/json" in resp.headers.get("Content-Type", ""):
        data = resp.json()
        ref = data.get("reference", "")
        titre = data.get("title", "")
        revisions = data.get("revisions", [])
        date_pub = revisions[0].get("revision_date", "") if revisions else date.today().isoformat()
        produits = [p.get("description", "") for p in data.get("affected_systems", []) if p.get("description")]
        risques = [r.get("description", "") for r in data.get("risks", []) if r.get("description")]
        cves = [c.get("name", "") for c in data.get("cves", []) if c.get("name")]

        contenu_html = data.get("content", "")
        soup_content = BeautifulSoup(contenu_html, "html.parser")
        texte_complet = soup_content.get_text("\n")
        match_sol = re.search(r"Solution\s*\n+(.*?)(?:\n+Documentation|\Z)", texte_complet, re.DOTALL | re.IGNORECASE)
        correctif = match_sol.group(1).strip() if match_sol else "Se référer au bulletin de sécurité de l'éditeur."

        return {
            "reference": ref,
            "titre": titre,
            "date_publication": date_pub[:10],
            "produits": produits or ["Non spécifié"],
            "risques": risques or ["Non spécifié"],
            "cve": sorted(list(set(cves))),
            "correctif": correctif[:500],
            "url_source": url_avis,
        }

    resp_html = requests.get(url_avis, headers=HEADERS, timeout=10)
    resp_html.raise_for_status()
    soup = BeautifulSoup(resp_html.text, "html.parser")
    texte = soup.get_text("\n")

    ref_match = re.search(r"(CERTFR-\d{4}-[A-Z]{3}-\d{3,})", texte)
    cves = sorted(list(set(re.findall(r"CVE-\d{4}-\d{4,7}", texte))))

    def extraire_section(debut: str, fin: str) -> str:
        m = re.search(rf"{debut}\s*\n+(.*?)\n+{fin}", texte, re.DOTALL | re.IGNORECASE)
        return m.group(1).strip() if m else ""

    sec_prod = extraire_section("Systèmes affectés", "Résumé")
    sec_risq = extraire_section(r"Risque\(s\)", "Systèmes affectés")
    sec_sol = extraire_section("Solution", "Documentation")

    produits = [l.strip("-• ") for l in sec_prod.splitlines() if len(l.strip()) > 3]
    risques = [l.strip("-• ") for l in sec_risq.splitlines() if len(l.strip()) > 3]

    return {
        "reference": ref_match.group(1) if ref_match else "",
        "titre": soup.find("h1").get_text(strip=True) if soup.find("h1") else "",
        "date_publication": date.today().isoformat(),
        "produits": produits or ["Non extrait"],
        "risques": risques or ["Non extrait"],
        "cve": cves,
        "correctif": sec_sol[:500] if sec_sol else "Non extrait",
        "url_source": url_avis,
    }


def collecter_certfr(objectif: int = 55):
    print(f"1. Récupération des liens d'avis depuis {BASE_CERT} (objectif : {objectif})...")
    urls_avis = []

    # 1. Lecture du flux RSS officiel (/avis/feed/)
    resp_rss = requests.get(f"{BASE_CERT}/avis/feed/", headers=HEADERS, timeout=10)
    if resp_rss.status_code == 200:
        for lien in re.findall(r"<link>(https://www\.cert\.cyber\.gouv\.fr/avis/CERTFR-\d{4}-AVI-\d+/?)</link>", resp_rss.text):
            if lien not in urls_avis:
                urls_avis.append(lien)

    # 2. Complément via les pages d'archives HTML si moins de 55 avis
    page = 1
    while len(urls_avis) < objectif + 10 and page <= 10:
        url_liste = f"{BASE_CERT}/avis/page/{page}/" if page > 1 else f"{BASE_CERT}/avis/"
        resp = requests.get(url_liste, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            break
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if re.search(r"/avis/CERTFR-\d{4}-AVI-\d+/?$", href):
                full_url = href if href.startswith("http") else f"{BASE_CERT}{href}"
                if full_url not in urls_avis:
                    urls_avis.append(full_url)
        page += 1
        time.sleep(0.5)

    print(f"   {len(urls_avis)} URLs d'avis repérées. Extraction en cours...")
    avis_valides = []

    with open("data/certfr_avis.jsonl", "w", encoding="utf-8") as f_out:
        for url in urls_avis:
            if len(avis_valides) >= objectif:
                break
            try:
                time.sleep(0.5)
                brut = extraire_avis_depuis_json_ou_html(url)
                avis = AvisCertFR(**brut)
                avis_valides.append(avis)
                f_out.write(avis.model_dump_json() + "\n")
                if len(avis_valides) % 10 == 0:
                    print(f"   {len(avis_valides)}/{objectif} avis validés...")
            except (ValidationError, Exception) as e:
                print(f"   Rejet sur {url} : {e}")

    if len(avis_valides) >= 15:
        echantillon = random.sample(avis_valides, 15)
        with open("data/echantillon_15_evaluation.csv", "w", newline="", encoding="utf-8-sig") as f_csv:
            writer = csv.writer(f_csv, delimiter=";")
            writer.writerow([
                "Reference", "URL", "Produits_Extraits", "Risques_Extraits",
                "CVE_Extraites", "Correctif_Extrait",
                "OK_Ref (1/0)", "OK_Produits (1/0)", "OK_Risques (1/0)",
                "OK_CVE (1/0)", "OK_Correctif (1/0)", "Commentaire_Echec"
            ])
            for a in echantillon:
                writer.writerow([
                    a.reference, a.url_source, " | ".join(a.produits), " | ".join(a.risques),
                    ", ".join(a.cve), a.correctif, "", "", "", "", "", ""
                ])
        print("\nFichier d'audit généré : data/echantillon_15_evaluation.csv")


if __name__ == "__main__":
    collecter_certfr(objectif=55)
