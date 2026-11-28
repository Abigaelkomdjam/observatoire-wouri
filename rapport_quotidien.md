# Observatoire quotidien du SI — Librairie Wouri
**Date du rapport :** 2026-11-28 | **Périmètre :** Catalogue, Facturation, SI & Trafic

## 1. État du catalogue (Catégorie suivie : Roman)
- **Nombre de titres :** 72
- **Prix moyen :** 15815.97 FCFA
- **Ruptures de stock :** 22
- **Top 3 des livres les mieux notés :**
  - *Les Pluies de Mokolo, tome 2* — Note : 5/5 | Prix : 6500 FCFA
  - *Le Pont du Littoral* — Note : 5/5 | Prix : 9250 FCFA
  - *Le Dernier Train de l'Adamaoua, tome 4* — Note : 5/5 | Prix : 12750 FCFA

## 2. Contrôle de cohérence des factures
### Écarts de prix unitaires (Facture vs Catalogue)
| Facture | ISBN | Titre | Qté | Prix Facturé | Prix Catalogue | Écart Unitaire |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| 2026-9187 | 9782440271819 | La Route de la Sanaga, tome 4 | 3 | 7250 FCFA | 9500 FCFA | **-2250 FCFA** |
| 2026-5012 | 9782762810710 | La Maison du Wouri | 2 | 9000 FCFA | 7750 FCFA | **+1250 FCFA** |
| 2026-3395 | 9782121734122 | La Nuit du Nyong | 2 | 17250 FCFA | 16750 FCFA | **+500 FCFA** |

### Factures dont le Total TTC diffère de la somme des lignes
| Facture | Date | Total TTC Affiché | Somme des Lignes | Écart |
| :--- | :--- | :---: | :---: | :---: |
| 2026-3395 | 03/09/2026 | 104250 FCFA | 99250 FCFA | **+5000 FCFA** |

## 3. Composants logiciels et fin de vie (End-of-Life)
| Composant | Version | Serveur | Exposition | Statut | Date EOL |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Base de données PostgreSQL | 13.21 | srv-db-01 | interne | Erreur API | N/A |

## 4. Vulnérabilités critiques identifiées (NVD)
| Python (application de la boutique) | 3.12.11 | srv-fichiers | interne | Erreur API | N/A |

## 4. Vulnérabilités critiques identifiées (NVD)
| Système Ubuntu Server | 20.04 | srv-web-01 | Internet | Erreur API | N/A |

## 4. Vulnérabilités critiques identifiées (NVD)
| Bibliothèque OpenSSL | 1.1.1w | srv-web-01 | Internet | Erreur API | N/A |

## 4. Vulnérabilités critiques identifiées (NVD)
| Cache Redis | 6.2.19 | srv-web-01 | Internet | Erreur API | N/A |

## 4. Vulnérabilités critiques identifiées (NVD)
| WordPress (blog) | 6.5.5 | srv-blog | Internet | Erreur API | N/A |

## 4. Vulnérabilités critiques identifiées (NVD)
- Aucune CVE critique remontée automatiquement sur les composants exposés (vérifier CERT-FR en complément).

## 5. Anomalies de trafic (Journal du 3 novembre 2026)
- IP source principale : 102.121.244.164 (20424 requêtes sur 22173 au total)
- User-Agent : Go-http-client/2.0
- Période d'activité : 03/Nov/2026:10:58:00 +0100 -> 03/Nov/2026:12:00:59 +0100 | Réponses HTTP 429 : 3783