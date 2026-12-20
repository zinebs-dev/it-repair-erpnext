
# Documentation des DocTypes — IT Repair

## 1. Présentation

L'application `it_repair` permet de gérer les équipements informatiques, les demandes de réparation, les pièces utilisées et l'historique des changements de statut.

Le projet est réalisé en binôme avec ERPNext / Frappe.

### Répartition du travail

| Étudiante | Modules | Responsabilités |
|---|---|---|
| Fatima Zohra Aalilouch (A) | M1, M3 | ITR Equipment, ITR Repair Part |
| Zineb Salihi (B) | M2, M4 | ITR Repair Request, ITR Repair Log |

Les DocTypes standards d'ERPNext, comme `Customer`, `Item` et les données de stock, seront réutilisés.

---

## 2. DocTypes du projet

| DocType | Module du projet | Type | Responsable |
|---|---|---|---|
| ITR Equipment | M1 | DocType standard | Fatima Zohra Aalilouch |
| ITR Repair Request | M2 | DocType standard | Zineb Salihi |
| ITR Repair Part | M3 | Child Table | Fatima Zohra Aalilouch |
| ITR Repair Log | M4 | Child Table | Zineb Salihi |

---

## 3. ITR Equipment

**Responsable : Fatima Zohra Aalilouch**

Ce DocType représente un équipement informatique appartenant à un client.

### Champs

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| equipment_name | Data | Oui | Désignation de l'équipement |
| equipment_type | Select | Oui | Type d'équipement |
| brand | Data | Non | Marque |
| model | Data | Non | Modèle |
| serial_no | Data | Non | Numéro de série unique |
| customer | Link | Oui | Client propriétaire |
| purchase_date | Date | Non | Date d'achat |
| condition | Select | Oui | État de l'équipement |
| is_blocked | Check | Non | Indique si l'équipement est bloqué |

### Options

**equipment_type**
- Portable
- Poste fixe
- Imprimante
- Réseau
- Autre

**condition**
- Neuf
- Bon
- Usé
- Défectueux

### Règles métier

- Le client est obligatoire.
- Le numéro de série doit être unique lorsqu'il est renseigné.
- Un équipement ayant des demandes de réparation ne peut pas être supprimé.
- Un équipement bloqué ne peut pas faire l'objet d'une nouvelle demande de réparation.

### Fonctionnalité

Un bouton **« Voir les réparations »** permet d'afficher les demandes de réparation liées à l'équipement.

---

## 4. ITR Repair Request

**Responsable : Zineb Salihi**

Ce DocType représente une demande de réparation concernant un équipement.

### Champs

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| equipment | Link | Oui | Équipement concerné |
| customer | Link | Oui | Client, copié depuis l'équipement |
| request_date | Date | Oui | Date de la demande |
| reported_issue | Text | Oui | Problème signalé |
| priority | Select | Oui | Priorité de la demande |
| status | Select | Oui | Statut de la réparation |
| diagnosis | Text | Selon statut | Diagnostic technique |
| technician | Link | Non | Technicien responsable |
| closing_date | Date | Non | Date de clôture |
| total_parts_cost | Currency | Non | Coût total des pièces |
| parts | Table | Non | Pièces utilisées |
| status_log | Table | Non | Historique des changements de statut |

### Options

**priority**
- Basse
- Normale
- Haute
- Urgente

**status**
- Nouvelle
- Diagnostiquée
- En réparation
- Attente pièces
- Terminée
- Clôturée
- Annulée

### Transitions de statut

Les transitions sont contrôlées dans le contrôleur Python (`TRANSITIONS`), qui est la source de vérité.

| Depuis | Vers autorisés |
|---|---|
| Nouvelle | Diagnostiquée, Annulée |
| Diagnostiquée | En réparation, Annulée |
| En réparation | Attente pièces, Terminée, Annulée |
| Attente pièces | En réparation, Annulée |
| Terminée | En réparation (réouverture), Clôturée |
| Clôturée | aucun (état final) |
| Annulée | aucun (état final) |

