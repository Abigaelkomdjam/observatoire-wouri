import os
import re
import time
import sqlite3
from datetime import date
from urllib.parse import urljoin, urlparse

import pdfplumber
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, Page

# Chargement des variables d'environnement
load_dotenv()

BASE_URL = os.getenv("WOURI_BASE_URL", "http://127.0.0.1:8000")
MATRICULE = os.getenv("WOURI_MATRICULE", os.getenv("MATRICULE", "KIA-24-1M-383"))
MOT_DE_PASSE = os.getenv("WOURI_PASSWORD", os.getenv("MOT_DE_PASSE", ""))
COURRIEL = os.getenv("WOURI_COURRIEL", os.getenv("COURRIEL", "abigaelkomdjam@gmail.com"))
USER_AGENT = os.getenv("WOURI_USER_AGENT", f"ObservatoireWouri/1.0 (+{MATRICULE}; {COURRIEL})")
CRAWL_DELAY = float(os.getenv("WOURI_CRAWL_DELAY", 1.05))
DB_PATH = os.getenv("DB_PATH", "data/observatoire.db")

DOSSIER_FACTURES = "data/factures"
DOSSIER_JOURNAUX = "data/journaux"
os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
os.makedirs(DOSSIER_FACTURES, exist_ok=True)
os.makedirs(DOSSIER_JOURNAUX, exist_ok=True)


def init_tables_mission3(conn: sqlite3.Connection):
    """Crée les tables nécessaires pour la Mission 3."""
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS controles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chemin TEXT NOT NULL,
            jeton TEXT NOT NULL,
            jour TEXT NOT NULL
        )
    """)
    cur.execute("DROP TABLE IF EXISTS factures")
    cur.execute("DROP TABLE IF EXISTS lignes_factures")
    cur.execute("DROP TABLE IF EXISTS inventaire_si")
    cur.execute("DROP TABLE IF EXISTS config_observatoire")

    cur.execute("""
        CREATE TABLE config_observatoire (
            cle TEXT PRIMARY KEY,
            valeur TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE factures (
            numero_facture TEXT PRIMARY KEY,
            date_facture TEXT,
            total_affiche REAL NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE lignes_factures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_facture TEXT NOT NULL,
            isbn TEXT NOT NULL,
            titre TEXT,
            quantite INTEGER NOT NULL,
            prix_unitaire REAL NOT NULL,
            total_ligne REAL NOT NULL,
            FOREIGN KEY(numero_facture) REFERENCES factures(numero_facture)
        )
    """)
    cur.execute("""
        CREATE TABLE inventaire_si (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            libelle TEXT NOT NULL,
            version TEXT NOT NULL,
            serveur TEXT NOT NULL,
            exposition TEXT NOT NULL
        )
    """)
    conn.commit()


def enregistrer_jeton(conn: sqlite3.Connection, chemin: str, jeton: str | None):
    if jeton:
        conn.execute(
            "INSERT INTO controles (chemin, jeton, jour) VALUES (?, ?, ?)",
            (chemin, jeton.strip(), date.today().isoformat())
        )
        conn.commit()


def enregistrer_jeton_html(page: Page, conn: sqlite3.Connection):
    meta = page.locator('meta[name="wouri-controle"]')
    if meta.count() > 0:
        enregistrer_jeton(conn, urlparse(page.url).path, meta.get_attribute("content"))


def nettoyer_montant(texte: str) -> float:
    """Convertit '70 750 FCFA' en 70750.0"""
    chiffres = re.sub(r"[^\d.]", "", texte)
    return float(chiffres) if chiffres else 0.0


def parser_pdf_facture(chemin_pdf: str, url_chemin: str, conn: sqlite3.Connection):
    with pdfplumber.open(chemin_pdf) as pdf:
        page_pdf = pdf.pages[0]
        texte = page_pdf.extract_text() or ""
        tableaux = page_pdf.extract_tables()

    # 1. Numéro et date de facture ("Facture n° 2026-3390 du 12/09/2026")
    match_entete = re.search(r"Facture\s+n°\s*([\w-]+)\s+du\s+([\d/]+)", texte)
    num_facture = match_entete.group(1) if match_entete else os.path.splitext(os.path.basename(chemin_pdf))[0]
    date_facture = match_entete.group(2) if match_entete else ""

    # 2. Total TTC ("Total TTC : 70 750 FCFA")
    match_total = re.search(r"Total\s+TTC\s*:\s*([\d\s\u202f]+)\s*FCFA", texte)
    total_affiche = nettoyer_montant(match_total.group(1)) if match_total else 0.0

    # 3. Jeton de contrôle du PDF ("Contrôle : e7b8e343782ac69e")
    match_jeton = re.search(r"Contrôle\s*:\s*([a-f0-9]+)", texte)
    if match_jeton:
        enregistrer_jeton(conn, url_chemin, match_jeton.group(1))

    conn.execute(
        "INSERT OR REPLACE INTO factures (numero_facture, date_facture, total_affiche) VALUES (?, ?, ?)",
        (num_facture, date_facture, total_affiche)
    )

    # 4. Extraction des lignes depuis le tableau PDF
    for table in tableaux:
        for row in table:
            if not row or len(row) < 5 or "ISBN" in (row[0] or ""):
                continue
            isbn_propre = row[0].replace("-", "").strip()
            titre = row[1].strip()
            qte = int(re.sub(r"\D", "", row[2]))
            pu = nettoyer_montant(row[3])
            tot_ligne = nettoyer_montant(row[4])

            conn.execute("""
                INSERT INTO lignes_factures (numero_facture, isbn, titre, quantite, prix_unitaire, total_ligne)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (num_facture, isbn_propre, titre, qte, pu, tot_ligne))
    conn.commit()


