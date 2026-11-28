# Observatoire du Système d'Information — Librairie Wouri

**Master 1 — Spécialité IABD** | **Année universitaire 2026-2027**  
**Enseignant :** Evaris Fomekong | **École :** KEYCE Informatique & Intelligence Artificielle

---

## 1. Présentation du projet

Cet outil automatisé constitue l'observatoire quotidien du système d'information de la **Librairie Wouri** (Douala). Exécuté chaque matin, il collecte, valide et croise les données internes et externes pour produire un rapport de synthèse destiné à la direction et à la DSI :

1. **Catalogue & Stock :** Collecte des 400 ouvrages (pagination HTML + JSON-LD), validation via **Pydantic**, archivage en JSON Lines (`catalogue.jsonl`) et base SQLite (`data/observatoire.db`), avec traçabilité des jetons de contrôle (`wouri-controle`).
2. **Espace Client & Facturation :** Authentification automatisée via **Playwright** (gestion du jeton CSRF), téléchargement et extraction tabulaire des factures PDF (`pdfplumber`), puis rapprochement par ISBN avec le catalogue pour détecter les écarts de prix et de totaux.
3. **Inventaire SI & Fin de vie (EOL) :** Interception et interrogation directe de l'API interne `/dsi/api/inventaire`, croisement avec l'API publique **endoflife.date** et recherche de vulnérabilités critiques via l'API **NVD (NIST)**.
4. **Analyse de trafic (Cybersécurité) :** Téléchargement et analyse des journaux serveur (`incident-2026-11-03.log`) pour identifier le robot responsable du ralentissement (IP, User-Agent, débit maximal, pages ciblées).
5. **Veille CERT-FR (Volet IABD approfondi) :** Extraction et validation Pydantic de plus de 50 avis de sécurité du **CERT-FR** (licence Etalab 2.0) avec génération d'un échantillon aléatoire de 15 fiches pour audit manuel de justesse.

---

## 2. Architecture du dépôt

```text
observatoire-wouri/
├── main.py                     # Orchestrateur principal (supporte --reset et --avec-ia)
├── requirements.txt            # Dépendances Python figées
├── .env.example                # Modèle des variables d'environnement
├── .gitignore                  # Exclusion des secrets (.env) et environnements virtuels
├── rapport_quotidien.md        # Exemple de rapport quotidien généré
├── catalogue.jsonl             # Export JSON Lines du catalogue validé
├── data/
│   ├── observatoire.db         # Base SQLite (livres, factures, inventaire_si, controles)
│   ├── certfr_avis.jsonl       # Jeu de données CERT-FR (55 avis validés - Volet IABD)
│   └── echantillon_15_evaluation.csv # Grille d'audit manuel (15 fiches CERT-FR)
└── src/
    ├── catalogue/
    │   ├── collecte_catalogue.py # Mission 2 : Scraping catalogue + Pydantic + contrôles
    │   ├── collecte_client.py    # Mission 3 : Playwright, PDF, API inventaire et logs
    │   └── rapport_quotidien.py  # Mission 4 : Croisement SQL et génération du rapport
    ├── volet_ia.py               # Mission 5 (IABD) : Collecte CERT-FR et échantillonnage
    ├── volet_cyber_base.py       # Mission 5 (Cyber) : Analyse du journal d'incident
    └── volet_asi_base.py         # Mission 5 (ASI) : Vérification EOL et plan de mise à jour
```

---

## 3. Installation et configuration

### Prérequis
- Python 3.11+
- Le serveur local de la Librairie Wouri démarré (`python serveur.py` sur `http://127.0.0.1:8000`)

### Étapes d'installation
```bash
# 1. Créer et activer l'environnement virtuel
python -m venv .venv
# Sous Windows PowerShell :
.venv\Scripts\Activate.ps1

# 2. Installer les dépendances Python et le navigateur Chromium pour Playwright
pip install -r requirements.txt
playwright install chromium

# 3. Configurer les variables d'environnement
copy .env.example .env
# Éditer .env avec votre matricule, votre mot de passe et votre adresse courriel
```

---

## 4. Utilisation

### Exécution complète depuis une base vide (Soutenance)
Pour réinitialiser la base SQLite et exécuter l'ensemble des missions automatiquement :
```bash
python main.py --reset
```

### Exécution complète incluant la collecte CERT-FR (Volet IABD)
```bash
python main.py --reset --avec-ia
```

### Exécution modulaire par étape
```bash
python src/catalogue/collecte_catalogue.py
python src/catalogue/collecte_client.py
python src/catalogue/rapport_quotidien.py
python src/volet_ia.py
python src/volet_cyber_base.py
python src/volet_asi_base.py
```

---

## 5. Respect des règles de collecte et cadre légal
- **Identification :** Toutes les requêtes HTTP portent l'en-tête `ObservatoireWouri/1.0 (+MATRICULE; courriel)`.
- **Politesse & Limites de débit :** Respect strict du fichier `robots.txt` (`Crawl-delay: 1` appliqué via une temporisation de `1.05s`), gestion des codes HTTP `429` (`Retry-After`), et pause de `6s` entre les requêtes vers l'API publique NVD.
- **Protection des données :** Conformité à la loi camerounaise n° 2024/017 relative à la protection des données à caractère personnel ; aucun identifiant n'est versionné dans le dépôt Git.
