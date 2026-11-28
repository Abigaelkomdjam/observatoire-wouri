import os
import sys
import time
import shutil
import argparse
import subprocess
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "data/observatoire.db")


def nettoyer_environnement():
    """Supprime la base SQLite et les fichiers générés pour repartir à zéro (Soutenance)."""
    print("[NETTOYAGE] Suppression de la base et des données précédentes...")
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print(f"   - Base supprimée : {DB_PATH}")

    for dossier in ["data/factures", "data/journaux"]:
        if os.path.exists(dossier):
            shutil.rmtree(dossier)
        os.makedirs(dossier, exist_ok=True)
        print(f"   - Dossier réinitialisé : {dossier}")

    for fichier in ["catalogue.jsonl", "rapport_quotidien.md"]:
        if os.path.exists(fichier):
            os.remove(fichier)
            print(f"   - Fichier supprimé : {fichier}")


def trouver_script(nom_fichier: str) -> str:
    """Recherche le script dans src/ ou src/catalogue/ pour éviter toute erreur de chemin."""
    chemins_possibles = [
        os.path.join("src", nom_fichier),
        os.path.join("src", "catalogue", nom_fichier),
        nom_fichier,
    ]
    for chemin in chemins_possibles:
        if os.path.exists(chemin):
            return chemin
    raise FileNotFoundError(f"Script introuvable : {nom_fichier} (cherché dans {chemins_possibles})")


def executer_etape(titre: str, nom_script: str):
    """Exécute un script Python enfant avec le même interpréteur (.venv) et mesure sa durée."""
    chemin_script = trouver_script(nom_script)
    print(f"\n=================================================================")
    print(f"   {titre} ({chemin_script})")
    print(f"=================================================================")
    debut = time.time()

    # sys.executable garantit l'utilisation de votre environnement virtuel (.venv311)
    resultat = subprocess.run([sys.executable, chemin_script], check=False)

    duree = time.time() - debut
    if resultat.returncode != 0:
        print(f"[ERREUR] L'étape '{titre}' a échoué (code {resultat.returncode}) après {duree:.1f}s.")
        sys.exit(resultat.returncode)
    print(f"[OK] Étape terminée en {duree:.1f} secondes.")


def main():
    parser = argparse.ArgumentParser(description="Observatoire quotidien du SI — Librairie Wouri")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Vide la base SQLite et les dossiers de données avant de lancer la collecte complète",
    )
    parser.add_argument(
        "--avec-ia",
        action="store_true",
        help="Inclut également la collecte des avis CERT-FR (Volet IABD)",
    )
    args = parser.parse_args()

    heure_debut = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"Démarrage de l'Observatoire Wouri à {heure_debut}")

    if args.reset:
        nettoyer_environnement()

    # Enchaînement séquentiel des missions (l'ordre est crucial : Catalogue -> Client -> Rapport)
    executer_etape("MISSION 2 : Collecte et validation du catalogue", "collecte_catalogue.py")
    executer_etape("MISSION 3 : Espace client, Factures PDF, Inventaire et Journaux", "collecte_client.py")
    executer_etape("MISSION 4 : Rapprochement et génération du rapport quotidien", "rapport_quotidien.py")
    executer_etape("MISSION 5 : Analyse Cybersécurité (Volet de base)", "volet_cyber_base.py")
    executer_etape("MISSION 5 : Analyse Fin de vie & Mises à jour (Volet ASI de base)", "volet_asi_base.py")

    if args.avec_ia:
        executer_etape("MISSION 5 : Extraction CERT-FR (Volet IABD approfondi)", "volet_ia.py")

    print("\n=================================================================")
    print("   PIPELINE COMPLET TERMINÉ AVEC SUCCÈS !")
    print("   Livrables générés : data/observatoire.db, catalogue.jsonl, rapport_quotidien.md")
    print("=================================================================")


if __name__ == "__main__":
    main()