def executer_mission3():
    if not MOT_DE_PASSE or MOT_DE_PASSE == ".....":
        raise ValueError("Erreur : Renseignez votre vrai mot de passe dans WOURI_PASSWORD dans le fichier .env !")

    conn = sqlite3.connect(DB_PATH)
    init_tables_mission3(conn)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent=USER_AGENT)
        page = context.new_page()

        # 1. Connexion (GET d'abord pour générer le jeton CSRF)
        print("1. Connexion à l'espace client...")
        page.goto(f"{BASE_URL}/connexion", wait_until="domcontentloaded")
        enregistrer_jeton_html(page, conn)
        time.sleep(CRAWL_DELAY)

        page.fill('input[name="matricule"]', MATRICULE)
        page.fill('input[type="password"]', MOT_DE_PASSE)
        page.click('button[type="submit"]')
        page.wait_for_load_state("networkidle")
        enregistrer_jeton_html(page, conn)

        # Catégorie suivie
        cat_element = page.locator("strong.categorie-suivie")
        if cat_element.count() > 0:
            categorie_suivie = cat_element.inner_text().strip()
            conn.execute("INSERT OR REPLACE INTO config_observatoire VALUES ('categorie_suivie', ?)", (categorie_suivie,))
            conn.commit()
            print(f"   Catégorie suivie : {categorie_suivie}")

        # 2. Téléchargement et parsing des factures PDF via context.request
        print("2. Collecte et analyse des factures PDF...")
        liens_pdf = page.locator('table.factures a[href$=".pdf"]').all()
        for lien in liens_pdf:
            href = lien.get_attribute("href")
            if not href:
                continue
            time.sleep(CRAWL_DELAY)
            url_pdf = urljoin(BASE_URL, href)
            reponse_pdf = context.request.get(url_pdf)

            nom_fichier = os.path.basename(href)
            chemin_local = os.path.join(DOSSIER_FACTURES, nom_fichier)
            with open(chemin_local, "wb") as f:
                f.write(reponse_pdf.body())

            parser_pdf_facture(chemin_local, href, conn)
            print(f"   Facture analysée : {nom_fichier}")

        # 3. Récupération directe de l'API d'inventaire (/dsi/api/inventaire)
        print("3. Récupération de l'inventaire SI via /dsi/api/inventaire...")
        time.sleep(CRAWL_DELAY)
        page.goto(f"{BASE_URL}/dsi/inventaire", wait_until="domcontentloaded")
        enregistrer_jeton_html(page, conn)

        time.sleep(CRAWL_DELAY)
        resp_api = context.request.get(f"{BASE_URL}/dsi/api/inventaire")
        data_inv = resp_api.json()
        for comp in data_inv.get("composants", []):
            conn.execute("""
                INSERT INTO inventaire_si (libelle, version, serveur, exposition)
                VALUES (?, ?, ?, ?)
            """, (comp["libelle"], comp["version"], comp["serveur"], comp["exposition"]))
        conn.commit()
        print(f"   {len(data_inv.get('composants', []))} composants enregistrés en base.")

        # 4. Téléchargement des journaux DSI
        print("4. Téléchargement des journaux...")
        time.sleep(CRAWL_DELAY)
        page.goto(f"{BASE_URL}/dsi/journaux/", wait_until="domcontentloaded")
        enregistrer_jeton_html(page, conn)

        for nom_log in ["incident-2026-11-03.log", "mes-acces.log"]:
            time.sleep(CRAWL_DELAY)
            resp_log = context.request.get(f"{BASE_URL}/dsi/journaux/{nom_log}")
            chemin_log = os.path.join(DOSSIER_JOURNAUX, nom_log)
            with open(chemin_log, "wb") as f:
                f.write(resp_log.body())
            print(f"   Journal téléchargé : {nom_log}")

        browser.close()
    conn.close()
    print("Mission 3 terminée avec succès !")


if __name__ == "__main__":
    executer_mission3()