Une réparation terminée ne peut pas être annulée. La clôture n'est possible que depuis « Terminée » et renseigne la date de clôture.

### Règles métier

- L'équipement est obligatoire.
- Un équipement bloqué ne peut pas être associé à une nouvelle demande.
- Le client est automatiquement copié depuis l'équipement et reste en lecture seule.
- La date de demande est initialisée à la date du jour.
- Le problème signalé est obligatoire.
- Le diagnostic est obligatoire pour passer au statut « Diagnostiquée ».
- Le statut est en lecture seule et doit être modifié via les actions autorisées.
- La date de clôture est renseignée automatiquement lors de la clôture.
- Le coût total des pièces est calculé automatiquement.
- Une demande clôturée ou annulée est verrouillée.
- Une demande ne peut être supprimée que si son statut est « Nouvelle » ou « Annulée ».

---

## 5. ITR Repair Part

**Responsable : Fatima Zohra Aalilouch**

Cette Child Table représente les pièces utilisées dans une demande de réparation.

### Champs

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| item | Link | Oui | Article ERPNext |
| item_name | Data | Non | Nom de l'article |
| qty | Float | Oui | Quantité utilisée |
| unit_cost | Currency | Oui | Coût unitaire |
| amount | Currency | Non | Montant total |

### Règles métier

- L'article doit être un `Item` existant.
- Le nom de l'article est copié automatiquement depuis l'article sélectionné.
- Le coût unitaire est initialisé depuis l'article, mais reste modifiable.
- La quantité doit être strictement supérieure à zéro.
- La quantité ne peut pas dépasser le stock disponible.
- Un article désactivé ne peut pas être utilisé.
- Le montant est calculé automatiquement : `qty × unit_cost`.
- L'ajout ou la modification de pièces est interdit si la demande est clôturée ou annulée.

---

## 6. ITR Repair Log

**Responsable : Zineb Salihi**

Cette Child Table conserve l'historique des changements de statut d'une demande de réparation.

### Champs

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| datetime | Datetime | Oui | Date et heure du changement |
| user | Link | Oui | Utilisateur ayant effectué le changement |
| old_status | Data | Non | Ancien statut |
| new_status | Data | Oui | Nouveau statut |
| comment | Small Text | Non | Commentaire |

### Règles métier

- Une ligne est ajoutée automatiquement à chaque changement de statut.
- La date et l'heure sont renseignées automatiquement.
- L'utilisateur est renseigné automatiquement.
- L'historique est en lecture seule pour les utilisateurs.
- Les lignes de l'historique ne doivent pas être modifiées manuellement.

---

## 7. Relations entre les DocTypes

### Relations principales

- **Customer → ITR Equipment** : un client peut posséder plusieurs équipements. Chaque équipement est lié à un client via le champ `customer`.
- **ITR Equipment → ITR Repair Request** : un équipement peut avoir plusieurs demandes de réparation. Chaque demande est liée à un équipement via le champ `equipment`.
- **ITR Repair Request → ITR Repair Part** : une demande peut contenir plusieurs pièces utilisées via le champ Table `parts`.
- **ITR Repair Request → ITR Repair Log** : une demande possède plusieurs entrées d'historique via le champ Table `status_log`.
- **Item → ITR Repair Part** : chaque pièce utilisée référence un article ERPNext via le champ `item`.

### Schéma simplifié

```text
Customer
   |
   | 1:N
   v
ITR Equipment
   |
   | 1:N
   v
ITR Repair Request
   |
   |----------------------|
   |                      |
   v                      v
ITR Repair Part      ITR Repair Log
   |
   | N:1
   v
Item (ERPNext)
```

Les Child Tables `ITR Repair Part` et `ITR Repair Log` sont rattachées à leur DocType parent par le mécanisme standard de Frappe. Il n'est pas nécessaire d'ajouter un champ Link vers le parent dans ces Child Tables.

---

## 8. Machine à états de la demande de réparation

Les changements de statut sont contrôlés dans le contrôleur Python de `ITR Repair Request`.

