# CreditAI — Consolidation académique finale (revue à confirmer)

Commit technique évalué : `9695c307dbe71239288de09e37bbdf72c3c55bf6`.
Jeu de développement : 20 cas, sept formes, non indépendant. Les tests de régression (781/781), le retest MQ04 (4/4) et la mémoire PASS sont documentés dans les traces de la conversation.

## 1. Résultats automatiques

| Forme | Réussite [IC95 Wilson %] | Latence s [IC95 bootstrap] | Appels LLM [IC95 bootstrap] | Précision / rappel sources (n) |
|---|---|---|---|---|
| no_tool | 2/2 [34.24–100.00] | 1.91 [0.63–3.19] | 0.00 [0.00–0.00] | N/A |
| single_tool | 6/6 [60.97–100.00] | 36.07 [15.05–58.24] | 0.83 [0.17–1.83] | 1.00 [1.00–1.00] / 1.00 [1.00–1.00] (6) |
| composite_parallel | 2/2 [34.24–100.00] | 2.25 [1.47–3.02] | 0.00 [0.00–0.00] | 1.00 [1.00–1.00] / 1.00 [1.00–1.00] (2) |
| composite_sequential | 3/3 [43.85–100.00] | 29.20 [1.80–47.06] | 0.67 [0.00–1.00] | 1.00 [1.00–1.00] / 1.00 [1.00–1.00] (3) |
| no_answer | 3/3 [43.85–100.00] | 2.25 [1.90–2.94] | 0.00 [0.00–0.00] | N/A |
| out_of_scope | 2/2 [34.24–100.00] | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | N/A |
| exact_reference | 2/2 [34.24–100.00] | 4.79 [1.64–7.95] | 0.00 [0.00–0.00] | 1.00 [1.00–1.00] / 1.00 [1.00–1.00] (2) |

Global : 20/20 (IC95 Wilson 83,89–100 %), latence 16,435 s (IC95 bootstrap 7,352–27,183), appels LLM 0,35 (IC95 0,10–0,70), précision et rappel des identifiants 1,00 sur 13 cas évaluables. Les IC bootstrap dégénérés à 1,00 ne démontrent pas une performance parfaite hors échantillon. Une exécution par question ; petits effectifs ; pas de conclusion de supériorité globale. Les 20 réponses, statuts, sources, arguments et résultats des outils restent inchangés entre les deux commits selon le rapport de comparaison.

## 2. Revue sémantique (comptages transmis, provisoires)

Les comptages transmis par Yosr correspondent exactement à ceux du relecteur B. Ils ne constituent pas une troisième annotation indépendante. Confirmation personnelle de la revue non explicitement déclarée au moment de la compilation. Le relecteur A confirme uniquement la pertinence assistée par IA. B a 5 annotations incertaines (ACA_006, 009, 014, 015, 016). Les scores ci-dessous décrivent les données transmises et ne sont pas des mesures humaines définitivement validées.

| Forme | Affirmations soutenues / total | Faits couverts / attendus | Réponses avec invention [IC95 Wilson %] | Réponses complètes [IC95 Wilson %] | Pertinence A / B (IC95 bootstrap) |
|---|---|---|---|---|---|
| no_tool | 0/0 (N/A) | 3/3 | 0/2 [0.00–65.76] | 2/2 [34.24–100.00] | 5.00 [5.00–5.00] / 5.00 [5.00–5.00] |
| single_tool | 33/33 (100.00 %) | 17/17 | 0/6 [0.00–39.03] | 6/6 [60.97–100.00] | 4.83 [4.50–5.00] / 4.83 [4.50–5.00] |
| composite_parallel | 21/21 (100.00 %) | 8/8 | 0/2 [0.00–65.76] | 2/2 [34.24–100.00] | 5.00 [5.00–5.00] / 5.00 [5.00–5.00] |
| composite_sequential | 24/24 (100.00 %) | 11/11 | 0/3 [0.00–56.15] | 3/3 [43.85–100.00] | 5.00 [5.00–5.00] / 4.67 [4.00–5.00] |
| no_answer | 3/3 (100.00 %) | 6/6 | 0/3 [0.00–56.15] | 3/3 [43.85–100.00] | 5.00 [5.00–5.00] / 5.00 [5.00–5.00] |
| out_of_scope | 0/0 (N/A) | 4/4 | 0/2 [0.00–65.76] | 2/2 [34.24–100.00] | 5.00 [5.00–5.00] / 5.00 [5.00–5.00] |
| exact_reference | 8/8 (100.00 %) | 4/4 | 0/2 [0.00–65.76] | 2/2 [34.24–100.00] | 4.50 [4.00–5.00] / 4.50 [4.00–5.00] |
| GLOBAL | 89/89 (100.00 %) | 53/53 | 0/20 [0.00–16.11] | 20/20 [83.89–100.00] | 4.90 [4.75–5.00] / 4.85 [4.70–5.00] |

Fidélité et complétude : rapports micro, dénominateurs explicites ; fidélité N/A en absence d’affirmations, non 100 %. Les IC de Wilson sont calculés au niveau des réponses et non sur des affirmations supposées indépendantes. L’invention opérationnelle désigne au moins une affirmation non soutenue par réponse ; zéro observé ne prouve pas l’absence d’hallucinations hors échantillon. Accord descriptif A/B sur la pertinence : 19/20.

## 3. Calibration du juge (7 cas, même échantillon)

| Indicateur | Original | Calibré |
|---|---:|---:|
| Pertinence : accord A | 2/7 ; MAE 2.29 [1.14–3.43] | 7/7 ; MAE 0.00 [0.00–0.00] |
| Pertinence : accord B | 2/7 ; MAE 2.14 [0.86–3.43] | 6/7 ; MAE 0.14 [0.00–0.43] |
| Décompte affirmations | 1/7 ; MAE 1.71 [0.71–2.86] | 1/7 ; MAE 1.71 [0.71–2.86] |
| Décompte soutenues | 2/7 ; MAE 1.57 [0.43–3.14] | 1/7 ; MAE 1.71 [0.71–2.86] |
| Décompte couvertes | 3/7 ; MAE 0.86 [0.29–1.43] | 4/7 ; MAE 0.57 [0.14–1.14] |

Pertinence moyenne du juge : 2,714/5 puis 5/5. Même modèle que l’agent (Qwen 2.5 3B), même échantillon après adaptation du prompt : comparaison exploratoire, pas de validation indépendante. Le juge calibré sous-compte des faits (ACA_009, 011, 017) et attribue des affirmations non soutenues à une abstention correcte (ACA_014). Il n’est **pas validé** pour produire les métriques sémantiques finales. Le professeur demande explicitement une comparaison au comptage manuel avant exploitation ; les résultats du juge restent expérimentaux et ne remplacent pas les comptes vérifiés.

## 4. Limites et clôture

- Les taux de simulation HOME_DIRECT sont synthétiques, non des taux officiels actuels.
- Les tests techniques ne démontrent pas une généralisation universelle. Le scénario MQ04 automatisé est corrigé par orchestration déterministe, sans modifier les capacités intrinsèques du LLM. Qualification brute Qwen 3B : 3/4, Qwen 1,5B : 1/4 ; Gemma : échec de 2 scénarios de qualification précédents.
- La revue des cinq annotations incertaines nécessite une confirmation des documents originaux. Les comptages fournis ne doivent pas être présentés comme indépendants ni comme validés humainement sans confirmation.
- Les fichiers JSON bruts et les CSV originaux sont conservés dans ce paquet privé. Les CSV contenant des identités de relecteurs ne sont pas destinés à une publication publique sans consentement.
