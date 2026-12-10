# Guide utilisateur

## Premier lancement

1. Ouvrir ProjectFlow Automator.
2. Choisir les chemins :
   - racine projets,
   - dossier de reference,
   - repertoire chantier Excel.
3. Valider l'assistant.

Si le repertoire chantier est dans OneDrive, ProjectFlow se connecte directement au fichier
cloud lors de la premiere lecture ou ecriture. Le navigateur Microsoft peut s'ouvrir une seule
fois pour confirmer le compte. Ensuite la connexion est reutilisee automatiquement.

## Installation

Sous Windows, utiliser `ProjectFlowAutomatorSetup.exe`. L'installation se fait dans le profil
utilisateur et ne demande normalement pas de droits administrateur.

Sous macOS, ouvrir le DMG, puis glisser `ProjectFlow Automator.app` dans `Applications`.

## Mises a jour

Le menu `ProjectFlow` -> `Rechercher une mise a jour` verifie la derniere release disponible.

Si une mise a jour est disponible :

- Windows telecharge l'installateur, verifie son empreinte SHA256, puis relance
  l'installation.
- macOS telecharge le DMG, verifie son empreinte SHA256, puis ouvre l'image disque.

Si la verification SHA256 echoue, ProjectFlow annule la mise a jour.

## Utilisation en arriere-plan

ProjectFlow reste disponible dans la zone de notification Windows ou dans la barre des menus
macOS quand le systeme le permet.

Depuis cette icone, le menu permet de :

- afficher la fenetre principale,
- ouvrir le repertoire chantier,
- rechercher une mise a jour,
- quitter ProjectFlow.

Fermer la fenetre principale masque ProjectFlow au lieu de quitter l'application. Pour quitter
completement, utiliser `Quitter ProjectFlow` dans le menu de l'icone.

Si ProjectFlow est deja lance, cliquer de nouveau sur l'application n'ouvre pas une deuxieme
instance : la fenetre existante revient au premier plan.

Un clic simple ou un double-clic sur l'icone affiche la fenetre principale.

## Configurer Outlook local

Dans `Parametres`, section `Outlook` :

1. Cliquer sur `Detecter` pour lister les comptes et fichiers de donnees du profil Outlook local.
2. Selectionner le compte ou magasin qui recevra l'arborescence.
3. Choisir l'emplacement :
   - `Racine du compte` pour creer `2026 > 2026-xxxx` au premier niveau du compte.
   - `Boite de reception` pour creer `2026 > 2026-xxxx` dans la boite de reception.
4. Cliquer sur `Tester` pour verifier que ProjectFlow peut acceder au compte et a l'emplacement.
   Si le test reussit, l'option `Creer les dossiers Outlook` est activee automatiquement.

Sous Windows, ProjectFlow utilise Outlook classique installe localement. Le nouvel Outlook
Windows sans automation locale n'est pas supporte pour cette fonction.

Sous macOS, la meme section devient `Mail macOS` et pilote l'application native Mail. Au premier
test ou a la premiere creation, macOS peut demander l'autorisation de controler Mail.

## Configurer Microsoft Planner

Dans `Parametres`, section `Microsoft Planner` :

1. Cliquer sur `Detecter` pour lister les plans accessibles au compte Microsoft connecte.
2. Selectionner le plan qui doit recevoir les taches ProjectFlow.
3. Cliquer sur `Detecter colonnes` et choisir la colonne cible.
4. Regler le nombre de jours d'echeance par defaut, puis cliquer sur `Tester`.

`Detecter` liste les plans du compte et ceux des groupes Microsoft 365 dont il est membre.
Si le plan n'apparait toujours pas, ouvrir le plan dans Planner (navigateur ou Teams), copier
l'adresse de la page, la coller dans le champ `Plan` puis cliquer sur `Detecter` : ProjectFlow
retrouve le plan a partir du lien et le selectionne.

Dans le formulaire de creation, les colonnes et membres Planner sont charges automatiquement
quand la case Planner est activee ou quand l'utilisateur ouvre la selection.

Lors de la creation d'un projet principal, ProjectFlow cree une tache nommee
`2026-4995 - Designation`. Si une tache existe deja pour ce numero dans le plan choisi,
ProjectFlow la reutilise, applique la colonne selectionnee dans le formulaire et ajoute les
membres choisis. L'echeance est desactivee par defaut pour chaque projet ; cocher `Echeance`
permet de renseigner le nombre de jours. Les sous-projets peuvent creer leur propre tache Planner
si la case Planner est activee dans le formulaire.

Si la selection des membres affiche uniquement des identifiants techniques ou refuse de charger
les noms, l'administrateur Microsoft doit autoriser `User.ReadBasic.All` pour ProjectFlow, puis
l'utilisateur doit se reconnecter a Microsoft depuis l'application.

Si le repertoire ne charge plus ou si Microsoft refuse la connexion, ouvrir `Parametres`,
cliquer sur `Se reconnecter au compte Microsoft` puis `OK`. La connexion enregistree sur le
poste est effacee et le navigateur s'ouvre pour choisir le compte. Pour aussi retrouver le
classeur partage, cliquer egalement sur `Reconnecter a OneDrive / SharePoint` avant `OK`.

Pendant une connexion, ProjectFlow affiche la fenetre `Connexion Microsoft`. Si la page ne
s'affiche pas dans le navigateur, cliquer sur `Ouvrir la page de connexion`, ou sur
`Copier le lien` puis le coller dans la barre d'adresse d'Edge ou de Chrome. La fenetre se
ferme d'elle-meme une fois la connexion terminee.

## Fichiers CAO (SolidWorks et AutoCAD)

Deux cases, sous le cadre Planner de la fenetre principale, ajoutent les fichiers CAO au
projet :

- `Ajouter arborescence SolidWorks` copie les fichiers SolidWorks modeles, les renomme avec le
  numero du projet, relie l'assemblage aux pieces du projet et renseigne les proprietes ;
- `Ajouter modèle AutoCAD` copie et renomme le plan DWG modele.

Les cases sont decochees au demarrage, apres `Reinitialiser` et apres chaque creation reussie :
leur etat n'est jamais memorise. Une case grisee indique que son dossier modele n'est pas
configure ou est introuvable ; l'infobulle en donne la raison.