| Statut actuel | Statuts autorisés |
|---|---|
| Nouvelle | Diagnostiquée, Annulée |
| Diagnostiquée | En réparation, Annulée |
| En réparation | Attente pièces, Terminée, Annulée |
| Attente pièces | En réparation, Annulée |
| Terminée | En réparation, Clôturée |
| Clôturée | Aucun |
| Annulée | Aucun |

### Règles de transition

- Une demande ne peut pas passer directement de « Nouvelle » à « Clôturée ».
- Le diagnostic est obligatoire pour passer à « Diagnostiquée ».
- Une demande ne peut être clôturée que depuis « Terminée ».
- Une demande « Terminée » peut être remise « En réparation » si une intervention supplémentaire est nécessaire.
- Les statuts « Clôturée » et « Annulée » sont terminaux.
- Chaque changement de statut doit générer une entrée dans `ITR Repair Log`.

---

## 9. Dépendances et ordre de développement

### Étape 1 — Fatima Zohra Aalilouch (A)

Développer :
1. `ITR Equipment`
2. `ITR Repair Part`

Ces DocTypes utilisent les DocTypes standards `Customer` et `Item`.

### Étape 2 — Zineb Salihi (B)

Développer :
1. `ITR Repair Log`
2. `ITR Repair Request`

`ITR Repair Request` dépend de `ITR Equipment`, `ITR Repair Part` et `ITR Repair Log`.

### Ordre de migration

Les DocTypes doivent être disponibles avant la migration de la demande de réparation :

1. ITR Equipment
2. ITR Repair Part
3. ITR Repair Log
4. ITR Repair Request

---

## 10. Tests à prévoir

Les tests doivent couvrir notamment :

- Création d'un équipement avec un client valide.
- Refus d'un numéro de série dupliqué.
- Refus d'une nouvelle réparation pour un équipement bloqué.
- Création d'une demande de réparation valide.
- Refus des transitions de statut non autorisées.
- Obligation du diagnostic pour passer à « Diagnostiquée ».
- Calcul du montant des pièces.
- Validation de la quantité selon le stock disponible.
- Verrouillage d'une demande clôturée ou annulée.
- Création automatique des lignes d'historique.
- Vérification de l'historique complet d'un parcours de réparation.

---

## 11. Convention de nommage

| Élément | Convention |
|---|---|
| Équipement | `EQ-.#####` |
| Demande de réparation | `REP-.#####` |

Les noms techniques des DocTypes et des champs doivent rester en anglais et utiliser le format `snake_case` pour les champs.

---

## 12. Rôles et permissions

Deux rôles propres au projet sont créés par l'application (fixtures `it_repair/fixtures/role.json`) et recréés à l'installation sur un site vierge :

- **ITR Technicien** : réalise les réparations (équipements et demandes), sans pouvoir supprimer.
- **ITR Responsable** : gère l'ensemble, y compris la suppression.

Un utilisateur sans rôle ITR n'a accès à aucune donnée ITR. Le rôle `System Manager` conserve tous les droits.

### Matrice des droits

| DocType | Droit | ITR Technicien | ITR Responsable |
|---|---|:-:|:-:|
| ITR Equipment | Lecture | Oui | Oui |
| ITR Equipment | Écriture | Oui | Oui |
| ITR Equipment | Création | Oui | Oui |
| ITR Equipment | Suppression | Non | Oui |
| ITR Repair Request | Lecture | Oui | Oui |
| ITR Repair Request | Écriture | Oui | Oui |
| ITR Repair Request | Création | Oui | Oui |
| ITR Repair Request | Suppression | Non | Oui |

Autres droits : le technicien peut imprimer et obtenir des rapports ; le responsable peut en plus envoyer par e-mail et partager (et exporter, pour les équipements).

`ITR Repair Part` et `ITR Repair Log` sont des tables enfants : leurs droits sont ceux de la demande de réparation qui les contient, il n'y a donc pas de permission propre à définir sur ces deux DocTypes.

La suppression d'une demande reste de plus limitée par les règles métier (statut « Nouvelle » ou « Annulée »), et celle d'un équipement est refusée s'il a des réparations.
