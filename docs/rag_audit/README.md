# CreditAI — Audit indépendant des datasets RAG, étape 02

**Périmètre** : archive rag-dataset-audit-02-20261225-001228-308865.zip, SHA-256
`9017b89799d2d7565c029be6970155e8027830119cae3b669b49a3ac365cebf5`.
Les données originales sont conservées. Aucun réglage, benchmark, index ou code RAG n'a été exécuté ou modifié.

## Inventaire et qualité

229 fichiers de preuve vérifiés, 20 occurrences de jeux JSONL regroupées en 6 versions distinctes. Se reporter aux emplacements exacts dans audit02_results.json.

| Jeu | Lignes | Avec réponse annotée | Sans réponse annotée | Observation |
|---|---:|---:|---:|---|
| Gold V1 | 30 | 26 | 4 | Développement historique |
| Gold V2 | 30 | 26 | 4 | Développement ; RAG_019 a un document attendu non repris dans les groupes d'évidence |
| Calibration | 40 | 20 | 20 | 40 annotations pending_review |
| Holdout P3 ancien | 20 | 18 | 2 | 20 questions présentent une corruption apparente |
| Holdout P3 ancien sémantique | 20 | 18 | 2 | Même jeu, références exactes retirées ; 20 questions présentent une corruption apparente |
| Holdout P1 V3.1 | 20 | 16 | 4 | Aucun défaut structurel détecté par ces contrôles ; revue humaine à confirmer |

Aucun identifiant dupliqué ni paire question normalisée/référence dupliquée à l'intérieur d'une version. Deux questions génériques de Gold V2 identiques avec des références différentes ne constituent pas la même paire. Les caractères '?' internes aux mots des anciens holdout sont présents dans les blobs Git originaux, et non seulement dans l'export précédent. Ne pas tenter de restaurer les accents par devinette : retrouver les fichiers sources.

## Corpus et provenance

Les quatre copies accessibles contiennent exactement les mêmes octets de corpus (29 documents) et de chunks (32 identifiants uniques). Les ensembles documentaires corpus/chunks concordent. Les empreintes des chunks, le fingerprint canonique calculé comme dans VectorStore et le nombre de chunks concordent avec les quatre manifestes V1. Tous les identifiants documentaires attendus des six jeux existent dans ces 29 documents. Ce contrôle ne certifie pas la présence de chaque fait ni la validité humaine des labels.

Les octets de index.faiss, les documents bruts et l'index V2 ne sont pas fournis : intégrité binaire/pertinence V2 et authenticité documentaire externe non vérifiées. 18 occurrences d'artefacts absents, non assimilables à 18 erreurs.

## Chevauchements

| Comparaison | Questions normalisées communes | Documents communs | Faits normalisés identiques (littéraux) |
|---|---:|---:|---:|
| Gold V2 / Calibration | 0 | 12 | 0 (Calibration ne contient pas de faits annotés) |
| Gold V2 / Holdout P1 | 0 | 10 | 1 |
| Calibration / Holdout P1 | 0 | 7 | 0 (Calibration ne contient pas de faits annotés) |

Le partage d'un document est normal pour un corpus fixe et ne prouve pas une fuite. L'absence de questions exactement identiques ne prouve pas l'indépendance sémantique. Le diagnostic initial a relevé des recouvrements partiels de faits entre plusieurs questions du holdout P1 (notamment HOLD_017, HOLD_018, HOLD_026, HOLD_029, HOLD_032) et des questions de développement/calibration. Une revue humaine aveugle doit les qualifier. Les deux anciennes versions P3 ont 20 identifiants communs, et les versions anciennes et P1 partagent 9 identifiants dont certains désignent des intentions différentes : les identifiants doivent être interprétés avec leur version, pas globalement.

## Historique et gel des configurations

Comparaison des octets entre e2ae6399ba8677ab71908d184870d61b71179bb6 (protocole) et df7d0861c8c63742aef42c49991acdcd25548094 (livraison) : les 12 fichiers comparés d'évaluation, d'expérimentation, de modèles, d'enrichissement, de décomposition et de calibration sont identiques. Le pipeline et le runtime ont changé pour rendre V2 opérationnelle. Les configurations du benchmark inscrites dans evaluate_holdout.py sont inchangées : V1 20/4, V2 10/4, V3 10/4. L'inspection statique des scripts de réglage exportés ne montre pas de lecture directe du holdout P1 ; les scripts de réglage s'appuient sur Gold V2/Calibration. Ceci soutient le respect du protocole, sans prouver l'absence d'ajustement manuel hors Git.

Le hash du holdout final correspond au rapport de correction après normalisation CRLF ; la différence LF/CRLF est distincte d'une modification de contenu. Le fichier original antérieur à HOLD_026 (hash be581d8c...) est absent. La liste de faits finale correspond au rapport déclaré. La lecture du corpus SRC002-S11 confirme les deux faits ajoutés (possibilité d'ajouter un crédit El HILMA et un crédit direct). L'audit ne confirme pas la chronologie réelle de l'annotation ni la revue indépendante. Le rapport brut holdout_evaluation.json est absent.

## Conclusion et actions

**Indépendance du holdout : non démontrée complètement.** Le résultat V2 est préliminairement recevable comme comparaison de retrieval ; ni les réponses de l'agent ni la validité bancaire ne sont certifiées. Actions :
1. Obtenir les originaux P3 et la provenance des annotations, sans écraser les jeux historiques.
2. Demander à P1 le rapport brut et les manifestes V2, ainsi que la version pré-correction HOLD_026.
3. Revue humaine de Calibration, RAG_019 et des chevauchements sémantiques ; documenter l'examinateur et la décision.
4. Geler un nouveau holdout indépendant si les anciens jeux ont influencé les réglages ; ne jamais régler sur le jeu final.
5. Valider les scénarios agent après l'intégration, avec un jeu distinct.

## Reproductibilité

Depuis la racine du dépôt, Python 3.11, sans dépendance externe :
```
python evaluation/dataset_audit/audit_snapshot.py <archive-02.zip> --output <fichier-nouveau.json>
python -m unittest discover -s tests -p test_rag_snapshot_audit.py -v
```
Le script vérifie les octets SHA-256, les schémas des champs utilisés, les références, les motifs d'encodage, les doublons exacts normalisés, les chevauchements et le gel des fichiers. Il ne réalise ni jugement sémantique automatique ni recherche en ligne. Les 11 tests ciblés ont réussi dans l'environnement d'audit ; la suite complète du dépôt n'a pas été lancée ici. Les rapports ne contiennent pas les textes des questions du holdout.