Les cases fonctionnent aussi pour les sous-projets (`2026-5233-2-ENS-100.SLDASM`, place dans le
sous-dossier `2026-5233-2` s'il existe) et avec `Mettre a jour` ou une nouvelle creation sur un
projet existant : seuls les fichiers manquants sont ajoutes, aucun fichier existant n'est
jamais ecrase. Le journal liste les fichiers crees, ignores (deja presents) ou en erreur. Un
echec CAO n'annule pas la creation du projet.

### Preparer les modeles

Dans `Parametres`, section `Modèles CAO` :

- `Dossier modele SolidWorks` : dossier distinct du dossier de reference (sinon les modeles
  seraient copies a chaque creation), par exemple
  `C:\Users\Lionel\OneDrive - Balz Metal Sa\Entreprise\00-Bibliothèque CAO\10-Modèles et documents\11-Racine Solidworks` ;
- `Dossier modele AutoCAD`, par exemple `...\10-Modèles et documents\12-Racine AutoCAD` ;
- `Sous-dossier dans le projet` : `Plans\Plan d'exécution` par defaut ; vide pour la racine du
  projet. Un dossier existant est reutilise meme si les accents ou la casse different ;
- `Cle Document Manager` : voir ci-dessous ;
- `Proprietes` : noms exacts, accents compris, des proprietes SolidWorks renseignees.

Les noms des fichiers modeles contiennent le marqueur `20XX-XXXX` (sans accolades), remplace a la
copie par le numero du projet, y compris dans les noms de sous-dossiers :

```text
20XX-XXXX-ENS-100.SLDASM   assemblage general (contient ENV-100, PRT-100, PRT-200)
20XX-XXXX-ENV-100.SLDPRT   environnement
20XX-XXXX-PRT-100.SLDPRT
20XX-XXXX-PRT-200.SLDPRT
20XX-XXXX-ENS-100.dwg      dossier AutoCAD ; le cartouche utilise le champ « nom de fichier »
```

Seuls les fichiers dont le nom contient le marqueur sont copies. Les fichiers temporaires
(`~$*`, `*.bak`, `*.dwl`, `*.dwl2`) sont ignores. Les copies sont rendues modifiables (attribut
lecture seule retire).

Proprietes personnalisees ecrites dans les copies (au niveau fichier, sauf la Description) :

| Propriete | Valeur |
|---|---|
| toutes | le marqueur `20XX-XXXX` est remplace par le numero (les modeles contiennent `Projet = 20XX-XXXX`) |
| `Projet` | le numero du projet si la propriete est vide |
| `Client` | la societe du formulaire |
| `Auteur` | les initiales utilisateur des parametres |
| `Description` | la designation, seulement pour `ENS-100`, dans les proprietes de chaque configuration (pas au niveau fichier) |
| `Révision` | `A` si vide |
| `Fournisseur` et les autres | valeur du modele conservee |

### Garder les modeles disponibles hors connexion

Les dossiers modeles sont sur OneDrive : dans l'Explorateur, clic droit sur chaque dossier
modele -> `Toujours conserver sur cet appareil`. Un fichier present seulement en ligne peut
faire echouer la copie ; ProjectFlow l'indique alors dans le journal.

### Cle SolidWorks Document Manager

ProjectFlow copie les fichiers SolidWorks et renseigne leurs proprietes avec SolidWorks Document
Manager, sans lancer SolidWorks. Seul le remplacement des references de l'assemblage passe par
SolidWorks (voir plus bas). Document Manager s'installe avec `swdocmgr.exe`, telecharge avec la cle (le kit
`apisdk.exe` n'est pas necessaire). Il faut aussi une cle de licence Document Manager :

1. Se connecter au portail client SOLIDWORKS (`customerportal.solidworks.com`) avec un compte
   rattache a une licence sous abonnement.
2. Demander une cle `Document Manager API` (menu API Support / Document Manager Key Request).
3. Coller la cle recue dans `Parametres` -> `Modèles CAO` -> `Cle Document Manager`, puis `OK`.

Le bouton `Tester`, a cote de la cle, verifie en arriere-plan, sans creer de projet :

1. que Document Manager est installe et que la cle ouvre l'assemblage modele ;
2. que les references de cet assemblage sont lisibles (le message indique le nombre lu par
   chaque source : `liste` et `composants`) ;
3. qu'une copie complete fonctionne : les modeles sont copies dans un dossier temporaire sous
   le numero `2099-9999`, l'assemblage est relie aux pieces copiees puis verifie dans une
   nouvelle session Document Manager, et le dossier temporaire est efface. Les modeles ne sont
   ouverts qu'en lecture. En cas d'echec, la copie d'essai est conservee dans
   `%TEMP%\ProjectFlow-essai-CAO` : l'ouvrir dans SolidWorks puis `Fichier > Chercher les
   references`, sans enregistrer, montre ou pointent vraiment ses references.

Si le test reussit, la creation d'un projet avec `Ajouter arborescence SolidWorks` fonctionnera.
En cas d'echec, le message donne la cause :

- `SwDocumentMgr.dll est introuvable` : Document Manager n'est pas installe sur ce poste ;
  installer SOLIDWORKS ou le SOLIDWORKS Document Manager fourni avec la cle ;
- `present mais n'est pas inscrit` : la DLL existe mais Windows ne la connait pas ; la commande
  `regsvr32` affichee doit etre lancee par un administrateur ;
- `inscrit en 32 bits seulement` : installer la version 64 bits de Document Manager ;
- `cle de licence ... refusee` ou `invalide` : recoller la cle complete, les deux parties
  `swdocmgr_general` et `swdocmgr_previews` separees par la virgule, sans espace.

La cle est rangee dans le gestionnaire d'identifiants du systeme, jamais dans le fichier de
configuration ni dans les journaux. Laisser le champ vide conserve la cle ; `Effacer la cle` la
supprime.

Sans Document Manager (logiciel absent, cle manquante ou invalide, ou macOS), l'option
SolidWorks ne copie pas les assemblages ni les mises en plan, pour ne jamais laisser un
assemblage relie aux modeles ; elle copie les pieces sans renseigner les proprietes et affiche un
avertissement. L'option AutoCAD fonctionne partout.

### References de l'assemblage

L'assemblage modele pointe vers les pieces modeles. Apres la copie, ProjectFlow lit ces
references avec Document Manager, puis les remplace par les fichiers renommes du projet avec
SolidWorks (`ReplaceReferencedDocument`, le remplacement a fichier ferme de SOLIDWORKS Explorer :
l'assemblage n'est pas ouvert a l'ecran). Document Manager seul ne sait pas modifier les
composants d'un assemblage SolidWorks 2026. Si SolidWorks est deja ouvert, sa session est
utilisee ; sinon il est demarre et laisse ouvert (une connexion 3DEXPERIENCE peut etre demandee).
ProjectFlow demande ensuite a SolidWorks les references de la copie, comme `Chercher les
references`, pour verifier qu'aucune ne pointe encore vers les modeles. Si une reference pointe encore vers le dossier modele, la copie de l'assemblage est
supprimee et une erreur explicite est affichee : les modeles ne peuvent pas etre modifies par
erreur depuis un projet. Les references enregistrees sur un autre poste (autre chemin
OneDrive) sont reconnues par le nom du fichier.

Les copies conservent les identifiants internes SolidWorks des modeles, comme avec `Pack and Go`.
SolidWorks accepte donc sans avertissement l'assemblage relie aux pieces copiees. En contrepartie,
tous les projets partagent ces identifiants : remplacer un composant par la piece du meme modele
d'un autre projet ne declenchera pas d'alerte, et les modeles ne doivent pas etre recrees de zero
(un nouveau fichier aurait un autre identifiant et SolidWorks signalerait une reference qui ne
correspond pas dans les assemblages existants).

## Creer un projet

1. Saisir l'annee et l'ID projet, par exemple `2026` et `4995`.
2. Renseigner la designation et les informations client disponibles.
3. Activer Outlook dans les parametres si l'arborescence mail doit etre creee.
4. Configurer Planner dans les parametres si une tache peut etre creee.
5. Dans le formulaire, cocher `Creer une tache Planner`, choisir la colonne, les membres et
   l'echeance si necessaire.
6. Cocher si besoin `Ajouter arborescence SolidWorks` et `Ajouter modèle AutoCAD`.
7. Cliquer sur `Creer`.

ProjectFlow cree le dossier projet, copie le dossier de reference sans ecraser, remplit la
fiche client, inscrit la date d'atelier en `E2` sans modifier `B9`, et met a jour le repertoire chantier. Si ce
repertoire est dans OneDrive, l'ecriture se fait directement dans le classeur cloud partage et
non dans la copie locale synchronisee.
Apres une creation reussie, ProjectFlow ouvre le dossier projet et affiche une confirmation.

Si le dossier projet existe deja, `Creer` peut etre relance pour reappliquer Outlook et
l'epinglage Explorer, ainsi que la tache Planner si activee, sans toucher aux informations
existantes. Si les informations du
formulaire different de la fiche existante, ProjectFlow demande confirmation avant de
mettre a jour la fiche et le repertoire.

Le bouton `Reinitialiser` vide uniquement les champs du formulaire pour passer a un autre
projet. Il ne modifie aucun dossier, aucune fiche, aucun repertoire et aucune configuration.

Le bouton `Ouvrir dossier` ouvre le dossier projet courant dans l'explorateur Windows ou le
Finder macOS. Pour un sous-projet, il ouvre le dossier parent du projet.

## Repertoire chantier

L'onglet `Repertoire chantier` affiche une vue de travail du classeur Excel partage. A l'ouverture
de l'onglet, ProjectFlow charge l'annee selectionnee et place la vue quelques lignes avant la
prochaine ligne disponible. Le tableau reste ensuite defilable vers les lignes precedentes et la
recherche filtre par numero, client, contact ou designation.

Les colonnes `A:E` sont les seules colonnes ProjectFlow affichees et modifiables. Selectionner une
ligne, modifier la date, le client, le contact ou la designation, puis cliquer sur `Enregistrer la
ligne`. ProjectFlow relit la ligne avant d'ecrire : si elle a change dans le classeur partage,
l'enregistrement est refuse et il faut cliquer sur `Actualiser` avant de recommencer. Les colonnes
comptables `F:L` ne sont jamais copiees ni reecrites par cet onglet.

Les cellules modifiees sont surlignees en vert pale tant qu'elles ne sont pas appliquees. Si la
valeur revient a son contenu initial, la surbrillance disparait. Elle est aussi retiree apres un
enregistrement reussi ou une mise a jour complete du projet.

Le bouton `Nouveau projet` bascule vers le formulaire principal avec l'annee selectionnee afin de
creer un projet selon le flux habituel.

Le bouton `Mettre à jour le projet` agit sur la ligne sélectionnée après confirmation. Il reprend
la désignation, le client et le contact du tableau, relit la fiche pour conserver la localisation
et la personne responsable, puis réapplique la fiche, le répertoire et les intégrations activées
dans les paramètres. Outlook, Planner et l'épinglage restent idempotents : les éléments existants
sont réutilisés ou ajustés, sans doublon. La copie du dossier de référence n'est pas relancée.

Un clic droit sur une ligne la sélectionne et ouvre un menu :

| Ligne | Actions |
| --- | --- |
| Projet | `Charger le projet`, `Ouvrir le dossier`, `Ouvrir la fiche`, `Imprimer la fiche…`, `Préparer la sortie`, `Créer sous-projet`, `Dupliquer`, `Mettre à jour le projet`, `Supprimer avec éléments liés…` |
| Numéro libre | `Créer un projet avec ce numéro` : le formulaire s'ouvre sur ce numéro, y compris un numéro libéré plus haut dans la liste |
| Toutes | `Modifier` la cellule cliquée, `Enregistrer la ligne` si elle est modifiée, `Copier le numéro`, la cellule ou `la ligne` entière (une valeur par cellule une fois collée dans Excel) |

## Sortie dossier

L'onglet `Sortie dossier` prepare un dossier de documents a transmettre ou imprimer sans modifier
les fichiers du projet.

1. Saisir l'annee et le numero du projet, puis cliquer sur `Charger`.
2. Choisir la fiche dossier Excel. La premiere fiche est selectionnee automatiquement, mais
   toutes les fiches trouvees a la racine et dans le sous-dossier numerote restent disponibles.
3. Choisir, si necessaire, le PDF de prise de cote initiale.
4. Cliquer sur `Parcourir` dans le groupe `Photos`. Le dialogue s'ouvre directement dans le
   sous-dossier `photos`; selectionner une ou plusieurs images. Seules les images ajoutees sont
   reprises dans la sortie. Cliquer sur une image pour afficher son apercu simple.
5. Cliquer sur `Parcourir` dans le groupe `Plans d'execution`. Le dialogue s'ouvre directement
   dans `Plans/Plan d'exécution` (le dossier existant est trouve meme si les accents ou la
   casse different) ; selectionner les PDF a copier.
6. Cliquer sur `Creer dossier de sortie`.

ProjectFlow cree un dossier horodate sous `Sorties dossier`, avec les sous-dossiers `01 - Fiche
dossier`, `02 - Prise de cote`, `03 - Photos` et `04 - Plans`. Chaque document selectionne y est
copie individuellement. Les fichiers sources ne sont ni renommes, ni modifies, ni ecrases.
Une confirmation propose ensuite d'ouvrir le dossier de sortie.

## Planning

L'onglet `Planning` remplace le tableau magnétique de l'atelier : une ligne par employé ou
sous-traitant, le temps à l'horizontale, des barres que l'on pose, étire et déplace. Tous les
postes qui l'affichent voient les changements des autres en quelques secondes.

### Premier réglage

1. `Paramètres > Planning` : choisir `Je suis…` dans la liste des membres du plan Planner (ou
   saisir initiales et nom), puis vérifier le nom du poste. Ces initiales et ce nom de poste
   signent chaque modification (« JD · BUREAU-2 »), car le compte Microsoft est partagé.
2. `Stockage` : voir [Stockage du planning](#stockage-du-planning). Le choix recommandé est
   `OneDrive (partagé, recommandé)`.
3. `Équipe du planning…` : ajouter les personnes et les sous-traitants, leur équipe, leurs
   initiales, leur canton (GE ou VD, pour les jours fériés) et leurs jours d'absence réguliers
   (par exemple l'école professionnelle le mercredi). La page `Calendrier` gère les fermetures
   d'entreprise et le canton par défaut.

Horaires : lundi à jeudi 06:30–12:00 et 13:00–16:30, vendredi 06:30–12:00 (41 h 30). Le samedi
et le dimanche ne sont jamais affichés ; le vendredi après-midi et les jours fériés sont
hachurés. La pause de midi reste visible sans hachures et n'est jamais comptée.

Une tâche qui doit se faire en dehors de ces horaires (entre 12:00 et 13:00, le vendredi
après-midi) se règle dans `Détail` avec le bouton `Hors horaires standard` : elle n'est alors
plus retenue par les horaires, se place et s'étire sur ces plages, et ces heures comptent dans
sa durée (une journée entière vaut 10 h). Le week-end, les jours fériés et les fermetures
restent exclus ; avant 06:30 et après 16:30, c'est le `Travail de nuit`. Relâché, le bouton
remet la tâche sur les horaires standard en gardant sa durée.

### Alertes et notifications

Dans `Détail`, sous `Hors horaires standard`, `Alerte notification` règle quand une tâche
prévient. `+ Alerte` propose `Au début de la tâche`, `5 min`, `15 min`, `30 min`, `1 h`, `2 h`
ou `1 j avant`, et `À un moment précis…` qui déroule les rouleaux d'un jour et d'une heure.
Une tâche porte jusqu'à 6 alertes ; un clic sur une alerte la retire. Une alerte « avant »
suit la tâche quand on la déplace ; une alerte à un moment précis reste où elle a été mise.

À l'heure dite, l'alerte s'affiche en bas de l'onglet Planning avec `Ouvrir`, et dans le
centre de notifications de Windows ou de macOS (ProjectFlow doit être lancé, fenêtre ouverte
ou réduit dans la zone de notification). La cloche de la barre d'outils compte les alertes
non lues ; elle ouvre l'historique du poste, groupé par jour, où chaque alerte se rouvre
(`Ouvrir`), se reporte (`Reporter` : 10 min, 30 min, 1 h, demain matin) ou se retire.

Un poste sonne pour les tâches de la personne indiquée dans `Paramètres > Planning`
(initiales). Une tâche sans personne sonne chez celui qui l'a créée ; un poste sans initiales
sonne pour toutes. Les tâches terminées ne sonnent pas. Les alertes échues pendant que
ProjectFlow était fermé sont annoncées au démarrage, marquées `manquée`.

`Paramètres > Notifications` règle les alertes du poste, sans rien changer chez les autres :

- `Activer les alertes sur ce poste`, et `Prévenir pour` : `Mes tâches` ou `Toutes les tâches`.
- `Afficher aussi dans le centre de notifications` du système, et `Signal sonore`.
- `Heures de silence` : une plage horaire (18:00 à 06:00 par défaut) et le week-end. Une alerte
  échue pendant le silence ne s'affiche pas ; elle attend dans l'historique de la cloche.
- `Résumés` : `Ma journée` annonce les tâches du jour à l'heure choisie, `À venir` celles du
  prochain jour travaillé. Un clic sur un résumé amène le planning sur ce jour.
- `Alerte des nouvelles tâches` : une alerte par type de tâche, donnée d'office aux tâches
  créées sur ce poste (saisie rapide, saisie dans une cellule, import d'un rendez-vous).
- `Lancer ProjectFlow à l'ouverture de session` : l'application démarre réduite dans la zone
  de notification, pour que les alertes sonnent sans l'ouvrir.

### Stockage du planning

`Paramètres > Planning > Stockage du planning` propose deux choix :

- `OneDrive (partagé, recommandé)` : le planning est enregistré dans un dossier du OneDrive
  du compte Microsoft connecté, `ProjectFlow Planning` à la racine par défaut (créé au
  premier usage ; le nom se change dans le champ `Dossier OneDrive`). Tous les postes
  connectés au même compte Microsoft voient ce planning. Aucune autorisation supplémentaire :
  c'est la même connexion que le répertoire chantier. Chaque élément du planning est un
  petit fichier `.json` de ce dossier ; ne pas les modifier ni les déplacer à la main. Les
  autres fichiers éventuellement posés dans le dossier sont ignorés.
- `SharePoint (autorisation administrateur requise)` : liste SharePoint ; demande
  l'autorisation Microsoft `Sites.ReadWrite.All` accordée par un administrateur. Tant qu'elle
  manque, le planning reste lisible en consultation seule et l'indicateur de la barre
  d'outils l'explique.

Un poste qui avait encore un ancien planning local (avant OneDrive) affiche le bouton `Copier
le planning local vers OneDrive…` : le cliquer, confirmer, puis `Enregistrer`. La copie ajoute au dossier OneDrive les
tâches, personnes, absences et réglages du planning local qu'il ne contient pas encore ; rien
n'y est remplacé, on peut donc la relancer sans risque (par exemple depuis un deuxième poste
qui avait aussi un planning local). Le planning local reste sur le poste.

Si la connexion Microsoft a expiré, l'indicateur affiche « Reconnexion requise » : cliquer
`Se connecter à Microsoft` en haut de la fenêtre. Sans réseau, le planning reste lisible en
consultation seule et se synchronise de nouveau dès le retour du réseau.

### Vues et navigation

- `Jour`, `Semaine` (par défaut) et `Mois`, ou `Ctrl+1`, `Ctrl+2`, `Ctrl+3`. Un clic sur l'un
  de ces boutons, même celui de la vue affichée, recadre la vue : colonnes à 100 % et période
  calée sur son bord gauche.
- Le temps défile librement, d'une période à la suivante : molette horizontale, pavé tactile,
  `Maj` + molette, glisser la ligne des jours (ou la grille avec le bouton du milieu). Rien ne
  résiste ni ne s'aimante en bout de période : le planning reste là où on le lâche. Le titre
  nomme la période au milieu de l'écran. La ligne des jours (des heures en vue Jour) reste en
  haut et défile avec la grille.
- `Ctrl` + molette zoome les colonnes de la vue (gardé par vue) autour du curseur.
- `‹` `›` ou `PgPréc` / `PgSuiv` changent de période ; `Aujourd'hui` ou `Ctrl+T` y revient ; un
  clic sur le libellé de la période ouvre un calendrier avec les numéros de semaine. Ils
  ramènent toujours au début de la période choisie : une période voisine glisse en place, une
  période lointaine s'affiche directement.
- Un mini calendrier en bas du panneau de droite, sous `À planifier`, entoure aujourd'hui et
  surligne la période affichée, qu'il suit pendant le défilement. Un clic sur un jour (ou un
  numéro de semaine) y amène le planning ; les flèches et la molette feuillettent les mois, un
  clic sur le titre revient au mois affiché.
- Les barres s'aimantent à la demi-heure en vue Jour et Semaine. En vue Mois, un déplacement
  s'aimante à la demi-journée, mais la durée se règle à la demi-heure dans toutes les vues
  (bord de la barre étiré à la souris, ou `Maj+←/→`).
- Hauteur des lignes : la densité (`Compacte`, `Normale`, `Large`, menu `≡` de la barre)
  s'applique aux trois vues ; les boutons `Lignes − / +` (ou `Ctrl` + molette sur les noms)
  ajustent ensuite la vue affichée seule. Le texte des barres grossit avec les lignes
  jusqu'à `Large` ; au-delà, une barre plus haute montre plus de lignes : le titre passe à
  la ligne au lieu d'être coupé, puis viennent la désignation du projet, les horaires,
  l'équipe et les notes, selon la place.
- `Couleur : Type | Dossier`, la densité et le filtre (dossier, client, initiales) sont gardés
  par poste. `F1` affiche tous les raccourcis.

### Créer une tâche

- **Saisie rapide** (`Ctrl+K`) : taper la tâche comme on la dirait, par exemple
  `2026-121 montage marquise jeu-ven LBI YCH` ou `124 débit portail 1,5j KDU lun`. Les
  pastilles sous le champ montrent ce qui a été compris et où la tâche ira.
  - Avec un jour et des initiales : la tâche va dans le planning.
  - Avec un jour sans personne : ligne `Non affecté`.
  - Sans jour : carte dans `À planifier`.
  - `/vac LBI 26.10-30.10`, `/ecole`, `/formation`… : une absence.
  - Durées : `2j` = deux jours ouvrés (« jeu 2j » finit vendredi à 12:00), `½j`, `4h`, `1h30`.
    Heures : `7h30-11h`, `à 10h`. Provisoire : `?`. Urgent : `!`.
  - `Maj+Entrée` crée la tâche et garde le dossier pour la suivante.
- **Sur la grille** : double-cliquer une case vide, ou glisser dans le vide sur une ou
  plusieurs lignes, puis taper le dossier et le titre ; la personne et les dates viennent de
  la case.
- **Depuis `À planifier`** : glisser une carte sur la ligne d'une personne.
- Chaque `Sortie dossier` réussie ajoute une carte « Fabrication – désignation » dans
  `À planifier` (désactivable dans `Équipe du planning > Calendrier`).

### Modifier

| Geste | Effet |
|---|---|
| Glisser une barre | Change les dates, et la personne si on la pose sur une autre ligne |
| Glisser un bord | Change le début ou la fin |
| `Maj` + glisser sur une autre ligne | Ajoute cette personne à la même tâche |
| `Ctrl` + glisser | Copie indépendante |
| Glisser une barre sur `À planifier` | La renvoie sans dates |
| Clic droit > `Renvoyer à planifier` | Idem, sans glisser |
| `←` `→` / `Maj+←` `→` | Décale / allonge ou raccourcit |
| `↑` `↓` | Réaffecte à la personne du dessus ou du dessous |
| `Suppr` | Retire la personne de cette barre ; la dernière supprime la tâche (toast « Annuler ») |
| `Maj+Suppr` | Supprime la tâche pour toutes ses personnes (toast « Annuler ») |
| `Ctrl+Z` / `Ctrl+Y` | Annule / rétablit ses propres actions, sans limite |
| Clic droit | Statut, type, affecter, détacher, dossier, fiche, répertoire… |

Une tâche partagée par plusieurs personnes porte le badge `×N`. Le statut se lit à la forme :
provisoire hachuré, confirmé plein, terminé estompé.

### Types de tâche

`Équipe du planning > Types de tâche` règle la liste partagée des types : nom, couleur des
barres, mots-clés de la saisie rapide (séparés par des virgules) et ordre. `Simplifier :
Atelier / Montage / Autre` remplace la liste détaillée par trois types et convertit les tâches
existantes (débit, soudure et finition en Atelier, montage et livraison en Montage, le reste en
Autre) ; `Ctrl+Z` annule. Supprimer un type encore utilisé demande quel type reprend ses tâches.
En saisie rapide, `/atelier` (la clé ou le nom du type) ou un mot-clé du titre choisit le type ;
sinon la tâche prend `Soudure / assemblage` s'il existe encore, ou le premier type de la liste. Le
clic droit `Type ▸ Configurer les types…` ouvre la même page.

### Travail de nuit

Pour un chantier de nuit (aéroport…), taper par exemple `118 aéroport KDU jeu 22h-5h`,
`mer 21:00-05:00` ou simplement `nuit` (21:00 à 05:00) : la tâche garde ses heures exactes et
sa durée réelle (« 🌙 nuit jeu 29.10 22:00 → ven 30.10 05:00 · 7 h »). Une nuit commence entre
18:00 et 06:00 du lundi au jeudi soir et finit à 06:30 au plus tard ; il n'y a pas de travail de
nuit le vendredi soir ni le week-end. Dans `Détail`, le bouton `Travail de nuit` bascule une
tâche (relâché, elle revient sur les horaires de jour). En vue semaine ou mois, une nuit occupe toute
la colonne de son soir, en barre sombre avec une lune et ses heures ; la vue jour passe sur
24 heures dès qu'une nuit touche le jour affiché. Autour de chaque nuit, la ligne de la personne
montre 8 h de « Repos » hachuré avant et après : une autre tâche posée dedans est signalée
« Repos de 8 h non respecté » (▲). Les heures de nuit comptent dans la charge de la personne.

### Absences

Les absences sont hachurées sur la ligne de la personne. Le survol affiche le motif, les dates
(« lun 26.10 → ven 30.10 », la demi-journée s'il y en a une), la note et qui l'a modifiée en
dernier. Double-cliquer l'absence ouvre `Absence` (personne, motif, du / au, journée, matin ou
après-midi, note) avec `Enregistrer` et `Supprimer` ; le clic droit propose aussi `Modifier
l'absence…` et `Supprimer l'absence` (toast « Annuler »). `Équipe du planning > Absences` liste
toutes les absences, à venir d'abord, filtrables par personne, avec `Afficher les passées`. Les
jours non disponibles chaque semaine (école professionnelle) se règlent sur la page `Personnes`
de l'équipe. Les jours (semaine) ou les semaines (mois) alternent un fond clair et un fond
légèrement teinté pour mieux se repérer, aussi à l'impression.

### Informations du dossier

Le survol d'une barre affiche le dossier : client, contact, désignation, sortie atelier, géré
par et les autres tâches du dossier. Le clic droit d'une barre ouvre le dossier, la fiche, la
ligne du répertoire, le formulaire de création ou la sortie dossier.

### Fenêtre `Détail`

Double-clic, `Entrée` ou clic droit > `Détail` sur une barre ou une carte. Le détail s'ouvre
dans sa propre fenêtre, qui reste au-dessus du planning sans le bloquer et suit la barre ou la
carte sélectionnée tant qu'elle est ouverte ; `Échap` ou `Fermer` la referment en enregistrant
la saisie en cours. On y trouve :

- **N° de projet** (`AAAA-XXXX`, vide pour une tâche interne ; `5231` seul complète le numéro)
  et le client du dossier.
- **Sous-désignation** : nom libre de la tâche. Vide, la désignation du projet (rappelée
  dessous) nomme la tâche partout.
- **Type**, **Début** / **Fin**, **Échéance**, **Urgent** et **Travail de nuit**. Un clic sur
  `Début`, `Fin` ou `Échéance` déplie des rouleaux (jour, heure, minutes à la demi-heure) :
  molette, glisser, clic sur une valeur ou flèches `↑` `↓` (`←` `→` changent de rouleau).
  `Entrée`, `Échap` ou un clic ailleurs les replient et enregistrent. Une fin avant le début
  s'affiche en rouge et n'est pas enregistrée.
- **Qui** : toute l'équipe par groupe, en initiales à cocher ; une personne absente sur la
  période est hachurée (motif au survol) mais reste sélectionnable.
- **Notes**, puis **Statut** tout en bas. Le pied garde `Renvoyer à planifier`, `Dupliquer` et
  `Supprimer`.

Il n'y a pas de bouton Enregistrer : chaque champ s'enregistre en quittant le champ.

### Importer des rendez-vous d'un autre calendrier

Des rendez-vous se glissent directement sur le planning pour en faire des tâches :

- **Outlook classique (Windows)** : sélectionner un ou plusieurs rendez-vous, tâches ou mails
  dans Outlook et les glisser sur le planning.
- **Fichier `.ics`** : glisser un fichier `.ics` depuis l'Explorateur ou le Finder (tout
  calendrier en exporte un : Outlook, Calendrier Apple, Google…).
- **Calendrier Apple (Mac)** : glisser l'événement sur le planning ; si le Mac ne le permet
  pas, le glisser d'abord sur le bureau (il devient un fichier `.ics`), puis ce fichier.

Déposé sur la ligne d'une personne, le rendez-vous y devient une tâche le jour du dépôt, à
son heure (au plus tôt au début de la journée de travail) et pour sa durée de travail ;
plusieurs rendez-vous gardent leurs jours d'écart. Un mail ou une tâche Outlook sans date
prend l'endroit du dépôt. Déposé dans « À planifier », il y attend sans date, avec sa durée
comme estimation.

Le numéro de dossier est cherché dans l'objet (« 2026-5154 - Pose porte », « 5154 Pose » si
le répertoire connaît ce dossier) ; le reste de l'objet devient le titre, le lieu et le texte
vont dans les notes. Tout l'import s'annule d'un coup (`Ctrl+Z` ou « Annuler »). Rien n'est
modifié ni supprimé dans Outlook.

### Calendrier Outlook et téléphones

Le planning peut être copié, en lecture seule, dans un calendrier Outlook (`Planning Balz
Métal` par défaut), que les téléphones suivent par un lien d'abonnement :

1. Sur un seul poste, allumé pendant la journée : `Paramètres > Planning > Calendrier
   Outlook (téléphones)`. Choisir la voie :
   - `Par l'Outlook de ce poste` (sans administrateur) : Outlook classique doit être ouvert
     sur ce poste. Indiquer dans `Compte Outlook` l'adresse qui reçoit le calendrier
     (`Détecter` liste les comptes de cet Outlook, il en a souvent plusieurs).
   - `Par Microsoft 365` : Microsoft demande une fois l'accès aux calendriers
     (`Calendars.ReadWrite`), qu'un administrateur doit accorder.

   Cliquer `Connecter le calendrier Outlook…` (le calendrier est créé s'il manque), cocher
   `Copier le planning dans le calendrier Outlook depuis ce poste`, puis `Enregistrer`.
2. Une fois, avec le compte du calendrier sur outlook.office.com : `Paramètres > Calendrier >
   Calendriers partagés > Publier un calendrier`, choisir ce calendrier et « Peut afficher
   tous les détails », `Publier`, puis copier le lien ICS.
3. iPhone : `Réglages > Calendrier > Comptes > Ajouter un compte > Autre > Ajouter un
   calendrier avec abonnement`, coller le lien. Android : application ICSx⁵ (gratuite),
   « + », coller le lien.

Chaque tâche donne un rendez-vous par jour travaillé (« 2026-5271 - Désignation · Karim »),
une nuit un rendez-vous à ses heures exactes, une absence un rendez-vous « Absent : … ». Le
calendrier est mis à jour quelques secondes après chaque changement ; les téléphones le
relisent à leur propre rythme (de quelques minutes à environ une heure). Ce qui est changé dans
Outlook est remplacé par le planning à la synchronisation suivante. Le lien est public :
cocher `Ne pas copier les clients, les lieux et les notes` pour n'y laisser que le dossier, les
personnes et les heures ; s'il a circulé, dépublier puis republier le calendrier dans Outlook.

### Synchronisation et impression

L'indicateur à droite de la barre d'outils indique « À jour », « Envoi… », « Hors ligne ·
consultation seule » ou l'autorisation Microsoft manquante. Les modifications reçues d'un autre
poste clignotent brièvement et l'auteur se lit au survol. `Ctrl+P` imprime ou exporte la vue en
A3 paysage pour l'atelier.

## Heures

L'onglet `Heures` tient la fiche d'heures de chacun : une ligne par jour et par n° de projet,
comme l'ancienne fiche Excel. Il n'a aucun lien avec le planning.

### Premier réglage

Dans `Paramètres` > `Chemins` > `Fiche d'heures`, choisissez le classeur des fiches, ou
`Créer un classeur vide…`. Dans un dossier OneDrive, le classeur est modifié directement en
ligne ; ailleurs, comme un fichier local. Chaque personne a son onglet.
`+ Personne` crée une fiche (prénom, nom complet, report d'heures sup., jours de vacances).
`Importer une fiche Excel…` reprend l'ancienne `Fiche Heures 2026.xlsx` : un aperçu donne
pour chacun le nombre de lignes, les heures et les points à vérifier. Une fiche déjà remplie
dans ProjectFlow n'est jamais remplacée, et l'ancien classeur n'est que lu.

### Saisir

- La semaine en cours est ouverte ; les flèches, `Aujourd'hui` ou le mini-calendrier changent
  de semaine. Un clic sur le bandeau d'une semaine l'ouvre ou la replie.
- Sous chaque jour, une ligne vide est toujours prête. Cliquez dans `N° projet` : vos derniers
  chantiers sont proposés ; sinon tapez le numéro (il reste tel que tapé, avec ou sans `-2`)
  ou quelques lettres du chantier. `Entrée` passe aux heures, puis à la ligne suivante.
- Les heures se tapent `8`, `8,5`, `8h30` ou `8:30`.
- `Congé`, `Férié`, `Maladie`, `Absent` (à droite) remplissent la journée sélectionnée et
  passent au jour suivant.
- La croix au bout d'une ligne l'efface ; `Annuler` (Ctrl+Z) reprend la dernière saisie.
  `+ Samedi` ajoute le samedi à la semaine.
- Tout s'enregistre seul (« Enregistré » à côté du nom). Si la fiche a été modifiée entre-temps
  ailleurs, elle est rechargée et un message le dit : rien n'est écrasé.
- La fiche peut être l'Excel habituel en blocs « Semaine N » : ProjectFlow écrit dedans,
  cellule par cellule, sans toucher aux totaux ni aux formules.

### Poste atelier

Un poste peut être réglé en `Atelier` : `Paramètres` > `Utilisateur` > `Type de poste`, ou
`Configurer un poste atelier` dès la première ouverture de ProjectFlow (aucun chemin de
dossier n'est alors demandé). Il ne montre que deux onglets :

- `Planning`, en consultation : on le lit, on change de semaine, on l'imprime, mais rien ne
  s'y modifie. Ouvrir un dossier, une fiche ou le répertoire depuis une tâche y est refusé.
- `Heures`, pour saisir ses heures comme sur les autres postes. `+ Personne` et l'import
  d'une fiche restent au bureau.

`Création projet`, `Sortie dossier` et `Répertoire chantier` n'y sont pas proposés. Le
répertoire n'y sert qu'à retrouver un chantier par son nom dans la case `N° projet` : indiquez
son lien dans `Paramètres` > `Chemins`, ou laissez-le vide (le n° se tape alors tel quel).

Pour voir ce poste sans rien régler, lancez ProjectFlow avec l'argument `--atelier` : il est
alors en atelier jusqu'à sa fermeture, et le type de poste enregistré ne change pas.

Mise en service : connectez le poste à Microsoft avec le bouton en haut à droite, puis, dans
`Heures`, `Coller un lien OneDrive…` vers la fiche d'heures.

À savoir : le poste atelier utilise le même compte Microsoft que les autres. Les onglets
retirés ne sont plus accessibles dans ProjectFlow, mais ce compte garde ses droits sur
OneDrive : ce réglage simplifie le poste, il ne remplace pas les droits de partage.

### Nuits

`Ajouter une nuit` (ou un double clic sur l'horaire d'une nuit) demande le soir, le début, la
fin et la pause non payée. Les règles sont celles du planning : du lundi au jeudi soir, début
entre 18:00 et 06:00, fin à 06:30 au plus tard. Les heures et la part avant 20:00 (soir) sont
calculées. Les repos de 8 h avant et après la nuit s'affichent ; ils ne sont pas payés et ne
comptent pas dans le total. Le jour d'une nuit à 19:30, le travail de jour s'arrête à 11:30 ;
au-delà, la journée apparaît dans les points à vérifier.

### Solde et points à vérifier

Chaque semaine affiche son total, l'écart sur 40 h et le solde d'heures sup. depuis le report
de l'an passé ; une semaine sans aucune ligne ne compte pas. Le panneau de droite liste les
points à vérifier : n° manquant ou absent de la liste des projets, journée de plus de 14 h,
repos d'une nuit entamé, corrections faites à l'import. Un clic amène à la ligne. En bas, le
mini-calendrier du planning montre la semaine éditée et marque les jours saisis (les nuits en
foncé) ; un clic sur un jour y amène le registre.

### Heures par projet

`Heures par projet…`, en haut de l'onglet, donne les heures de chacun sur un n° de projet, ou
sur plusieurs regroupés. Le bouton est réservé aux postes de bureau. La fenêtre a deux vues,
`Par n° de projet` et `Vue globale` ; `Limiter à une période`, en haut à droite, vaut pour
les deux (sans cette case, toute la fiche est comptée).

**Par n° de projet**

- Tapez un n° (`5293`) ou le nom du chantier, puis `Entrée`. Recommencez pour en ajouter :
  plusieurs n° dans la case, séparés par un espace ou une virgule, s'ajoutent d'un coup. Un
  clic sur un n° le retire.
- `Avec les sous-projets`, coché au départ : `5293` compte aussi `5293-2`, `5293-3`…
  Décochez pour n'avoir que le n° exact.
- `Enregistrer le groupe…` garde les n° affichés sous un nom (« Chantier école ») : il se
  retrouve ensuite dans la liste `Groupe`. Les groupes sont enregistrés sur ce poste.

Le résultat se déplie de la personne au n°, puis aux lignes saisies (jour, désignation,
heures), avec le total général en bas. Une ligne dont la case contient plusieurs n°
(`5301 / 5293`) ne peut pas être répartie : elle est listée sous `À répartir`, sans être
comptée.

**Vue globale**

Toutes les heures saisies, un n° par ligne et une personne par colonne, les projets les plus
récents en haut. Deux cases filtrent la liste, chacune dans sa colonne : `Désignation`
(`T2`, `portail`…) et `Client`. Majuscules et accents ne comptent pas ; avec plusieurs mots,
tous doivent s'y trouver. Le total suit ce qui est affiché.

Un clic sur une ligne la décoche : elle reste affichée, en gris, mais ne compte plus dans le
total, ni dans les totaux par personne. Un second clic la recompte. `Tout décocher` puis
quelques clics ne gardent que les lignes voulues ; `Tout cocher` et `Tout décocher` agissent
sur les lignes affichées, donc sur celles du filtre en cours. Les lignes décochées le restent
tant que la fenêtre est ouverte, à travers les filtres et les tris.

`Détailler ces n°` reprend les n° cochés dans `Par n° de projet` : on y voit les lignes de
chacun, et la sélection peut s'enregistrer comme groupe. Après les projets viennent
`ATELIER`, les lignes sans n° et les cases à plusieurs n° : le total sans filtre est ainsi
celui de toutes les heures travaillées (les absences n'en font pas partie).

La localisation d'un chantier n'est pas dans le répertoire (elle n'est écrite que dans la
fiche de chaque projet) : on la cherche par la désignation, où elle figure le plus souvent.

**Trier et élargir les colonnes**

Dans les deux vues, un clic sur le titre d'une colonne trie la liste par cette colonne ; une
flèche à côté du titre le rappelle. Un deuxième clic inverse le sens, un troisième rend
l'ordre de départ. Les colonnes d'heures s'ouvrent sur les plus grandes valeurs, les textes
de A à Z ; les cases vides restent en bas dans les deux sens, et la ligne `Total` reste la
dernière. Dans `Par n° de projet`, chaque niveau est trié : les personnes, puis leurs n°,
puis leurs lignes.

Tirez le bord droit d'un titre pour changer la largeur de sa colonne ; un double-clic sur ce
bord l'ajuste au contenu. Tant qu'on n'y touche pas, `Désignation` prend la place laissée par
les autres. Les largeurs sont gardées tant que la fenêtre est ouverte.

**Sortir le résultat**

`Copier` (à coller dans Excel ou un message), `Excel…` (un nouveau classeur), `CSV…` (pour un
import), `PDF…` et `Imprimer…` sortent la vue affichée, filtres et tri compris. Les lignes
décochées de la vue globale n'y figurent pas ; l'Excel, le PDF et l'impression indiquent
alors en en-tête combien de lignes ont été laissées de côté. Rien n'est écrit
dans la fiche d'heures.

## Charger une fiche existante

Le bouton `Charger` retrouve la fiche a la racine du dossier projet, mais aussi dans un
sous-dossier portant le numero du projet ou du sous-projet. Par exemple, ProjectFlow sait lire
`2026-5093/2026-5093/2026-5093 - Fiche dossier clients.xlsx` et
`2026-5093/2026-5093-2/2026-5093-2 - Fiche dossier clients.xlsx`.

## Creer un sous-projet

Ajouter le numero de sous-projet dans le champ inline, par exemple `2` pour `2026-4995-2`.

Le sous-projet reutilise le dossier parent. Il cree uniquement une nouvelle fiche et une ligne
de repertoire.

La ligne du sous-projet est inseree dans le groupe du projet parent. Elle ne consomme pas une
ligne disponible reservee aux projets principaux. Elle reprend la mise en forme d'une ligne
disponible, mais ses valeurs viennent uniquement du formulaire.

## Mettre un ancien dossier en reference

Le champ `Référence`, a cote de `Sous-projet`, recoit le numero d'un ancien dossier, par
exemple `2024-4493`. A la creation ou a la mise a jour, ProjectFlow inscrit `Réf. : 2024-4493`
en A4 de la fiche, sous le numero de chantier, avec un lien qui ouvre le dossier de cet ancien
projet.

Le lien ne contient pas de chemin mais le numero du dossier (`projectflow://dossier/2024-4493`).
Au clic, ProjectFlow ouvre ce dossier dans l'Explorateur ou le Finder, a partir de la racine
projets configuree sur le poste : le meme lien fonctionne donc sur chaque poste Windows ou
macOS, quel que soit l'emplacement de son OneDrive. ProjectFlow doit etre installe sur le
poste ; il n'a pas besoin d'etre ouvert. Excel peut demander une confirmation avant de suivre
le lien. Si le dossier est absent du poste, un message l'indique.

Une fiche ecrite par la version 0.1.82 porte un lien relatif, qu'Excel ouvre dans le
navigateur quand la fiche est synchronisee par OneDrive : `Mettre a jour le projet` le
remplace par le nouveau lien.

`Charger` relit la reference depuis A4. Un champ laisse vide ne retire pas une reference deja
inscrite : pour la supprimer, vider A4 dans Excel. Si le dossier de l'ancien projet est
introuvable, le journal le signale et la fiche est quand meme ecrite.

`Dupliquer` pre-remplit `Référence` avec le numero du projet duplique : le nouveau dossier
renvoie ainsi a celui dont il est issu. Le champ reste modifiable, et peut etre vide avant de
creer.

## Mettre a jour

Le bouton `Mettre a jour` reecrit la fiche et la ligne du repertoire apres confirmation. Il ne
recree pas le dossier projet, mais reapplique les integrations selectionnees sans doublon :
Outlook pour les projets principaux, Planner pour les projets principaux et les sous-projets.

## Imprimer la fiche

La fleche du bouton `Ouvrir fiche` propose `Imprimer fiche` (raccourci `Ctrl+P`) pour la fiche du
projet saisi dans le formulaire. Cochez `Imprimer fiche`, a cote de `Creer`, pour imprimer
automatiquement la fiche apres `Creer` ou `Mettre a jour` ; ce choix est memorise.

A chaque impression, une fenetre demande l'imprimante et le nombre de copies. La derniere
imprimante utilisee est proposee, sinon l'imprimante par defaut de Windows. La fiche est toujours
imprimee en A4, ajustee sur une seule page, quel que soit le reglage de l'imprimante.

L'impression necessite Microsoft Excel sous Windows. ProjectFlow ouvre la fiche en lecture seule
dans une instance Excel invisible, separee des fenetres Excel deja ouvertes, puis la referme sans
l'enregistrer : la fiche n'est jamais modifiee. Si Windows est regle pour gerer lui-meme
l'imprimante par defaut, il retient la derniere imprimante utilisee, comme pour une impression
depuis Excel.
