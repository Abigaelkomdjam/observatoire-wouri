import os
import re
import time
import json
import sqlite3
import logging
from datetime import date
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

# 1. Configuration et environnement
load_dotenv()
BASE_URL = "http://127.0.0.1:8000"
MATRICULE = os.getenv("WOURI_MATRICULE", os.getenv("MATRICULE", "KIA-24-1M-383"))
COURRIEL = os.getenv("WOURI_COURRIEL", os.getenv("COURRIEL", "abigaelkomdjam@gmail.com"))
CATEGORIE_SUIVIE = os.getenv("CATEGORIE_SUIVIE", "Roman") # À mettre à jour après la Mission 3

HEADERS = {"User-Agent": f"ObservatoireWouri/1.0 (+{MATRICULE}; {COURRIEL})"}
CRAWL_DELAY = 1.05  # Respect strict du Crawl-delay: 1 du robots.txt

logging.basicConfig(
    filename="rejets_catalogue.log",
    level=logging.WARNING,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# 2. Modèle de validation Pydantic
class Livre(BaseModel):
    isbn: str = Field(..., min_length=10)
    titre: str = Field(..., min_length=1)
    auteur: str = Field(..., min_length=1)
    categorie: str = Field(..., min_length=1)
    prix: float = Field(..., gt=0)
    en_stock: bool
    note: int = Field(..., ge=0, le=5)
    date_collecte: str

# 3. Initialisation de la base SQLite
def init_db(db_path: str = "data/observatoire.db", reset: bool = True) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    if reset:
        cur.execute("DROP TABLE IF EXISTS livres")
        cur.execute("DROP TABLE IF EXISTS controles")
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS livres (
            isbn TEXT PRIMARY KEY,
            titre TEXT NOT NULL,
            auteur TEXT NOT NULL,
            categorie TEXT NOT NULL,
            prix REAL NOT NULL,
            en_stock INTEGER NOT NULL,
            note INTEGER NOT NULL,
            date_collecte TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS controles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chemin TEXT NOT NULL,
            jeton TEXT NOT NULL,
            jour TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn

# 4. Requêtes HTTP polies + enregistrement du jeton de contrôle
def fetch_et_controler(session: requests.Session, url: str, conn: sqlite3.Connection) -> BeautifulSoup:
    while True:
        time.sleep(CRAWL_DELAY)
        resp = session.get(url, headers=HEADERS, timeout=10)
        if resp.status_code == 429:
            attente = int(resp.headers.get("Retry-After", 5))
            print(f"[429] Limite atteinte sur {url}. Pause de {attente}s...")
            time.sleep(attente)
            continue
        resp.raise_for_status()
        break

    soup = BeautifulSoup(resp.text, "html.parser")
    meta = soup.find("meta", attrs={"name": "wouri-controle"})
    if meta and meta.has_attr("content"):
        chemin = urlparse(url).path
        jour = date.today().isoformat()
        conn.execute(
            "INSERT INTO controles (chemin, jeton, jour) VALUES (?, ?, ?)",
            (chemin, meta["content"], jour)
        )
        conn.commit()
    return soup

# 5. Pipeline principal de collecte
def collecter_catalogue():
    conn = init_db(reset=True)
    session = requests.Session()
    aujourd_hui = date.today().isoformat()
    fiches_a_visiter = []

    print("Étape 1/2 : Parcours des 20 pages du catalogue...")
    for page in range(1, 21):
        url_page = f"{BASE_URL}/catalogue/page-{page}.html"
        soup = fetch_et_controler(session, url_page, conn)
        
        for article in soup.select("section.livres article.livre"):
            lien = article.select_one("h3 a")["href"]
            # Extraction de la note depuis la classe CSS (ex: "note-5" -> 5)
            note_tag = article.select_one("p.note")
            note = 0
            if note_tag:
                match = re.search(r"note-(\d)", " ".join(note_tag.get("class", [])))
                if match:
                    note = int(match.group(1))
            fiches_a_visiter.append((urljoin(BASE_URL, lien), note))
        print(f"  Page {page}/20 indexée ({len(fiches_a_visiter)} livres repérés)")

    print("\nÉtape 2/2 : Collecte et validation des 400 fiches livres...")
    with open("catalogue.jsonl", "w", encoding="utf-8") as f_jsonl:
        for idx, (url_livre, note_catalogue) in enumerate(fiches_a_visiter, 1):
            soup = fetch_et_controler(session, url_livre, conn)
            script_ld = soup.find("script", type="application/ld+json")
            
            if not script_ld or not script_ld.string:
                logging.warning(f"JSON-LD manquant sur {url_livre}")
                continue

            try:
                data = json.loads(script_ld.string)
                dispo = data.get("offers", {}).get("availability", "")
                
                livre = Livre(
                    isbn=data.get("isbn", ""),
                    titre=data.get("name", ""),
                    auteur=data.get("author", {}).get("name", ""),
                    categorie=data.get("genre", ""),
                    prix=float(data.get("offers", {}).get("price", 0)),
                    en_stock=("InStock" in dispo),
                    note=note_catalogue,
                    date_collecte=aujourd_hui
                )

                # Sauvegarde JSONL
                f_jsonl.write(livre.model_dump_json() + "\n")
                
                # Sauvegarde SQLite
                conn.execute("""
                    INSERT OR REPLACE INTO livres 
                    (isbn, titre, auteur, categorie, prix, en_stock, note, date_collecte)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    livre.isbn, livre.titre, livre.auteur, livre.categorie,
                    livre.prix, int(livre.en_stock), livre.note, livre.date_collecte
                ))
                conn.commit()

            except (ValidationError, json.JSONDecodeError, ValueError) as e:
                logging.warning(f"Rejet sur {url_livre} : {e}")

            if idx % 50 == 0:
                print(f"  Progression : {idx}/{len(fiches_a_visiter)} fiches traitées...")

    afficher_statistiques(conn, CATEGORIE_SUIVIE)
    conn.close()

# 6. Analyse demandée pour la catégorie suivie
def afficher_statistiques(conn: sqlite3.Connection, categorie: str):
    cur = conn.cursor()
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

    print(f"\n--- Statistiques pour la catégorie : {categorie} ---")
    print(f"Nombre de titres : {nb_titres}")
    print(f"Prix moyen : {prix_moyen:.2f} FCFA" if prix_moyen else "Prix moyen : N/A")
    print(f"Ruptures de stock : {ruptures}")
    print("Top 3 des livres les mieux notés (moins cher en cas d'égalité) :")
    for t, n, p in top3:
        print(f"  - {t} (Note: {n}/5, Prix: {p} FCFA)")

if __name__ == "__main__":
    collecter_catalogue()
