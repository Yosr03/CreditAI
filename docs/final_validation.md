# CreditAI - Validation technique finale

## 1. Version evaluée

- Commit : `686862f6edbfca12de5f18a6ed242242c9a29b8a`
- Branche : `feature/integration-final`
- Modele : `qwen2.5:3b-instruct-q4_K_M`
- Temperature : 0.0
- RAG operationnel : V2
- FAISS Top 10 et Cross-Encoder Top 4
- Guardrails personnalises et NeMo Guardrails

## 2. Validation automatisee

| Verification | Resultat |
|---|---:|
| Tests de regression | 585/585 |
| Sous-tests | 21/21 |
| Tests echoues | 0 |
| Avertissements de deprecation | 4 |
| Benchmark E2E | 6/6 |
| Construction React | PASS |
| Verification des dependances | PASS |

## 3. Benchmark End-to-End

| Scenario | Statut | Latence (s) | Appels LLM | Resultat |
|---|---|---:|---:|---|
| S1 - Explicit debt assumption | answered | 114.283 | 3 | PASS |
| S2 - Documentary exact reference | answered | 12.578 | 0 | PASS |
| S3 - Sequential inverse simulation | answered | 96.905 | 3 | PASS |
| S4 - Direct financial simulation | answered | 78.876 | 3 | PASS |
| S5 - Synthetic grid optimization | answered | 231.325 | 4 | PASS |
| S6 - Unavailable official rate | abstained | 70.108 | 3 | PASS |

- Scenarios reussis : 6/6.
- Temps moyen ecoule : 100.679 s.
- Temps median ecoule : 87.891 s.
- Nombre total d'appels LLM : 16.

## 4. Architecture integree

React -> FastAPI -> Input Guardrails -> NeMo Input Rails -> Agent LangGraph -> RAG V2 et outils metier -> Output Guardrails -> NeMo Output Rails.

Les calculs financiers sont deterministes.

Les endpoints financiers et documentaires directs sont distincts du pipeline conversationnel.

## 5. Provenance et fiabilite

- Les hypotheses utilisateur ne sont pas presentees comme des regles bancaires officielles.
- Les taux synthetiques sont identifies explicitement.
- Les calculs reposent sur les resultats des outils Python.
- Les sources documentaires proviennent du corpus collecte.
- Les demandes non autorisees peuvent etre bloquees avant tout appel au LLM.
- Les controles Guardrails ne garantissent pas a eux seuls la veracite semantique de chaque reponse.

## 6. Limites scientifiques

Le benchmark E2E mesure la regression sur six scenarios utilises pendant le developpement. Il ne constitue pas une evaluation independante de generalisation.

Le benchmark RAG V1/V2/V3 est documente separement dans les livrables P1.

L'independance complete des datasets doit rester qualifiee selon les conclusions de l'audit et les preuves disponibles.

Les mesures de latence dependent du materiel local, du modele, du cache et de l'execution. Une execution par scenario a ete realisee dans ce benchmark.

La revue humaine independante n'est pas declaree terminee.

CreditAI est un prototype academique et non un systeme d'octroi bancaire operationnel.

## 7. Reproductibilite

```powershell
python -m pytest tests -q
python -m evaluation.final_integration_benchmark --output final-e2e.json
```

Le modele Ollama et les modeles RAG doivent etre disponibles dans l'environnement local.

Rapport synthetique versionne : `final_e2e_results.json`.

Empreinte SHA-256 du rapport JSON brut :

`3c02b2a92930f56de56e1d552c498a6bd2608a722f55385b721f0ecbace130e4`
