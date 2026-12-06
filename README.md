# IT Repair

App Frappe pour ERPNext v15 de gestion des réparations de matériel informatique (équipements, demandes de réparation, pièces utilisées).

Projet réalisé à deux étudiantes.

## Installation

Prérequis : un bench Frappe v15 avec ERPNext installé (Python 3.11, Node 18).

1. Depuis le dossier du bench : `bench get-app https://github.com/zinebs-dev/it-repair-erpnext.git --branch main`
2. Vérifier que `apps/it_repair` existe : `ls apps`
3. Installer l'app sur le site : `bench --site <site> install-app it_repair`
4. Migrer le site : `bench --site <site> migrate`

Vérification : `bench --site <site> list-apps` affiche `it_repair`.

## Convention Git

- Branche : `feature/<module>-<sujet>` (ex. `feature/m1-serie-unique`)
- Commit : `type(module): description` (ex. `feat(m1): refuser les n° de série en double`)
- Aucun push direct sur `main` : fusion uniquement par pull request relue et approuvée par l'autre étudiante.
- Après chaque `git pull` : migrer le site avec `bench --site <site> migrate`.

## Propriété des DocTypes

Chaque DocType a une seule propriétaire, qui seule le modifie. Frappe réécrit tout le JSON d'un DocType à chaque modification, ce qui provoque des conflits Git. Pour un changement sur le DocType de l'autre, ouvrir une issue ou lui demander.
## Licence

MIT (voir `license.txt`).
