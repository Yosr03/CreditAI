# CreditAI — Traçabilité de la réutilisation NLP

## 1\. Objectif

Ce document établit la provenance des composants du moteur

de recherche documentaire de CreditAI et distingue :

* La continuité méthodologique avec les travaux du module NLP.
* Les adaptations techniques au domaine bancaire.
* Les développements spécifiques à CreditAI.
* La réutilisation effective de code antérieur, lorsqu'elle

  peut être démontrée.

## 2\. Sources pédagogiques vérifiées

* Workshop_Agentic_RAG_13_12_26.pdf
* Agentic_RAG_Demo.zip
* Agentic_RAG_Demo_local_v5.ipynb

L'archive contient uniquement le notebook de démonstration

du workshop.

La comparaison SHA-256 confirme que le notebook de l'archive

et le notebook local sont strictement identiques.

SHA-256 :

2C4B4D21C9890B9A522F913BFE9A883F52352FF750AFC69E7AA54F1A01A3767E

## 3\. Références pédagogiques

Le support du workshop établit les liens suivants :

* Page 10 : bi-encodeur et cross-encodeur de la séance 2.
* Page 22 : architecture RAG et recherche en deux étapes.
* Page 23 : chunking et conventions d'encodage E5.
* Page 24 : continuité avec l'architecture de la séance 2.
* Page 25 : orchestration avec LangChain et LCEL.

## 4\. Tableau de traçabilité

| Composant | Workshop | CreditAI | Classification |

|---|---|---|---|

| Corpus | Documents universitaires fictifs | Documents BH Bank | Développement spécifique |

| Chunking | RecursiveCharacterTextSplitter | Découpage personnalisé | Implémentation différente |

| Taille des chunks | 500 caractères | 500 caractères | Paramètre commun |

| Overlap | 100 caractères | 100 caractères | Paramètre commun |

| Bi-encodeur | E5 Base V2 | Multilingual E5 Small | Adaptation méthodologique |

| Indexation | FAISS via LangChain | FAISS natif | Implémentation différente |

| Cross-encodeur | MS MARCO MiniLM L6 | mMARCO MiniLM L12 | Adaptation méthodologique |

| Retrieval V1 | Top 20 | Top 20 | Paramètre commun |

| Reranking | Top 4 | Top 4 | Paramètre commun |

| LangChain | Chaîne LCEL | BaseRetriever expérimental | Implémentation différente |

| Recherche exacte | Non identifiée | references.py | Développement spécifique |

| Intégrité documentaire | Non identifiée | SHA-256 | Développement spécifique |

| Préservation des tableaux | Non identifiée | chunking.py | Développement spécifique |

| Enrichissement métier | Non identifié | domain_enrichment.py | Développement spécifique |

| Décomposition | Non identifiée | query_decomposition.py | Développement spécifique |

| Benchmark indépendant | Non identifié | evaluate_holdout.py | Développement spécifique |

| Bootstrap apparié | Non identifié | analyze_holdout.py | Développement spécifique |

## 5\. Apports spécifiques de CreditAI

* Collecte et structuration des documents bancaires.
* Distinction entre données officielles et synthétiques.
* Traçabilité des sources et références documentaires.
* Vérification de l'intégrité des fichiers.
* Adaptation des modèles au contexte multilingue.
* Enrichissement sémantique métier.
* Décomposition des requêtes composites.
* Évaluation de la couverture des preuves.
* Benchmark indépendant et analyse statistique appariée.

## 6\. Configurations expérimentales

| Version | Enrichissement métier | Décomposition | Top K | Top N |

|---|---|---|---|---|

| V1 | Non | Non | 20 | 4 |

| V2 | Oui | Non | 10 | 4 |

| V3 | Oui | Oui | 10 | 4 |

Les trois configurations utilisent le corpus enrichi par

les métadonnées documentaires. L'enrichissement métier

désigne ici l'ajout supplémentaire de synonymes et de

variantes lexicales dans embedding_text pour V2 et V3,

sans modification des textes documentaires originaux.

La V1 reste la configuration stable intégrée.

Les versions V2 et V3 sont conservées sur la branche

expérimentale feature/rag-v2.

Les paramètres sont figés avant réception du benchmark

indépendant.

## 7\. Preuves de reproductibilité

Corpus original SHA-256 :

754C35A77C7D4A9591BEA148CA65D44039D34F3877F287B32822024FBF92B64D

Corpus enrichi SHA-256 :

630DFEEA6F5836581F07E8268D4B738C86ED988117C5FF0FE49A1F6DA4F3382F

Vérifications réalisées :

