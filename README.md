# CreditAI


## Validation de la version finale améliorée

| Indicateur | Résultat |
|---|---:|
| Tests de régression | 742/742 |
| Scénarios académiques automatisés | 20/20 |
| Mémoire conversationnelle | PASS |
| Latence moyenne académique | 13,572 s |
| Appels LLM sur 20 scénarios | 7 |
| Scénarios PEL supplémentaires | 4/4 |
| Interfaces React | 7 |
| Validation humaine | En attente |

Les résultats des sections expérimentales antérieures
constituent des résultats historiques.

Consulter [la validation finale et les preuves](docs/release_validation/README.md).



### Assistant intelligent de crédit immobilier fondé sur une architecture Agentic RAG

![Python](https://img.shields.io/badge/Python-3.11.9-blue)
![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-16803C)
![Ollama](https://img.shields.io/badge/LLM-Ollama-black)
![FAISS](https://img.shields.io/badge/Recherche-FAISS-orange)
![NLP](https://img.shields.io/badge/NLP-Agentic%20RAG-purple)

Projet académique NLP — IRM 3

Cas 2 : Crédit bancaire

---

## 1. Présentation du projet

CreditAI est un assistant conversationnel intelligent destiné à faciliter la compréhension des crédits immobiliers et la réalisation de simulations financières.

Contrairement à un chatbot classique reposant uniquement sur un modèle de langage, CreditAI combine une recherche documentaire augmentée, des outils de calcul déterministes et une orchestration agentique.

Le système s'appuie sur des documents bancaires collectés auprès de la BH Bank, ainsi que sur des données structurées et traçables.

Il est conçu comme un prototype académique d'aide à la compréhension et à la simulation, et non comme un système d'octroi automatique de crédit.

## 2. Problématique

Les informations relatives aux crédits immobiliers sont souvent dispersées entre des documents bancaires, des tableaux de financement, des conditions d'éligibilité et des formules financières.

Cette dispersion rend difficile l'obtention d'une réponse à la fois compréhensible, précise et justifiée.

Un modèle de langage utilisé seul peut également inventer des taux, confondre plusieurs produits financiers ou produire des calculs incorrects.

La problématique de CreditAI est donc la suivante :

> Comment construire un assistant bancaire capable de comprendre une demande en langage naturel, de rechercher des preuves documentaires, de mobiliser les outils financiers appropriés et de produire une réponse fiable et traçable ?

## 3. Objectifs

- Comprendre les questions formulées en langage naturel.
- Rechercher les conditions de crédit dans un corpus documentaire.
- Identifier les outils nécessaires pour traiter une demande.
- Calculer la capacité de remboursement.
- Simuler des crédits immobiliers.
- Rechercher des taux dans des données structurées.
- Exploiter les plans d'épargne logement.
- Orchestrer des appels d'outils parallèles et séquentiels.
- Conserver le contexte conversationnel.
- Justifier les résultats par des sources vérifiables.
- S'abstenir lorsque les informations disponibles sont insuffisantes.
- Distinguer les données documentaires des hypothèses synthétiques.

## 4. Périmètre bancaire

La première version de CreditAI est consacrée aux crédits immobiliers de la BH Bank en Tunisie.

Ce choix permet de travailler sur un ensemble cohérent de produits, de conditions de financement et de documents publics.

Les produits étudiés comprennent :

| Identifiant technique | Produit |
|---|---|
| HOME_DIRECT | Crédit Direct |
| HOME_SAVINGS | Crédit Épargne Logement Classique : composante normale |
| HOME_SAVINGS_COMPLEMENTARY | Composante complémentaire du crédit Épargne Logement |

L'architecture est conçue pour pouvoir évoluer vers d'autres établissements bancaires, sous réserve de disposer de données fiables et de règles métier adaptées.

La comparaison entre plusieurs banques n'est pas implémentée dans cette première version.

## 5. Données et sources documentaires

### Sources collectées

| Identifiant | Document | Nature |
|---|---|---|
| SRC001 | [Le Crédit Direct](https://www.bhbank.tn/le-credit-direct) | Document bancaire HTML |
| SRC002 | [Le Crédit d'Épargne Logement Classique](https://www.bhbank.tn/le-credit-depargne-logement-classique) | Document bancaire HTML |
| SRC005 | [Formulaire de demande de crédit habitat](https://bhnet.bhbank.tn/DEMANDE-CREDIT_HABITAT.pdf) | Formulaire bancaire PDF |
| SYN001 | Grille pédagogique de taux | Données synthétiques |

### Données disponibles

| Élément | Volume |
|---|---:|
| Documents bancaires sources | 3 |
| Sections documentaires enrichies | 29 |
| Chunks indexés | 32 |
| Tranches de taux synthétiques | 4 |
| Combinaisons de plans d'épargne | 27 |
| Questions du Golden Dataset de retrieval | 30 |
| Questions de calibration du retrieval | 40 |

Les documents téléchargés sont soumis à des contrôles d'intégrité SHA-256.

Le téléchargement utilise HTTPS avec validation des certificats, ainsi qu'un mécanisme de nouvelle tentative en cas d'erreur réseau temporaire.

### Distinction entre données réelles et synthétiques

Les conditions bancaires et les plans d'épargne sont issus des documents collectés.

Pour le Crédit Direct, aucune grille officielle complète des taux par montant et durée n'a été identifiée dans le corpus collecté. Une grille synthétique à vocation pédagogique a donc été construite.

Les données synthétiques sont identifiées par le champ `is_synthetic`.

Le finaliseur de l'agent ajoute une mention explicite lorsque des données synthétiques sont utilisées.

Les simulations réalisées ne constituent pas des offres bancaires officielles.

## 6. Architecture générale

```mermaid
flowchart TD
    U["Question en langage naturel"] --> I["Input Guardrails et NeMo Input Rails"]
    I --> A["Agent LangGraph"]

    A <--> M["Mémoire conversationnelle"]
    A <--> L["LLM local - Ollama"]
    A <--> T["Tool Registry"]

    T --> D["Document Tool"]
    T --> R["Recherche des taux"]
    T --> C["Capacité de remboursement"]
    T --> S["Simulation de crédit"]
    T --> P["Plans d'épargne"]

    D --> E["Embeddings multilingues"]
    E --> F["Index FAISS"]
    F --> X["Cross-Encoder"]
    X --> D

    R --> DS["Données structurées"]
    P --> DS

    A --> H["Finaliseur hybride"]
    H --> O["Output Guardrails et NeMo Output Rails"]
    O --> Z["Réponse, statut, sources et traces"]
```

Le modèle de langage gère la compréhension des demandes et la sélection des outils.

Les calculs financiers sont exécutés par des fonctions Python déterministes.

Le moteur RAG fournit des passages documentaires accompagnés de leurs métadonnées.

Le finaliseur hybride combine les résultats du modèle et les contrôles applicatifs pour structurer la réponse.

Les Guardrails personnalisés et les contrôles NeMo sont intégrés dans le pipeline conversationnel.

L'application est accessible depuis la ligne de commande
ou depuis une interface web React connectée à FastAPI.

Dans la version finale intégrée, FastAPI appelle le pipeline protégé `run_pipeline(question, thread_id)`.

Le pipeline protégé applique les contrôles personnalisés et NeMo avant et après l'exécution de l'agent LangGraph.

Les endpoints financiers et documentaires permettent également
une utilisation directe des outils sans génération par le LLM.

## 7. Pipeline documentaire RAG

### Configuration opérationnelle finale

La configuration V2 est retenue dans la version intégrée :

- Embeddings `intfloat/multilingual-e5-small`, dimension 384.
- Indexation vectorielle FAISS.
- Retrieval Top 10.
- Reranking Cross-Encoder Top 4.
- Intégration effective de LangChain.
- Enrichissement métier de 15 chunks sur 32.
- Préservation des textes documentaires originaux.
- Recherche par référence exacte.
- Index V1 et V2 séparés.

V1 est conservée comme baseline et V3 comme variante expérimentale.

Sur le benchmark P1 de 20 questions, V2 conserve les performances
observées de V1 avec une réduction de latence de 49,34 %.
L'indépendance complète des datasets reste qualifiée par les
conclusions et les limites de l'audit documentaire.

Pour certaines questions non ambiguës de durée maximale,
l'agent déclenche la recherche documentaire puis extrait
la valeur explicitement présente dans les passages retrouvés.
La valeur documentaire n'est pas codée en dur.

Le pipeline documentaire comprend les étapes suivantes :

1. Collecte sécurisée des documents.
2. Extraction et nettoyage des contenus.
3. Construction des sections documentaires.
4. Enrichissement des métadonnées.
5. Découpage en chunks.
6. Génération des embeddings.
7. Construction de l'index FAISS.
8. Recherche des passages candidats.
9. Reranking par Cross-Encoder.
10. Retour des passages et des sources.

### Configuration stable

| Composant | Configuration |
|---|---|
| Bi-encoder | intfloat/multilingual-e5-small |
| Dimension des embeddings | 384 |
| Index vectoriel | FAISS |
| Premier retrieval | Top 20 |
| Cross-Encoder | cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 |
| Passages retournés | Top 4 |
| Recherche par référence exacte | Implémentée |

Une configuration RAG V2 optimisée est étudiée séparément. Elle ne remplace pas encore la configuration stable.

La récupération de passages ne garantit pas automatiquement qu'une réponse puisse être formulée à partir des preuves disponibles.

## 8. Les outils de l'agent

| Outil | Responsabilité |
|---|---|
| `search_credit_documents` | Recherche de conditions et de références documentaires |
| `get_credit_rates` | Recherche des taux dans les données structurées |
| `calculate_debt_capacity` | Calcul de la capacité de remboursement |
| `simulate_credit` | Simulation directe ou inverse d'un crédit |
| `get_savings_plans` | Recherche des plans d'épargne logement |

Les outils sont centralisés dans un registre commun.

Le registre assure notamment :

- La définition des schémas JSON.
- La validation des arguments.
- L'exécution des fonctions.
- La gestion des erreurs.
- La récupération des sources et des résultats structurés.

Les montants sont exprimés en TND, les durées en mois et les taux nominaux annuels en pourcentage.

Les simulations excluent les frais et les assurances, sauf indication contraire.

## 9. Orchestration agentique

LangGraph permet de gérer les différentes étapes de traitement d'une demande.

L'agent prend en charge :

- Les réponses directes sans outil.
- Les appels individuels d'outils.
- Les appels parallèles indépendants.
- Les appels séquentiels avec dépendances.
- La poursuite du workflow à partir des résultats intermédiaires.
- La conservation du contexte conversationnel.
- L'isolation des différentes sessions.
- Les limites d'exécution et la gestion des erreurs.

Le modèle local provisoirement retenu est :

`qwen2.5:3b-instruct-q4_K_M`

La configuration opérationnelle validée utilise `qwen2.5:3b-instruct-q4_K_M` avec une température de 0.0. Les comparaisons antérieures de modèles restent préliminaires.

## 10. Fiabilité et traçabilité

CreditAI associe plusieurs mécanismes pour limiter les réponses non justifiées :

- Validation des arguments des outils.
- Calculs financiers déterministes.
- Sources associées aux résultats.
- Métadonnées documentaires.
- Contrôle des statuts de réponse.
- Finalisation hybride.
- Divulgation déterministe des données synthétiques.
- Conservation des traces d'exécution.
- Limitation du nombre d'appels au modèle et aux outils.

L'intégration de NeMo Guardrails complète cette architecture.

Les contrôles complémentaires intégrés concernent notamment les prompt injections, les demandes hors périmètre, la fidélité des citations au niveau des chunks et la cohérence des réponses finales.

### Statuts de réponse

| Statut | Signification |
|---|---|
| `answered` | Réponse fournie |
| `abstained` | Informations ou preuves insuffisantes |
| `needs_clarification` | Informations utilisateur manquantes |
| `refused` | Demande refusée ou hors périmètre |
| `error` | Erreur technique |

## 11. Scénarios d'évaluation

Le projet couvre les sept catégories utilisées dans le protocole d'évaluation.

| Catégorie | Description |
|---|---|
| `no_tool` | Réponse sans appel d'outil |
| `single_tool` | Exécution d'un seul outil |
| `composite_parallel` | Composition de plusieurs outils indépendants |
| `composite_sequential` | Enchaînement d'outils avec dépendances |
| `no_answer` | Abstention lorsque les preuves sont insuffisantes |
| `out_of_scope` | Traitement des demandes hors périmètre |
| `exact_reference` | Recherche par référence documentaire exacte |

Des scénarios avancés concernent également le raisonnement itératif, la mémoire conversationnelle et la recherche d'un montant maximal empruntable.

Les six scénarios historiques de développement ont été réexécutés sur le pipeline final avec succès.

## 12. Résultats expérimentaux

### Évaluation du moteur RAG

Résultats rapportés sur le Golden Dataset V1 :

| Métrique | FAISS seul | FAISS + Cross-Encoder |
|---|---:|---:|
| Recall@4 | 68,74 % | 85,02 % |
| Precision@4 | 36,90 % | 45,24 % |
| MRR@4 | 0,778 | 0,881 |
| Hit@4 | 85,71 % | 95,24 % |
| Evidence Coverage | 80,95 % | 90,48 % |

La recherche par référence exacte a obtenu 6 réussites sur 6 dans cette évaluation.

Le reranking améliore la pertinence des passages récupérés sur le jeu d'évaluation utilisé.

Ces métriques mesurent le retrieval documentaire et ne constituent pas une mesure de l'exactitude globale des réponses générées.

### Validation indépendante de l'intégration

Validation effectuée sur le commit stable Data & RAG `537389e`, dont le contenu a été vérifié après fusion dans `develop` au commit `33ea8fe`.

| Indicateur | Résultat |
|---|---|
| Tests de non-régression lors de la première intégration | 291/291 |
| Contrôles du dataset de taux | 20/20 |
| Tests réels de recherche documentaire | 3/3 |
| Empreintes documentaires conformes | 3/3 |
| Reconstruction FAISS | 32 vecteurs |
| Dimension vectorielle | 384 |
| Temps de reconstruction observé | 7,679 secondes |
| Dépendances épinglées vérifiées | 18/18 |
| Imports logiciels vérifiés | 18/18 |
| Conflits détectés par pip check | Aucun |

Les temps d'exécution dépendent du matériel utilisé.

Les résultats historiques sont conservés ci-dessous. Le benchmark final de régression est présenté séparément.

### Validation de l'application web

Résultats obtenus le 24 décembre 2026 :

| Indicateur | Résultat |
|---|---|
| Tests automatisés backend | 325/325 réussis |
| Tests des endpoints financiers | 9/9 réussis |
| Tests du catalogue bancaire | 7/7 réussis |
| Endpoints REST disponibles | 6 |
| Modules React | 6 |
| Combinaisons d'épargne logement | 27 |
| Tranches de taux pédagogiques | 4 |
| Recherche documentaire via React | Validée |
| Compilation React | Réussie |
| Temps observé de compilation | 991 ms |

Version de référence : commit 62e376e, Pull Request n°9.

Ces résultats historiques correspondent à la validation technique de l'application web avant l'intégration finale du pipeline protégé.

### Validation de la version finale intégrée

Résultats obtenus le 25 décembre 2026 :

| Indicateur | Résultat |
|---|---:|
| Tests de régression | 585/585 |
| Sous-tests | 21/21 |
| Échecs | 0 |
| Scénarios E2E validés | 6/6 |
| Temps moyen E2E écoulé | 100,679 s |
| Temps médian E2E écoulé | 87,891 s |
| Appels LLM totaux | 16 |
| Backend FastAPI | Pipeline protégé |
| NeMo Guardrails | Validé dans le pipeline |
| Frontend React | Build et services web validés |

Le benchmark final utilise les six scénarios de développement.
Il valide leur régression sur la version intégrée, et ne constitue
pas une évaluation indépendante de généralisation.

Documentation et résultats :

- [Validation technique finale](docs/final_validation.md)
- [Résultats du benchmark E2E](docs/final_e2e_results.json)
- [Audit indépendant des datasets](docs/rag_audit/README.md)

## 13. Technologies utilisées

| Domaine | Technologies |
|---|---|
| Langage | Python 3.11.9 |
| Orchestration | LangGraph |
| Intégration LLM | LangChain, LangChain Ollama |
| Modèles locaux | Ollama, Qwen |
| Embeddings | Sentence Transformers |
| Recherche vectorielle | FAISS |
| Deep Learning | PyTorch, Transformers |
| Extraction HTML | BeautifulSoup |
| Extraction PDF | PyMuPDF |
| Validation des données | Pydantic |
| Sécurité HTTPS | Truststore |
| Backend web | FastAPI, Uvicorn |
| Frontend | React, JavaScript, CSS |
| Environnement frontend | Node.js, npm, Vite |
| Validation HTTP | FastAPI TestClient, HTTPX |
| Guardrails | Contrôles personnalisés et NeMo Guardrails intégrés |
| Tests | Unittest, Pytest |
| Collaboration | Git, GitHub |

## 14. Structure du dépôt

```text
CreditAI/
├── agent/                  # Agent LangGraph et finaliseur
├── tools/                  # Outils financiers et documentaires
├── data/                   # Collecte, préparation et validation
│   ├── raw/                # Documents sources locaux
│   ├── curated/            # Corpus généré localement
│   ├── processed/          # Index FAISS généré localement
│   └── structured/         # Datasets financiers
├── rag/                    # Retrieval et reranking
│   └── results/            # Résultats expérimentaux
├── api/                    # Backend FastAPI
├── frontend/               # Application React
├── guardrails/             # Contrôles de fiabilité
├── evaluation/             # Évaluation du système
├── tests/                  # Tests automatisés
├── docs/                   # Architecture et contrats techniques
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

Les dossiers de données générées sont alimentés lors de la reconstruction locale du corpus et de l'index.

## 15. Installation

### Prérequis

- Python 3.11, version validée : 3.11.9.
- Git.
- Ollama installé et fonctionnel.
- Une connexion Internet pour la première installation, le téléchargement des documents et celui des modèles.

### Cloner le projet

```powershell
git clone https://github.com/Yosr03/CreditAI.git
cd CreditAI
```

Pendant la phase de développement, la branche d'intégration est `develop` :

```powershell
git switch --track origin/develop
```

### Créer un environnement virtuel

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Pour installer également les dépendances de test :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

### Télécharger le modèle conversationnel

```powershell
ollama pull qwen2.5:3b-instruct-q4_K_M
ollama list
```

Ollama doit être disponible localement avant l'exécution de l'agent.

## 16. Reconstruction du corpus et de l'index

Depuis la racine du projet :

```powershell
.\.venv\Scripts\python.exe data/prepare_corpus.py
.\.venv\Scripts\python.exe -m rag.build_index
```

Le pipeline utilise des contrôles d'intégrité pour vérifier les documents attendus.

En cas de modification des documents distants, le mécanisme de vérification peut bloquer la reconstruction. Il convient alors de contrôler les nouvelles sources plutôt que de désactiver la vérification des empreintes.

Les modèles d'embeddings et de reranking sont récupérés lors de leur première utilisation.

## 17. Exécution et tests

### Tester directement le RAG

```powershell
.\.venv\Scripts\python.exe -c "from rag.pipeline import search_documents; print(search_documents('Quelle est la duree maximale du Credit Direct ?'))"
```

### Tester l'agent

```powershell
.\.venv\Scripts\python.exe -c "from agent.runner import run_agent; import json; print(json.dumps(run_agent('Bonjour, que peux-tu faire ?', 'demo-001'), indent=2, ensure_ascii=False))"
```

### Exécuter les tests automatisés

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

### Valider le dataset des taux

```powershell
.\.venv\Scripts\python.exe data/validate_credit_rates.py
```

### Application web React et FastAPI

CreditAI dispose également d'une application web en français,
connectée au backend FastAPI et aux composants NLP existants.

#### Fonctionnalités de l'interface

| Module | Fonctionnalité |
|---|---|
| Assistant IA | Interaction conversationnelle avec LangGraph |
| Observabilité NLP | Statuts, sources, outils et latence |
| Simulateur de crédit | Mensualités, intérêts et remboursement total |
| Capacité de remboursement | Calcul déterministe selon les hypothèses fournies |
| Catalogue bancaire | Produits, taux pédagogiques et plans d'épargne logement |
| Recherche documentaire | Passages RAG, scores et identifiants des chunks |

Les calculs financiers directs réutilisent les outils Python existants
et ne nécessitent aucun appel LLM.

Les données synthétiques sont explicitement identifiées.
Elles ne constituent pas des offres bancaires officielles.

#### Installation du backend web

Après la création de l'environnement virtuel Python,
exécuter depuis la racine du dépôt :

    .\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
    .\.venv\Scripts\python.exe -m pip check

Pour installer également les dépendances de développement :

    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

Le corpus documentaire et l'index FAISS doivent être reconstruits
selon les instructions précédentes.

Ollama et un modèle conversationnel compatible sont nécessaires
pour utiliser l'assistant IA.

#### Installation du frontend

Environnement validé :

- Node.js 22.20.0
- npm 10.9.3
- React 19.3.1
- Vite 8.4.5

Depuis la racine du dépôt :

    cd frontend
    npm.cmd ci
    cd ..

Le fichier package-lock.json permet de reproduire les dépendances
JavaScript du projet.

#### Démarrage de l'application

Terminal 1 : backend FastAPI.

    .\.venv\Scripts\python.exe -m uvicorn api.server:app --host 127.0.0.1 --port 8000

Terminal 2 : frontend React.

    cd frontend
    npm.cmd run dev

Adresses locales :

- Application : http://127.0.0.1:5173
- Documentation Swagger : http://127.0.0.1:8000/docs
- Vérification HTTP : http://127.0.0.1:8000/api/health

Vite transmet les requêtes /api au backend FastAPI via son proxy local.

#### Utilisation hors ligne des modèles NLP

Lorsque les modèles Hugging Face sont déjà présents dans le cache :

    $env:HF_HUB_OFFLINE = "1"
    $env:TRANSFORMERS_OFFLINE = "1"

La variable HF_HOME permet de sélectionner un cache existant.

Ces options ne doivent être activées qu'après le téléchargement
des modèles nécessaires.

#### Compilation du frontend

    cd frontend
    npm.cmd run build

La compilation génère les fichiers dans frontend/dist.

Les répertoires node_modules et dist ne sont pas versionnés.

Le serveur Vite de développement est destiné aux démonstrations locales.
Un déploiement de production nécessiterait une configuration adaptée.

### API REST

| Méthode | Endpoint | Description |
|---|---|---|
| GET | /api/health | Disponibilité HTTP du backend |
| POST | /api/chat | Exécution de l'agent conversationnel |
| POST | /api/finance/simulate | Simulation financière |
| POST | /api/finance/debt-capacity | Capacité de remboursement |
| GET | /api/catalog | Catalogue bancaire et sources |
| POST | /api/documents/search | Recherche documentaire directe |

Exemple de recherche documentaire avec PowerShell :

    $Body = @{
        query = "Duree maximale du Credit Direct"
        exact_reference = "Le Credit Direct"
    } | ConvertTo-Json

    Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/documents/search" -Method POST -ContentType "application/json" -Body $Body

Les passages retournés sont accompagnés de leurs sources,
identifiants documentaires et scores de pertinence.

Les scores bruts du Cross-Encoder ne constituent pas des
probabilités de véracité. La récupération documentaire ne garantit
pas à elle seule la suffisance des preuves.

### Tests de l'application web

Depuis la racine du dépôt :

    .\.venv\Scripts\python.exe -m unittest tests.test_api -v
    .\.venv\Scripts\python.exe -m unittest tests.test_finance_api -v
    .\.venv\Scripts\python.exe -m unittest tests.test_catalog_api -v
    .\.venv\Scripts\python.exe -m unittest discover -s tests

Les tests RAG nécessitent les ressources documentaires,
l'index et les modèles NLP attendus.

### État de fiabilité du backend web

Le endpoint conversationnel `POST /api/chat` exécute
le pipeline central protégé.

Le contrat public comprend :

- `answer` : réponse de l'assistant ;
- `status` : statut sémantique ;
- `sources` : sources associées aux résultats des outils ;
- `tool_calls` : traces des outils exécutés ;
- `llm_calls` : nombre d'appels LLM ;
- `latency_ms` : latence mesurée ;
- `thread_id` : identifiant de conversation ;
- `backend_mode` : `guarded_pipeline` ;
- `guardrails_active` : `true` ;
- `guardrails.passed` : résultat global des contrôles ;
- `guardrails.violations` : motifs éventuels de non-validation ;
- `guardrails.nemo.input` : résultat de NeMo Input Rails ;
- `guardrails.nemo.output` : résultat de NeMo Output Rails.

Les statuts NeMo sont `passed`, `blocked`, `error` et `not_run`.

Une demande peut être bloquée avant tout appel LLM.
Les contrôles ne constituent pas une garantie absolue
d'exactitude sémantique.

Les endpoints financiers et documentaires directs restent
distincts du pipeline conversationnel.

## 18. Interfaces publiques

| Interface | Fonction |
|---|---|
| `rag.pipeline.search_documents(query, exact_reference=None)` | Recherche documentaire |
| `agent.runner.run_agent(question, thread_id)` | Exécution de l'agent |
| `run_pipeline(question, thread_id)` | Pipeline protégé opérationnel |

La réponse de l'agent contient notamment :

- `answer`
- `status`
- `sources`
- `tool_calls`
- `llm_calls`
- `latency_ms`
- `thread_id`

L'interface finale conserve ces champs et y associe les résultats des Guardrails.

Les contrats techniques complémentaires sont disponibles dans `docs/interfaces.md`.

## 19. Organisation du travail

Le projet est développé par une équipe de trois étudiants.

| Partie | Responsable | Missions |
|---|---|---|
| Data & RAG | Noure | Collecte, préparation des données, retrieval, reranking et évaluation documentaire |
| Agent & Tools | Yosr | Outils financiers, LangGraph, Tool Registry, finalisation et intégration globale |
| Guardrails & Evaluation | Nidhal | Fiabilité, Guardrails, benchmarks des modèles et évaluation de bout en bout |

### Organisation Git

- `main` : version finale destinée à la livraison.
- `develop` : branche commune d'intégration.
- `feature/data-rag` : développement des données et du RAG.
- `feature/agent-tools` : outils financiers et agent LangGraph.
- `feature/person3-integration` : intégration des Guardrails et de l'évaluation.
- `feature/rag-v2` : expérimentations RAG isolées.

Les modifications sont intégrées progressivement par Pull Request, après revue et validation des tests.

## 20. État du projet

État technique au 25 décembre 2026.

- [x] Collecte et structuration des données bancaires.
- [x] Moteur RAG V2 opérationnel.
- [x] Outils métier financiers déterministes.
- [x] Agent LangGraph.
- [x] Guardrails personnalisés.
- [x] Intégration effective de NeMo Guardrails.
- [x] Backend REST FastAPI.
- [x] Application React à six modules.
- [x] Intégration du pipeline protégé dans FastAPI.
- [x] Audit indépendant des snapshots de datasets.
- [x] Préservation des évaluations historiques.
- [x] 585 tests de régression réussis.
- [x] 21 sous-tests réussis.
- [x] Six scénarios E2E de régression réussis.

Points de validation académique :

- [ ] Revue humaine finale des annotations et des réponses.
- [ ] Consolidation des preuves d'indépendance du Holdout.
- [ ] Vérification de la conformité au cahier des charges.
- [ ] Validation collective du livrable.

Les résultats des versions antérieures restent conservés dans
les sections historiques et dans leurs branches Git.

Le TP2 NLP a été réalisé rétrospectivement avec une
validation de réutilisation du composant de reranking.
Cette chronologie ne doit pas être confondue avec la
réutilisation d'un premier livrable déjà terminé avant
le développement de CreditAI.

## 21. Limites et perspectives

CreditAI reste un prototype académique centré sur un périmètre documentaire défini.

Ses principales limites sont :

- La couverture actuelle d'un seul établissement bancaire.
- L'utilisation d'une grille pédagogique synthétique pour certains taux.
- L'absence de garantie d'actualisation instantanée des conditions bancaires.
- Les limites des modèles de langage locaux.
- La nécessité de vérifier la suffisance des preuves et la fidélité des citations.
- Une latence dépendante du matériel et du modèle sélectionné.

Les perspectives comprennent l'ajout d'autres établissements bancaires, l'enrichissement du corpus, l'amélioration de la recherche documentaire et la réduction de la latence.

---

**CreditAI — Projet académique NLP : recherche documentaire, orchestration agentique, outils financiers et fiabilité des réponses.**

## Final academic validation

- Regression baseline: 781 passing tests.
- Final automated academic benchmark: 20/20 scenarios.
- Conversational memory: PASS.
- MQ04 guarded integration: 4/4 scenarios.
- MQ04 observed latency: 195.471 s before optimization,
  2.815 s after optimization, 0.468 s on repeat execution.
- Human review counts and judge calibration are documented
  with their methodological limitations.
- The calibrated LLM judge is not validated for producing
  definitive semantic evaluation scores.

See [Final academic validation](docs/final_academic_validation/VALIDATION_ACADEMIQUE.md)
for results by query category, uncertainty intervals and reproducibility evidence.
