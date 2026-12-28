# Validation finale de CreditAI

## Résultats techniques

- Tests de régression : 742/742.
- Scénarios académiques automatisés : 20/20.
- Mémoire conversationnelle : validée.
- Latence moyenne académique : 13,572 secondes.
- Nombre total d'appels LLM : 7.
- Précision et rappel des sources : 100 % sur 13 cas évaluables.
- Scénarios supplémentaires PEL : 4/4.
- Latence PEL : 2,015 s au premier appel et 0,398 s à chaud.
- Simulation directe : 0,41 s lors du retest console antérieur au checkpoint.
- Contrôles NeMo d'entrée et de sortie : validés.
- Production React : build réussi.

## Application

CreditAI comprend sept interfaces :
accueil, conseiller immobilier, simulation de crédit,
capacité de remboursement, catalogue bancaire,
recherche documentaire et diagnostic technique.

## Reproductibilité

Modèle : qwen2.5:3b-instruct-q4_K_M.
Les paramètres du modèle et les résultats détaillés figurent
dans le rapport JSON du benchmark.

## Limites scientifiques

Le jeu académique de 20 questions a été utilisé pendant
le développement et les corrections. Il ne constitue pas
un holdout indépendant.

Les résultats annoncés sont ceux des contrôles automatisés.
La validation sémantique humaine reste en attente.
Les taux indicatifs ne constituent pas des offres bancaires.

Les comparaisons de latence sont des mesures observées
sur le matériel local, sans garantie de conditions
de cache et de charge strictement identiques.

## Validation humaine

Le fichier human_review_pending.csv contient les questions,
les faits attendus, les réponses et les champs réservés
aux évaluateurs humains.

Les colonnes doivent être renseignées par de véritables
évaluateurs. Le résultat automatique a été retiré de ce
fichier pour limiter le biais de revue.


Commit technique validé : 3e8e6c077ed12d02e845a786b52bafd0ed895d27