* 29 sections dans chaque corpus.
* Identifiants documentaires identiques.
* Aucun texte documentaire original modifié.
* Champ embedding_text présent dans le corpus enrichi.

Version stable P1 : 537389e

Intégration develop : 33ea8fe

Version expérimentale : 1a78f27

Tests expérimentaux : 250/250 réussis.

## 8\. Point ouvert de conformité pédagogique

Le premier livrable NLP demandé par le professeur

n'a pas encore été formellement identifié.

L'archive du workshop ne constitue pas, à elle seule,

une preuve de réutilisation effective du premier livrable.

Les anciens notebooks de la séance 2 consacrés au

bi-encodeur et au cross-encodeur restent à retrouver.

Statut : NON CONFIRME.

Actions restantes :

* Identifier le premier livrable.
* Vérifier son contenu et sa provenance.
* Comparer ses composants avec CreditAI.
* Identifier les éventuelles reprises effectives de code.
* Compléter le tableau de traçabilité.

## 9\. Conclusion provisoire

CreditAI présente une continuité méthodologique avec

l'architecture de recherche enseignée durant le module NLP.

Cependant, la réutilisation effective du premier livrable

ne peut pas être déclarée comme vérifiée à ce stade.

Cette distinction garantit la transparence de notre

démarche scientifique et pédagogique.


## Retrospective TP2 completion - 2026-12-24

### Context

The original Sahla TP2 final exercise had not been completed
before CreditAI development.

It was completed retrospectively on December 24, 2026,
in a separate Python environment.

This chronology is explicitly documented to avoid claiming
historical reuse that did not occur.

### Completed deliverable

- Notebook: TP2_Sahla_Complete.ipynb
- Corpus: 160 customer reviews
- Languages: French and Tunisian Arabizi
- Five evaluation queries per language
- Five retrieval architectures
- Precision@5 and Mean Reciprocal Rank
- Standard error and comparative analysis
- Exact reference evaluation

### Evaluated architectures

1. BM25
2. Dense retrieval
3. Reciprocal Rank Fusion
4. BM25 followed by cross-encoder reranking
5. RRF followed by cross-encoder reranking

### Experimental results

| Architecture | French P@5 | French MRR | Arabizi P@5 | Arabizi MRR |
|---|---:|---:|---:|---:|
| BM25 | 0.48 | 0.7667 | 0.20 | 0.2132 |
| Dense | 0.44 | 0.8500 | 0.32 | 0.5106 |
| RRF | 0.48 | 0.9000 | 0.28 | 0.4315 |
| BM25 + Cross-encoder | 0.52 | 0.8000 | 0.32 | 0.4132 |
| RRF + Cross-encoder | 0.60 | 0.8000 | 0.36 | 0.3839 |

The hybrid reranked architecture achieved the highest
observed Precision@5 in both languages.

However, the measured differences do not establish
statistically supported superiority under the exercise's
comparison criterion.

All five architectures retrieved the tested exact
reference at rank one.

A single exact-reference example does not establish
general reliability for arbitrary identifiers.

### Actual component reuse

Component: rag/reranker.py

Source branch: feature/rag-v2

Source commit:

5d61ac15f4ad5c67b7e80339ae8a45c313b9f8d9

SHA-256:

86D460CC85B7139A19EBAAEF96E8B0316D4C45D594F741F6D33AC59DAD3CB7DE

The original CreditAI reranker was copied without
modification into the separate TP2 environment.

An adapter converted TP2 candidate documents into the
input format expected by the CreditAI reranker.

Four aggregate metric comparisons passed:

- French BM25 + Cross-encoder.
- French RRF + Cross-encoder.
- Arabizi BM25 + Cross-encoder.
- Arabizi RRF + Cross-encoder.

The comparisons establish aggregate metric equivalence,
not necessarily identical per-query rankings.

### Review and delivery

The team integration lead reviewed the initial archive
and confirmed the consistency of the results, the
reranker checksum and the four reuse comparisons.

Two requested corrections were addressed:

- Recorded output for Example 12.
- Clarified dense retrieval performance on exact references.

Final archive:

TP2_Sahla_Delivery_Final.zip

The corrected archive was delivered to the integration lead.

### Compliance interpretation

The completed TP2 demonstrates actual component reuse
from CreditAI to TP2 and compatibility between both
retrieval architectures.

It does not establish that a previously completed TP2
deliverable was reused during CreditAI development.

The retrospective exercise remains separate from the
CreditAI independent retrieval benchmark.

No frozen CreditAI retrieval configuration was modified.

The final V1/V2/V3 selection remains pending independent
holdout evaluation.
