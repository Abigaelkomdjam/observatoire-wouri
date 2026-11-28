# Carnet de bord — Observatoire du SI de la Librairie Wouri

**Étudiante :** Abigaël Komdjam (Matricule : `KIA-24-1M-383`)  
**Filière :** Master 1 — Spécialité IABD (KEYCE Informatique & IA)  
**Période :** Séances 1 à 3 — Novembre 2026

---

## Journal chronologique des travaux et résolution des problèmes

### Séance 1 : Cadrage, reconnaissance et collecte du catalogue (Missions 1 & 2)
- **Actions réalisées :**
  - Démarrage du serveur local Wouri (`python serveur.py` sur `http://127.0.0.1:8000`) et inspection manuelle de `/robots.txt`, des pages de pagination (`/catalogue/page-1.html` à `20`) et des fiches individuelles (`/livre/...`).
  - Identification du bloc structuré `<script type="application/ld+json">` sur les fiches livres et de la balise `<meta name="wouri-controle">` pour la traçabilité.
  - Développement de `src/catalogue/collecte_catalogue.py` avec validation **Pydantic**, export `catalogue.jsonl` et insertion SQLite (`livres` et `controles`).
- **Difficultés rencontrées & Corrections :**
  - *Problème 1 :* Lors des premiers tests, la balise `meta` affichait `data-matricule="anonyme"`. **Correction :** Placement du fichier personnel `fiche.env` dans le répertoire du serveur et alignement des variables `WOURI_MATRICULE` et `WOURI_USER_AGENT` dans le `.env` du collecteur.
  - *Problème 2 :* Le bloc JSON-LD contenait l'ISBN, le prix et la disponibilité (`InStock`/`OutOfStock`), mais pas la note sur 5 étoiles. **Correction :** Extraction de la note depuis la classe CSS (`note-1` à `note-5`) sur la page liste du catalogue avant de la fusionner avec le JSON-LD de la fiche détaillée.
  - *Problème 3 :* Présence d'espaces insécables fines (`\u202f`) dans les prix affichés en HTML (`19 750 FCFA`). **Correction :** Exploitation directe des valeurs numériques brutes du JSON-LD.

### Séance 2 : Espace client, factures PDF et inventaire dynamique (Mission 3)
- **Actions réalisées :**
  - Développement de `src/catalogue/collecte_client.py` avec **Playwright** pour gérer la session authentifiée et télécharger les 6 factures PDF ainsi que les journaux serveur.
  - Extraction des tableaux des factures via `pdfplumber` et interception de l'API interne `/dsi/api/inventaire`.
- **Difficultés rencontrées & Corrections :**
  - *Problème 1 :* Erreur `Jeton CSRF absent ou invalide` lors des tentatives de connexion directe. **Correction :** Navigation systématique en `GET` vers `/connexion` avec Playwright avant de soumettre le formulaire afin d'initialiser le cookie de session et le champ caché CSRF.
  - *Problème 2 :* `TimeoutError` sur le sélecteur `input[name="password"]`. **Correction :** Remplacement par le sélecteur générique `input[type="password"]`, plus résilient aux changements d'attributs.
  - *Problème 3 :* Découverte d'un jeton de contrôle spécifique tout en bas de chaque facture PDF (`Contrôle : ...`). **Correction :** Ajout d'une expression régulière dans `parser_pdf_facture()` pour extraire ce jeton et l'enregistrer dans la table `controles` avec le chemin `/compte/factures/<id>.pdf`.
  - *Problème 4 :* Erreur `sqlite3.OperationalError: no such table: livres` due à l'exécution d'un script depuis un sous-dossier (`src/catalogue/`), créant des bases SQLite relatives distinctes. **Correction :** Centralisation du chemin `DB_PATH=data/observatoire.db` et création d'un orchestrateur unique `main.py` à la racine.

### Séance 3 : Rapprochement, volets de spécialité et préparation à la soutenance (Missions 4 & 5)
- **Actions réalisées :**
  - Développement de `src/catalogue/rapport_quotidien.py` pour croiser les ISBN (normalisés sans tirets) entre `lignes_factures` et `livres`, interroger `endoflife.date` et `NVD`, et générer `rapport_quotidien.md`.
  - Développement du pipeline IABD approfondi (`src/volet_ia.py`) pour extraire 55 avis CERT-FR, générer l'échantillon d'audit manuel de 15 fiches (`data/echantillon_15_evaluation.csv`), et implémentation des volets de base Cybersécurité et ASI.
  - Création de `main.py --reset` permettant de reconstruire l'intégralité de la base depuis zéro pour l'épreuve pratique de soutenance.
