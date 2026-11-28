import os
import time
import json
import logging
import requests
from datetime import date
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from pydantic import ValidationError
from models import Livre

load_dotenv()

# Configuration des logs pour les rejets Pydantic
logging.basicConfig(
    filename="rejets_catalogue.log",
    level=logging.WARNING,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

BASE_URL = "http://127.0.0.1:8000"
MATRICULE = os.getenv("MATRICULE", "E0000")
COURRIEL = os.getenv("COURRIEL", "etudiant@keyce.fr")
DELAI_POLITESSE = 0.5  # À ajuster selon le Crawl-delay du robots.txt

HEADERS = {
    "User-Agent": f"ObservatoireWouri/1.0 (+{MATRICULE}; {COURRIEL})"
}

def requete_securisee(session: requests.Session, url: str) -> requests.Response:
    """Envoie une requête GET en respectant les limites de débit (429)."""
    while True:
        time.sleep(DELAI_POLITESSE)
        response = session.get(url, headers=HEADERS, timeout=10)
        
        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 5))
            print(f"[429] Limite atteinte sur {url}. Pause de {retry_after}s...")
            time.sleep(retry_after)
            continue
            
        response.raise_for_status()
        return response

def extraire_jeton(soup: BeautifulSoup) -> str | None:
    """Extrait le jeton de contrôle de la page (à adapter selon le HTML réel)."""
    # Exemple : <meta name="control-token" content="..."> ou <div id="token">
    balise = soup.find("meta", {"name": "jeton-controle"}) # À vérifier dans votre code source
    return balise["content"] if balise else None

def extraire_json_ld(soup: BeautifulSoup) -> dict:
    """Extrait les données structurées JSON-LD d'une fiche livre."""
    script = soup.find("script", type="application/ld+json")
    if script and script.string:
        return json.loads(script.string)
    return {}
