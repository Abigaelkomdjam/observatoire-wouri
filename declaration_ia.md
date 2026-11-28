# Déclaration de l'usage d'outils d'Intelligence Artificielle

**Étudiante :** Abigaël Komdjam (`KIA-24-1M-383`)  
**Projet :** Observatoire du SI de la Librairie Wouri (Master 1 IABD)

---

## 1. Outils utilisés
- **Assistant IA conversationnel (LLM) :** Utilisé comme support méthodologique, aide au débogage et génération de squelettes de code Python.

## 2. Nature des demandes formulées
1. **Conception et structuration :** Demande d'une architecture modulaire séparant la configuration (`.env`), la collecte catalogue (`requests` + `BeautifulSoup` + `Pydantic`), la collecte authentifiée (`Playwright` + `pdfplumber`) et l'orchestration (`main.py`).
2. **Aide à l'écriture de requêtes et expressions régulières :** Assistance pour rédiger les requêtes SQLite de rapprochement (normalisation des ISBN via `REPLACE(isbn, '-', '')`) et les regex d'extraction sur les logs serveur et les avis CERT-FR.
3. **Débogage d'erreurs techniques :** Analyse des traces d'exécution (`TimeoutError` Playwright sur le champ mot de passe, erreur CSRF sur `/connexion`, erreurs de chemins relatifs SQLite, résolution DNS sur `cert.cyber.gouv.fr`).
4. **Structuration documentaire :** Génération des trames du `README.md`, du carnet de bord et de la fiche de jeu de données (*Dataset Card*).

## 3. Résultats conservés et adaptations effectuées
- Les squelettes des scripts (`collecte_catalogue.py`, `collecte_client.py`, `rapport_quotidien.py`, `volet_ia.py`, `volet_cyber_base.py`, `volet_asi_base.py`, `main.py`) ont été conservés puis adaptés aux sélecteurs HTML réels de l'instance Wouri (`meta[name="wouri-controle"]`, `strong.categorie-suivie`, endpoint `/dsi/api/inventaire`, colonnes exactes des factures PDF).
- Plusieurs corrections manuelles ont été apportées suite aux tests sur machine (indexation des colonnes des tableaux PDF, gestion des chemins de fichiers depuis la racine du projet).

## 4. Vérifications effectuées
- **Contrôle d'exécution de bout en bout :** Test complet via `python main.py --reset` à partir d'une base SQLite vide, vérifiant la présence des 400 livres, des 6 factures, des 6 composants SI et de l'ensemble des jetons de contrôle associés au matricule `KIA-24-1M-383`.
- **Vérification SQL et PDF :** Contrôle manuel des écarts de facturation détectés en comparant les fichiers PDF téléchargés (`data/factures/*.pdf`) avec les fiches du catalogue.
- **Audit humain (Volet IABD) :** Vérification manuelle ligne par ligne d'un échantillon aléatoire de 15 avis du CERT-FR (`data/echantillon_15_evaluation.csv`) par rapport aux pages officielles en ligne afin de mesurer la justesse réelle de l'extraction par règles.
