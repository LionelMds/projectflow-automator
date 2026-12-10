# Changelog

## Unreleased

## 0.1.89

- Heures, fiche sur OneDrive : ce qu'on effacait n'etait pas efface dans la fiche Excel. Un
  n° de projet ou une designation retires d'une ligne, une ligne supprimee, une nuit raccourcie
  restaient dans le classeur et revenaient au rechargement (Excel en ligne ignore une case
  envoyee « vide » sous la forme null ; elle part maintenant comme texte vide). Les fiches
  enregistrees dans un fichier local n'etaient pas touchees. A refaire apres la mise a jour :
  les effacements faits jusqu'ici, la ou la ligne est revenue.
- Heures par projet : un clic sur le titre d'une colonne trie la liste (un deuxieme inverse,
  un troisieme rend l'ordre de depart) ; les heures s'ouvrent sur les plus grandes, les cases
  vides restent en bas et le total reste la derniere ligne. Les sorties (copier, Excel, CSV,
  PDF, impression) suivent l'ordre affiche. Toutes les colonnes se tirent par leur bord, la
  designation comprise, et gardent leur largeur tant que la fenetre est ouverte.
- Heures par projet, vue globale : un clic sur une ligne la decoche. Elle reste affichee en
  gris, mais ne compte plus dans le total, les totaux par personne, les sorties ni « Detailler
  ces n° ». « Tout cocher » et « Tout decocher » agissent sur les lignes affichees. Un Excel,
  un PDF ou une impression dont le total laisse des lignes de cote le dit dans son en-tete.
- Heures par projet, vue globale : la ligne « (sans n°) » reprenait la designation d'une seule
  saisie (« Absent le matin ») ; elle affiche « Lignes sans n° de projet ».

## 0.1.88

- Heures : nouveau bouton « Heures par projet… » (postes de bureau). Il donne les heures de
  chacun sur un n° de projet, ou sur plusieurs regroupes, avec ou sans les sous-projets
  (5293 compte alors 5293-2) et sur une periode au choix. Le resultat se deplie de la
  personne au n° puis aux lignes saisies. Une selection s'enregistre comme groupe nomme, sur
  le poste. Sorties : copier, Excel, CSV, PDF et impression ; la fiche d'heures n'est pas
  modifiee. Les lignes dont la case porte plusieurs n° sont listees a part, sans etre comptees.
- Heures par projet : « Vue globale », tous les n° en lignes et tout le monde en colonnes,
  avec un filtre par mots de la designation et un autre par client. « Detailler ces n° »
  reprend les n° affiches dans la premiere vue, ou ils s'enregistrent comme groupe. Les
  sorties (copier, Excel, CSV, PDF, impression) suivent la vue affichee, filtres compris.

## 0.1.87

- Poste atelier : nouveau « Type de poste » (Parametres > Utilisateur, ou « Configurer un
  poste atelier » au premier demarrage). Un poste atelier ne montre que « Planning », en
  consultation, et « Heures ». La creation de projets, la sortie de dossier et le repertoire
  n'y sont pas proposes, aucun chemin de dossier n'est demande, et ouvrir un dossier, une
  fiche ou le repertoire depuis le planning y est refuse. Le repertoire ne sert qu'a la
  recherche de chantier dans les heures ; « + Personne » et l'import restent au bureau.
- Poste atelier : l'argument de lancement « --atelier » montre ce poste jusqu'a la fermeture,
  sans rien enregistrer, pour l'essayer depuis un poste de bureau.
- Configuration : le type de poste n'est ecrit que pour un poste atelier. Celle d'un poste de
  bureau reste lisible par une version plus ancienne de ProjectFlow.

## 0.1.86

- Remplace la 0.1.85, etiquetee mais jamais publiee : ses tests restaient bloques sur le
  serveur de publication. Les nouveautes « Heures » ci-dessous arrivent avec cette version.
- Fermeture : une operation qui echoue pendant le dernier enregistrement des fiches d'heures
  n'ouvre plus de fenetre d'erreur sur une application en train de se fermer. Cette fenetre,
  a laquelle personne ne pouvait repondre, empechait ProjectFlow de quitter.
- Heures : nouvel onglet « Heures », la fiche d'heures de chacun, sans lien avec le planning.
  Une ligne par jour et par n° de projet, comme l'ancienne fiche Excel. Les jours sont deja
  poses : on choisit le jour, on ne tape jamais de date. Ctrl+Entree ajoute une ligne au meme
  jour, Suppr efface la ligne. Les semaines se replient et affichent leur total, l'ecart sur
  40 h et le solde d'heures sup. ; le panneau de droite donne le solde, les vacances, les
  points a verifier et le mini-calendrier du planning (semaine editee teintee, jours saisis
  marques).
- Heures : pense pour saisir vite. Une ligne vide est toujours prete sous chaque jour, Entree
  passe du n° aux heures puis a la ligne suivante, une croix efface la ligne et « Annuler »
  (Ctrl+Z) reprend la derniere saisie. Un clic dans la case N° propose les derniers chantiers
  de la personne. Les heures se tapent 8,5, 8h30 ou 8:30. Boutons « Conge », « Ferie »,
  « Maladie », « Absent » pour une journee entiere ; fleches de semaine, « Aujourd'hui » et
  « + Samedi ». La fiche de la derniere personne choisie se rouvre d'office. ProjectFlow peut
  ecrire directement dans la fiche Excel en blocs « Semaine N » (cellule par cellule, totaux et
  formules intacts) ; le n° de projet reste tel que tape, avec ou sans « -2 ».
- Heures : la case N° prend un n° (garde tel que tape), un code (co conge 8 h, fe ferie 8 h,
  ma maladie 8 h, ca carence 0 h, hs compensation 0 h, ab absent, at atelier) ou des lettres
  qui cherchent un projet par designation ou client. La liste est large et classee : les
  derniers chantiers de la personne d'abord, puis les n° ou les mots qui commencent par ce qui
  est tape ; Entree prend la premiere ligne d'une recherche par lettres. La designation du
  projet est reprise d'office en gris ; ce qui est tape par-dessus reste du texte libre.
- Heures : la fiche d'une personne s'ouvre toujours sur la semaine en cours, aujourd'hui
  selectionne, les autres semaines repliees.
- Heures : « Ajouter une nuit » saisit le soir, le debut, la fin et la pause d'une nuit (regles
  du planning : lundi a jeudi soir, fin a 06:30 au plus tard). Les heures, la part soir/nuit et
  les repos de 8 h avant et apres sont calcules ; le repos n'est pas paye. Un travail de jour
  qui empiete sur le repos est signale (matin jusqu'a 11:30 pour une nuit a 19:30).
- Heures : les fiches sont ecrites dans un classeur Excel (Parametres > Chemins > « Fiche
  d'heures », dans OneDrive ou en local), un onglet par personne, lisible dans Excel. Une
  fiche modifiee entre-temps sur un autre poste n'est jamais ecrasee : elle est rechargee.
- Heures : « Importer une fiche Excel... » reprend l'ancienne « Fiche Heures » (un onglet par
  personne, blocs « Semaine N »). Dates de la mauvaise annee ou tapees en texte, heures en
  texte, plusieurs n° dans une cellule et nuits « (jour)/(nuit) » sont corriges et listes dans
  les points a verifier ; l'ancien classeur n'est que lu.

## 0.1.84

- Fermeture : les fenetres sont detruites avant la sortie de l'application. Sans cela,
  ProjectFlow pouvait planter en quittant (code 139), une fois tout enregistre ; le test de
  demarrage de la CI echouait pour cette raison.
- Planning : « Alerte notification » dans le Detail d'une tache, colonne « Quand ». « + Alerte »
  previent avant le debut (au debut, 5, 15, 30 min, 1 h, 2 h, 1 jour) ou « A un moment
  precis » choisi sur les rouleaux ; jusqu'a 6 alertes par tache, un clic sur une alerte la
  retire. Une alerte « avant le debut » suit la tache quand elle est deplacee.
- Planning : une cloche dans la barre d'outils compte les alertes non lues et ouvre leur
  historique, groupe par jour : « Ouvrir » montre la tache, « Reporter » la fait sonner a
  nouveau (10 min, 30 min, 1 h, demain matin), « Retirer » l'enleve. A l'heure dite, l'alerte
  s'affiche dans l'onglet Planning et dans le centre de notifications de Windows ou de macOS ;
  un clic sur ce message ouvre l'historique. Un poste sonne pour les taches de sa personne
  (initiales des Parametres), ou de celui qui a cree une tache sans personne. Les alertes
  echues pendant que ProjectFlow etait ferme sont annoncees au demarrage. L'historique reste
  sur le poste (60 jours).
- Parametres : nouvelle page « Notifications », propre a chaque poste. Activer ou couper les
  alertes ; prevenir pour « Mes taches » ou « Toutes les taches » ; afficher ou non dans le
  centre de notifications du systeme ; signal sonore ; heures de silence (par defaut 18:00 a
  06:00 et le week-end), pendant lesquelles une alerte attend dans l'historique, non lue.
- Planning : deux resumes a l'heure choisie dans « Notifications ». « Ma journee » annonce les
  taches du jour, « A venir » celles du prochain jour travaille (lundi pour un vendredi). Un
  clic sur le resume amene le planning sur ce jour ; un jour sans tache n'annonce rien.
- Planning : une alerte par defaut par type de tache (« Notifications »), donnee d'office aux
  taches creees sur le poste par la saisie rapide, la saisie dans une cellule ou l'import d'un
  rendez-vous.
- « Lancer ProjectFlow a l'ouverture de session » (page « Notifications ») : l'application
  demarre reduite dans la zone de notification, pour que les alertes sonnent sans l'ouvrir.
  Windows et macOS, application installee uniquement.
- Mobile : « Alerte notification » dans une tache et a la derniere etape de la creation. Les
  delais courants (au debut, 15 min, 30 min, 1 h, 1 jour avant) s'activent d'un toucher,
  « A un moment precis » ouvre les rouleaux d'un jour et d'une heure ; les alertes posees sur
  le poste s'y retrouvent. Le telephone previent meme ProjectFlow ferme (notification locale,
  sans serveur) et un toucher sur l'alerte ouvre la tache. Parametres > Notifications : activer
  ou couper, « Mes taches » ou « Toutes les taches », autorisation du telephone. Demande un
  nouveau build de l'application (module expo-notifications) ; une tache deplacee par un
  collegue sonne a sa nouvelle heure une fois le planning relu, a l'ouverture suivante.

## 0.1.83

- Planning : le defilement horizontal est libre dans les vues Jour, Semaine et Mois. Plus de
  resistance ni d'aimantation en bout de periode : la molette (horizontale ou Maj + molette)
  fait glisser le temps de 100 px par cran, le pave tactile au pixel, et glisser la ligne des
  jours laisse le planning la ou on le lache, d'une periode a la suivante sans arret. La
  periode affichee dans la barre d'outils suit ce qui est a l'ecran. Les fleches,
  « Aujourd'hui » et les calendriers ramenent toujours au debut de la periode choisie.
- Planning : un mini calendrier en bas du panneau de droite, sous « A planifier ». Il
  entoure aujourd'hui, surligne la periode affichee et la suit pendant le defilement ; un
  clic sur un jour (ou sur un numero de semaine) y amene le planning. Les fleches et la
  molette feuillettent les mois, un clic sur le titre revient au mois affiche.
- Planning : « Detail » quitte le panneau de droite pour une fenetre independante, non
  bloquante, qui reste au-dessus du planning et suit la barre ou la carte selectionnee tant
  qu'elle est ouverte (double-clic, Entree ou clic droit > Detail pour l'ouvrir ; Echap ou
  « Fermer » pour la refermer, ce qui enregistre la saisie en cours). En tete : numero de
  projet, sous-designation et statut ; dessous, trois colonnes « Quoi » (type, notes),
  « Quand » (debut, fin, echeance, urgent, nuit) et « Qui » ; en pied, « Supprimer » a
  gauche, l'auteur, puis « Renvoyer a planifier », « Dupliquer » et « Fermer ».
- Fiche dossier : le lien de la reference en A4 ouvre le dossier sur le poste, dans
  l'Explorateur ou le Finder. Il nomme le dossier (`projectflow://dossier/2024-4493`) au lieu
  de donner un chemin : ProjectFlow, installe sur le poste, le recoit et ouvre le dossier
  sous la racine projets de ce poste, Windows ou macOS. Le lien relatif de la 0.1.82 menait
  au navigateur, car Excel ouvre une fiche synchronisee par OneDrive sous son adresse web ;
  il est remplace a la prochaine mise a jour du projet. Excel peut demander une confirmation
  avant de suivre le lien.

## 0.1.82

- Creation projet : nouveau champ « Référence », a cote de « Sous-projet », pour indiquer un
  ancien dossier (par exemple `2024-4493`). La fiche l'affiche en A4 (« Réf. : 2024-4493 »)
  avec un lien qui ouvre le dossier de cet ancien projet ; le lien est relatif a la fiche et
  fonctionne donc sur chaque poste. « Charger » relit la reference, un champ vide ne retire
  pas celle deja inscrite, et le journal signale un dossier de reference introuvable.
  « Dupliquer » pre-remplit la reference avec le numero du projet duplique. Seule la cellule
  A4 est ecrite : photos, zones de texte et mise en forme de la fiche restent intactes.
- Planning : le defilement dans le temps est moins sensible. Une periode resiste avant de
  tourner : il faut deux crans de molette (ou l'equivalent au pave tactile) ; en dessous, elle
  cede un peu puis revient. Elle tourne une seule fois par geste, l'inertie du pave tactile
  est ignoree, et une molette a crans (horizontale, inclinable ou Maj + molette) tournee ou
  maintenue plus longtemps continue une periode a la fois, a un rythme calme. Zoome, un cran
  fait defiler de 100 px, comme dans un navigateur.
- Fiche dossier : modifier un projet ne supprime plus les photos de sa fiche. « Mettre a
  jour le projet », « Creer » relance sur un dossier existant, la creation d'un sous-projet
  et « Preparer la sortie » n'ecrivent plus que les cellules qu'ils changent ; photos, zones
  de texte, mise en forme, reglages d'impression et contenu ajoute a la main restent tels
  quels, et une fiche dont aucune information ne change n'est plus reecrite.

## 0.1.81

- Planning : nouveau bouton « Hors horaires standard » dans le « Detail », a cote de
  « Travail de nuit ». Une tache ainsi marquee n'est plus retenue par les horaires : elle se
  place, s'etire et se saisit aussi entre 12:00 et 13:00 et le vendredi apres-midi, et ces
  heures comptent dans sa duree. Relache, le bouton la remet sur les horaires standard en
  gardant sa duree. Les autres taches gardent les horaires habituels ; le week-end, les jours
  feries et les fermetures restent exclus pour toutes.
- Planning : le temps defile en continu. Jours, semaines ou mois sont des pages cote a cote
  (un an en arriere, deux en avant) : molette horizontale, pave tactile, Maj + molette ou
  glisser la ligne des jours (ou la grille au bouton du milieu). Tant qu'une periode tient a
  l'ecran, le defilement s'aimante sur son bord gauche et un geste avance d'une periode ;
  zoomee (Ctrl + molette, autour du curseur), elle defile librement. Le titre nomme la
  periode au milieu de l'ecran ; les fleches et « Aujourd'hui » font glisser une periode
  voisine et affichent directement une periode lointaine. Remplace le changement de periode
  « en poussant la molette au bout » ; la barre de defilement horizontale disparait.
- Planning : un clic sur « Jour », « Semaine » ou « Mois » (ou Ctrl+1/2/3) recadre la vue,
  meme celle deja affichee : colonnes a 100 % et periode calee sur son bord gauche.

## 0.1.80

- Planning : onglet « Detail » refait. De haut en bas : le numero de projet en grand
  (AAAA-XXXX, vide pour une tache interne) avec le client, la sous-designation (nom libre de
  la tache ; vide, la designation du projet, rappelee dessous, la nomme), le type en
  bascules, Debut et Fin, l'echeance avec Urgent et Travail de nuit, « Qui », les notes, et
  le statut tout en bas. Le pied fixe garde « Renvoyer a planifier », « Dupliquer » et
  « Supprimer ». La multi-selection suit le meme ordre et affiche « — » pour une valeur qui
  differe d'une tache a l'autre.
- Planning : dans « Detail », Debut, Fin et Echeance se reglent avec des rouleaux (jour,
  heure, minutes a la demi-heure) : molette, glisser, clic sur une valeur ou fleches. Une
  seule ligne s'ouvre a la fois ; Entree, Echap ou un clic ailleurs la referme et enregistre.
  Une fin avant le debut s'affiche en rouge et n'est pas enregistree.
- Planning : « Qui » montre toute l'equipe par groupe, en initiales a cocher. Une personne
  absente sur la periode est hachuree (motif au survol) mais reste selectionnable.
- Planning : retires du panneau « Detail » : « Decaler en jours ouvres », « Estimation » (la
  duree reste enregistree), « A verifier », les boutons Dossier / Fiche / Repertoire /
  Creation / Sortie et « Detacher ». Le clic droit d'une barre les propose toujours.
- Planning : le nombre de personnes requises est supprime : champ « Requis » du Detail,
  signalement « personnes manquantes », badge « 1/2 » des barres, places « a pourvoir » de
  « Non affecte », puce « N pers. » des cartes et syntaxe `2p` de la saisie rapide (« 2p »
  reste maintenant dans le titre). Les taches existantes ne changent pas.
- Planning : choisir un dossier dans la liste du numero de projet n'ecrit plus que le numero
  dans le champ, et non « numero · client · designation ».
- Planning : une barre plus haute montre plus d'informations, comme sur l'application
  mobile. Au-dela de « Large », le texte ne grossit plus : le titre passe a la ligne au lieu
  d'etre coupe, puis viennent la designation du projet, les horaires, l'equipe et les
  notes, selon la place (3 lignes vers 62 px, 5 lignes a 96 px).

## 0.1.79

- macOS : premiere version signee Developer ID et notarisee par Apple, qui s'ouvre sans
  avertissement de securite. Depuis la 0.1.78 et avant, la mise a jour vers cette version pose
  encore la question et ouvre le DMG ; les suivantes s'installent seules.
- Mises a jour macOS silencieuses, comme sous Windows : ProjectFlow telecharge le DMG en
  arriere-plan (SHA256 verifie) et remplace l'application quand la fenetre est fermee et
  qu'aucune operation n'est en cours, ou au demarrage suivant, puis redemarre dans le meme etat.
  La nouvelle version n'est installee que si elle est notarisee par Apple et signee par l'equipe
  Balz Metal (ZR2V94PF8Y) ; sinon l'ancienne est remise en place et relancee. Une application
  que l'utilisateur ne peut pas remplacer (autre compte, lancee depuis le DMG) garde l'ancienne
  question qui ouvre le DMG, tout comme une mise a jour qui echoue deux fois.
- « Projet rapide » supprime : le bouton de la fenetre, l'entree « Nouveau projet rapide » du
  menu de l'icone et le mini-formulaire, qui ne servaient pas. Un clic simple sur l'icone de la
  zone de notification affiche maintenant la fenetre, comme le double-clic. La creation se fait
  dans l'onglet Creation.
- Mise a jour Windows silencieuse : l'installateur telecharge est supprime des le redemarrage
  qui suit l'installation, et non plus au demarrage d'apres.

## 0.1.78

- Mises a jour Windows silencieuses : a partir de cette version, ProjectFlow se met a jour
  seul, sans question ni fenetre d'installation, puis redemarre (detail en 0.1.77, publiee
  seulement en pre-release). Meme contenu que la 0.1.77.

## 0.1.77

- Mises a jour Windows silencieuses : plus de question ni de fenetre d'installation. ProjectFlow
  cherche une nouvelle version au demarrage puis toutes les 4 heures, la telecharge en
  arriere-plan, et l'installe quand la fenetre est fermee (icone de la zone de notification) et
  qu'aucune operation n'est en cours, ou au demarrage suivant. Il redemarre seul dans le meme
  etat et annonce la version installee. « Rechercher une mise a jour » installe tout de suite.
  Un installateur qui echoue deux fois est propose avec l'ancienne question. macOS ne change pas.
- Mise a jour Windows : ProjectFlow redemarre apres l'installation, qui ne commence qu'une fois
  l'application completement fermee (dernieres modifications du planning envoyees).
- Mise a jour Windows : une mise a jour ne relance plus « Nouvelle installation : tout
  reinitialiser » si cette case avait ete cochee lors d'une installation precedente.
- Une recherche de mise a jour automatique qui echoue (hors ligne) n'affiche plus d'erreur.

## 0.1.76

- Repertoire chantier : clic droit sur une ligne. Sur un projet : charger, ouvrir le dossier ou
  la fiche, imprimer la fiche, preparer la sortie, creer un sous-projet, dupliquer, mettre a
  jour, supprimer. Sur un numero libre : creer un projet avec ce numero. Partout : modifier la
  cellule, enregistrer la ligne modifiee, copier le numero, la cellule ou la ligne entiere
  (collable dans Excel).

## 0.1.75

- Planning : `Suppr` sur la derniere personne d'une tache la supprime (toast « Annuler ») au
  lieu de la renvoyer dans « A planifier » ; pour l'y renvoyer, la glisser dans la colonne ou
  clic droit > « Renvoyer a planifier ».

- Planning : la duree d'une tache se regle a la demi-heure dans toutes les vues, vue Mois
  comprise (bord etire a la souris ou `Maj+fleche`) ; un deplacement en vue Mois reste a la
  demi-journee.

- Planning : des rendez-vous se glissent depuis Outlook classique (rendez-vous, taches, mails),
  depuis un fichier `.ics` ou depuis Calendrier Apple, sur la ligne d'une personne (le jour du
  depot, a l'heure du rendez-vous) ou dans « A planifier ». Le numero de dossier est trouve dans
  l'objet ; tout l'import s'annule d'un coup.

- Connexion Microsoft sous Windows : le fichier qui la garde est maintenant chiffre pour le
  compte Windows (comme le Gestionnaire d'identifiants). La connexion existante est reprise
  sans nouvelle connexion, puis chiffree au premier rafraichissement.
- Mise a jour de secours (sans installateur) : le script PowerShell echouait des son lancement.

## 0.1.74

- Planning : la densite des lignes (Compacte, Normale, Large) s'applique aussi a la vue mois,
  qui restait toujours compacte. Nouveaux boutons `Lignes - / +` dans la barre du planning pour
  regler la hauteur des lignes de la vue affichee ; le texte des barres grossit avec les lignes.

## 0.1.73

- Calendrier Outlook par l'Outlook du poste : les heures etaient avancees d'une heure (deux en
  ete), tout commencait a 05:30 et une absence tombait la veille. Les rendez-vous deja ecrits
  sont recrits a la bonne heure a la synchronisation suivante.

## 0.1.72

- Calendrier Outlook par l'Outlook du poste : les rendez-vous s'ecrivent enfin depuis la
  version installee (le module `win32timezone` de pywin32 manquait a l'executable). La cause
  d'un echec s'affiche maintenant dans le journal.

## 0.1.71

- Calendrier Outlook des telephones : nouvelle voie « Par l'Outlook de ce poste », sans
  autorisation d'administrateur. Le planning est ecrit par l'Outlook classique du poste dans
  le compte choisi (`Parametres > Planning > Compte Outlook`, bouton `Detecter`) ; la voie
  Microsoft 365 reste disponible.

## 0.1.70

- Dossiers numerotes a la main (`2024-4493-A1`, `2026-5102-REV03`, `2026-5102 REV03`,
  tiret typographique, espaces) : ils apparaissent dans le repertoire, s'ouvrent et sont
  retrouves par le planning et la saisie rapide. La creation d'un sous-projet reste numerique.

## 0.1.69

- Planning : plus de petite fenetre « + ajouter » ouverte a part au lancement.
- Planning : un dossier plus ancien que les 3 dernieres annees est retrouve dans l'onglet de
  son annee du repertoire (lu une fois pour tous ses dossiers) et non plus dans sa fiche.
  Avant 2022, la designation est la colonne C (« Nom du chantier »).

## 0.1.68

- Planning : le stockage `Local` disparait (son dossier differait d'un poste a l'autre) ; un
  poste encore regle dessus passe sur OneDrive. Le bouton de copie d'un ancien planning local
  vers OneDrive reste, seulement sur un poste qui en a un.
- Planning : hauteur des lignes et largeur des colonnes reglables par vue (menu `Affichage >
  Taille`, `Ctrl` + molette sur les noms ou sur le planning). Au-dela de 100 %, le planning
  defile de cote (`Maj` + molette) et, pousse au bout de la periode, passe a la suivante.
- Planning : absences, feries et fermetures en rouge orange.
- Planning : une carte deposee sur l'en-tete d'une equipe va a sa premiere personne.
- Planning : les taches s'affichent toujours `2026-5271 - Designation` ; la designation se
  personnalise et reprend celle du dossier tant qu'elle est vide.
- Planning : copie en lecture seule dans un calendrier Outlook du compte partagé (`Planning
  Balz Metal`), publiable depuis Outlook sur le web pour les iPhone et les Android (lien
  d'abonnement ICS). Un rendez-vous par jour travaille, mis a jour apres chaque changement,
  depuis un seul poste (`Parametres > Planning > Calendrier Outlook`). Demande une fois
  l'autorisation Microsoft `Calendars.ReadWrite`.
- Planning : le repertoire des 3 dernieres annees est lu au demarrage ; un dossier plus ancien
  est retrouve depuis la fiche de son dossier (`Fiche dossier clients.xlsx`).

## 0.1.67

- Reprise de la version 0.1.66 (onglet `Planning`), dont la publication avait echoue sur une
  verification de types ; aucun changement fonctionnel.

## 0.1.66

- Nouvel onglet `Planning` : une ligne par employe ou sous-traitant, vues jour / semaine /
  mois a la demi-heure, horaires 06:30-12:00 et 13:00-16:30 (vendredi jusqu'a 12:00), feries
  GE et VD, sans samedi ni dimanche. Les taches se posent, s'etirent et se deplacent a la
  souris ; `Maj` + glisser ajoute une personne, `Ctrl` + glisser copie, `Suppr` retire la
  personne, `Ctrl+Z` annule. Zone `A planifier` partagee, ligne `Non affecte`, informations du
  dossier au survol et dans `Detail`, saisie rapide (`Ctrl+K`, par exemple
  `124 debit portail 1,5j KDU lun`), absences, impression A3.
- Planning : survoler une absence affiche son motif, ses dates, sa note et son auteur ; un
  double-clic ou le clic droit la modifie ou la supprime (toast `Annuler`), et
  `Equipe du planning > Absences` les liste toutes (a venir d'abord, filtre par personne).
  Fond bi-ton : un jour sur deux (vues jour et semaine) ou une semaine sur deux (vue mois)
  legerement teinte, jusque dans l'en-tete et a l'impression.
- `Parametres > Planning` : identite du poste (initiales, nom, poste) et equipe du planning.
  Stockage `Local (ce poste uniquement)`, `OneDrive (partage, recommande)` ou
  `SharePoint (autorisation administrateur requise)`.
- Planning partage dans OneDrive : un dossier `ProjectFlow Planning` du OneDrive du compte
  Microsoft connecte (cree au premier usage, nom modifiable), avec la meme connexion que le
  repertoire chantier, sans nouvelle autorisation. Tous les postes connectes au meme compte
  voient le meme planning, en 1 a 2 s quand l'onglet est affiche ; une modification faite
  entre-temps sur un autre poste n'est jamais ecrasee.
- `Copier le planning local vers OneDrive...` (dans `Parametres > Planning`) ajoute au
  dossier OneDrive le planning local du poste sans rien y remplacer ; peut etre relance sans
  risque. Outil equivalent pour l'administrateur : `tools/planning_poc/copy_to_onedrive.py`.
- Chaque `Sortie dossier` ajoute une carte « Fabrication » dans `A planifier`.
- Planning : `Equipe du planning > Types de tache` regle les types de tache partages (nom,
  couleur, mots-cles de la saisie rapide, ordre, ajout et suppression ; les taches d'un type
  supprime passent dans le type choisi). `Simplifier : Atelier / Montage / Autre` remplace les
  dix types detailles par trois et convertit les taches existantes en une seule etape
  annulable. Couleurs des barres, saisie rapide (`/atelier`), panneau `Detail`, clic droit
  `Type` et `A planifier` suivent la liste ; une tache d'un type supprime s'affiche avec le
  premier type.
- `Tout reinitialiser ProjectFlow...` conserve le planning enregistre sur le poste (taches,
  personnes, absences), comme les dossiers projets ; seuls ses reglages sont effaces.
- Planning : travail de nuit. La saisie rapide reconnait `nuit` et les heures du soir
  (`jeu 22h-5h`, `21:00-05:00`, `a 20h 3h`) ; la tache garde ses heures exactes et sa duree
  reelle, du lundi au jeudi soir seulement (18:00 a 06:30, jamais le vendredi soir ni le
  week-end). Case `Travail de nuit` dans `Detail`. Barre sombre avec une lune sur la colonne
  du soir en vues semaine et mois, vue jour sur 24 h, aussi a l'impression. Repos de 8 h
  hachure avant et apres chaque nuit, signale « Repos de 8 h non respecte » quand une autre
  tache y tombe ; les heures de nuit comptent dans la charge.
- Outil de mesure du Lot 0 dans `tools/planning_poc/` (voir `docs/planning-poc.md`).

## 0.1.65

- Un message d'erreur (par exemple apres une connexion Microsoft refusee) ne bloque plus
  les autres operations en cours : le repertoire ou le numero disponible qui chargeaient
  en meme temps se terminent normalement au lieu de rester bloques (vu sur macOS). Les
  messages et questions s'ouvrent maintenant juste apres l'etape en cours ; le journal et
  l'erreur dans le formulaire restent immediats.
- Planner : `Parametres > Microsoft Planner > Membres par defaut` choisit les membres
  assignes par defaut aux nouvelles taches (preselectionnes dans les formulaires). Le
  compte Microsoft connecte peut etre partage entre plusieurs postes ; sans membres par
  defaut, la tache reste assignee a ce compte comme avant.
- Le bouton `Ouvrir fiche` est elargi : la fleche du menu ne recouvre plus le texte.
- Impression des fiches sur macOS avec Microsoft Excel pour Mac : A4, ajustee a une page,
  nombre de copies. Si Excel refuse de changer d'imprimante, il imprime sur son imprimante
  actuelle, dont le nom est indique dans le journal. En cas d'echec, la fiche reste ouverte
  dans Excel pour l'imprimer avec Cmd+P.

## 0.1.64

- Connexion Microsoft bloquee 4 minutes sur certains reseaux (vu sur macOS) : quand le
  reseau annonce l'IPv6 sans le faire passer, chacune des 8 adresses IPv6 du serveur de
  connexion Microsoft attendait 30 s avant de passer a l'IPv4. ProjectFlow se connecte
  maintenant en IPv4 d'abord, 5 s au plus par adresse : la verification au demarrage et
  l'ouverture de la connexion repassent sous la seconde.

## 0.1.63

- Verification rapide de la connexion Microsoft au demarrage, sans navigateur (environ
  1 s, 10 s au maximum). Un bouton en haut de la fenetre indique le compte connecte, ou
  `Se connecter a Microsoft` en rouge : un clic ouvre directement la connexion.
- Une connexion Microsoft cassee ne bloque plus rien : les chargements (repertoire,
  suggestions, Planner, ouverture du repertoire) n'ouvrent plus jamais le navigateur et
  n'attendent plus jusqu'a 5 minutes. Ils indiquent tout de suite de se connecter.
- Les erreurs Microsoft courantes sont expliquees en francais (compte non autorise
  `AADSTS50105`, ancienne version `AADSTS50194`, compte hors Balz Metal, consentement).
- `Tout reinitialiser ProjectFlow...` (menu reglages, Parametres > Compte Microsoft,
  icone de la barre des taches) : efface la connexion Microsoft, tous les parametres, la
  cle Document Manager et les mises a jour telechargees, puis redemarre sur l'assistant
  de premier lancement. Les dossiers projets, le repertoire chantier et le journal sont
  conserves.
- Installateur Windows : option `Nouvelle installation : tout reinitialiser`. Il ferme
  aussi ProjectFlow avant d'installer, pour qu'une ancienne version restee dans la barre
  des taches ne continue pas de tourner.
- Le journal indique la version au demarrage.

## 0.1.62

- `Se reconnecter au compte Microsoft` ouvre la connexion tout de suite, sans enregistrer
  les parametres, sans basculer sur l'onglet Repertoire et sans le recharger. Le resultat
  (compte connecte ou erreur) s'affiche sous le bouton. Si la connexion est annulee, le
  compte actuel reste utilise.
- La fenetre « Connexion Microsoft » reste cliquable quand les Parametres sont ouverts.

## 0.1.61

- Connexion Microsoft : l'application Entra ProjectFlow Automator est passee en locataire
  unique (Balz Metal SA). ProjectFlow se connecte maintenant sur le locataire Balz Metal au
  lieu de `/common`, que Microsoft refusait (`AADSTS50194`). Les comptes deja connectes sur
  un poste restent valides.

## 0.1.60

- Planner : `Detecter` liste aussi les plans des groupes Microsoft 365 dont le compte est
  membre (le plan d'equipe n'apparaissait pas toujours, notamment sur macOS).
- Planner : le champ `Plan` accepte le lien du plan (Planner web, tasks.office.com ou
  onglet Teams) ; `Detecter` retrouve alors le plan et le selectionne.

## 0.1.59

- Nouvelle interface au style Industry (maquettes ProjectFlow, variante A) : en-tete avec
  logo, onglets Creation / Sortie / Repertoire, etiquette du repertoire, bouton
  « Projet rapide » et menu Parametres / mise a jour / a propos (plus de barre de menus).
- Creation projet en sections numerotees 01-04, colonne Chemins et Journal horodate,
  titre du projet en cours et bandeau de progression / succes / erreur.
- Sortie dossier avec etat vide, listes nom + taille + date et apercu photo encadre.
- Repertoire chantier : tableau epure, etiquette « Disponible », compteur de cellules
  modifiees avec Annuler ; « Enregistrer la ligne » n'est actif qu'apres une modification.
- Parametres en navigation laterale avec nouvelle section Apparence : mode Clair, Sombre
  ou Systeme et quatre palettes de neutres (Acier, Graphite, Papier, Ardoise), apercu
  immediat.
- Nouveau projet rapide et assistant de premier lancement redessines ; l'assistant
  ajoute une etape de verification des chemins.
- Polices Barlow / Barlow Condensed embarquees (licence OFL).

## 0.1.58

- Ne recree plus le dossier Outlook d'un projet archive. Avant de creer le dossier d'un
  projet absent de son emplacement habituel (`Annee/Projet`), ProjectFlow le cherche dans
  toute la boite, par exemple dans `00-Archives/2026`, et reutilise ce dossier tel quel.
  Les Elements supprimes et le Courrier indesirable sont ignores. A son emplacement
  habituel, le dossier est toujours renomme quand la designation change.
- S'applique a `Creer`, `Mettre a jour` et aux demandes de MailFlow Archivist.

## 0.1.57

- Ajoute le lien avec MailFlow Archivist. Quand MailFlow trouve des mails d'un projet
  sans dossier Outlook, il demande a ProjectFlow de le creer : ProjectFlow cherche le
  projet dans le repertoire chantier et cree le dossier avec l'arborescence Outlook de
  ses parametres, comme a la creation du projet. Un numero absent ou vide du
  repertoire n'est jamais cree.
- Cette demande tourne sans fenetre (`--mailflow-request` / `--mailflow-result`), a
  cote de l'instance deja ouverte, et n'ouvre jamais de page de connexion Microsoft :
  une session expiree est signalee pour se reconnecter depuis ProjectFlow.

## 0.1.56

- Affiche la fenetre `Connexion Microsoft` avant d'ouvrir le navigateur, et ouvre le
  navigateur sans jamais bloquer la connexion. Sur certains postes, l'ouverture du
  navigateur depuis un traitement en arriere-plan ne rendait pas la main : aucune page ni
  fenetre n'apparaissait et le repertoire chargeait indefiniment.
- `Se reconnecter au compte Microsoft` annule une connexion restee en attente et relance
  le chargement du repertoire, meme si un chargement precedent est encore bloque.
- Limite a 30 secondes les echanges reseau de la connexion Microsoft et a quelques
  minutes l'attente d'une autre connexion en cours. Journalise chaque etape.

## 0.1.55

- Ajoute l'impression de la fiche dossier. La fleche du bouton `Ouvrir fiche` propose
  `Imprimer fiche` (raccourci Ctrl+P). La case `Imprimer fiche`, juste avant les boutons
  `Creer` et `Mettre a jour`, lance l'impression une fois la fiche enregistree ; son etat est
  memorise.
- L'imprimante et le nombre de copies se choisissent a chaque impression ; la derniere
  imprimante utilisee est proposee. La fiche est toujours imprimee en A4, ajustee sur une page.
- L'impression passe par une instance Excel invisible et separee : la fiche est ouverte en
  lecture seule et n'est jamais modifiee, les fenetres Excel deja ouvertes ne sont pas
  touchees. Necessite Microsoft Excel sous Windows.

## 0.1.54

- La Description (designation du projet) de l'`ENS-100` est ecrite dans les proprietes de chaque
  configuration, et non plus au niveau fichier. Le marqueur `20XX-XXXX` est aussi remplace dans
  les proprietes de configuration. Un echec a cette etape est un avertissement : la copie est
  conservee.

## 0.1.53

- Corrige la verification apres le remplacement par SolidWorks : Document Manager relisait les
  anciennes fiches de composants et refusait a tort un assemblage correctement relie (constate
  dans SolidWorks sur la copie d'essai). La verification demande maintenant a SolidWorks ce que
  la copie reference (`GetDocumentDependencies2`, comme `Chercher les references`).

## 0.1.52

- Corrige l'assemblage copie reste lie aux pieces modeles : `ReplaceReference` de Document
  Manager ne modifie pas les composants d'un assemblage SolidWorks 2026 (verifie dans
  SolidWorks sur la copie d'essai). Les references sont maintenant remplacees par SolidWorks
  avec `ReplaceReferencedDocument`, sur l'assemblage ferme. Document Manager garde la copie,
  les proprietes et la verification. Une session SolidWorks ouverte est reutilisee ; sinon
  SolidWorks est demarre visible et laisse ouvert.
- `Tester` valide aussi ce remplacement dans son essai de copie, et signale un dossier d'essai
  encore ouvert dans SolidWorks.

## 0.1.51

- Assemblage encore lie aux modeles avec `liste : 0 ; composants : 3` : Document Manager ne
  listait aucune reference. La recherche des references inclut maintenant le dossier modele et
  le dossier de la copie, et le remplacement essaie aussi les variantes d'ecriture du chemin
  lu dans les composants.
- La verification apres enregistrement se fait dans une nouvelle session Document Manager, pour
  ne pas relire des donnees gardees en memoire. Le message d'erreur donne le chemin lu et
  s'il existe ; le journal note les chemins complets.
- `Tester` conserve la copie d'essai en cas d'echec (`%TEMP%\ProjectFlow-essai-CAO`) pour la
  controler dans SolidWorks.

## 0.1.50

- Corrige l'erreur `13` lors de la copie SolidWorks : Document Manager renvoie les composants
  d'un assemblage dans un tableau d'objets COM que comtypes ne sait pas convertir
  (`KeyError: 13`). Le tableau est maintenant decode directement.
- Lit les references de facon plus sure : option de recherche interrogee sur son interface
  (sinon le filtre pouvait etre ignore sans erreur), essai des methodes
  `GetAllExternalReferences4`, `2` puis de base avec deux filtres de recherche, et lecture des
  composants de chaque configuration. Une source en echec n'empeche plus l'autre d'etre lue.
- Verification finale renforcee : un assemblage dont les references ne peuvent pas etre relues
  apres enregistrement n'est pas conserve. Les messages nomment le type d'erreur et ce que
  chaque source a renvoye ; le journal note les references lues a chaque etape.
- Le bouton `Tester` des `Modèles CAO` fait maintenant un essai complet en arriere-plan : lecture
  des references de l'assemblage modele, puis copie reelle dans un dossier temporaire, liaison
  et verification, sans creer de projet.

## 0.1.49

- Sortie dossier : trouve `Plans\Plan d'exécution` avec son accent. Les plans d'execution
  sont de nouveau listes et le bouton `Parcourir` s'ouvre dans le vrai dossier des plans et
  des photos, quels que soient les accents ou la casse des noms de dossiers.

## 0.1.48

- Corrige l'assemblage copie encore relie aux pieces modeles : Document Manager pouvait
  renvoyer une liste de references vide. Les references sont maintenant lues aussi dans les
  composants de chaque configuration, et un assemblage ou une mise en plan dont aucune
  reference n'est lue n'est plus conserve (copie supprimee, erreur dans le journal). Les
  references lues sont journalisees.
- Sous-dossier CAO par defaut : `Plans\Plan d'exécution`. Un dossier existant est reutilise
  meme si les accents ou la casse different.

## 0.1.47

- Corrige Document Manager « Cette interface n'est pas prise en charge » (0x80004002) :
  ses objets n'acceptent pas l'appel generique de pywin32. ProjectFlow utilise maintenant
  comtypes et la bibliotheque de types de `swdocumentmgr.dll` pour appeler ses interfaces.

## 0.1.46

- Document Manager introuvable : le message donne maintenant la cause (DLL absente, presente
  mais non inscrite avec la commande `regsvr32` a lancer, inscription 32 bits seulement) et
  le code d'erreur COM, au lieu de « n'est pas installe ».
- Utilise aussi les ProgID versionnes de Document Manager (`SwDocumentMgr.SwDMClassFactory.NN`)
  quand seul l'un d'eux est inscrit.
- Ajoute le bouton `Tester` a cote de la cle Document Manager dans `Modèles CAO`.

## 0.1.45

- Ajoute les options `Ajouter arborescence SolidWorks` et `Ajouter modèle AutoCAD` dans la
  fenetre principale (cadre `Fichiers CAO`) et dans le formulaire rapide. Decochees par defaut,
  jamais memorisees, grisees avec une explication si le dossier modele manque. Elles copient
  les fichiers modeles `20XX-XXXX-*` en les renommant avec le numero du projet ou du
  sous-projet, sans jamais ecraser un fichier existant ; `Mettre a jour` ajoute seulement les
  fichiers manquants.
- SolidWorks : via SolidWorks Document Manager, sans lancer SolidWorks, l'assemblage copie est
  relie aux pieces du projet (references relues et verifiees : aucune ne doit rester vers les
  modeles) et les proprietes personnalisees `Projet`, `Client`, `Auteur`, `Description`
  (ENS-100) et `Révision` sont renseignees. Sans Document Manager, les assemblages ne sont pas
  copies et un avertissement s'affiche.
- Ajoute la section `Modèles CAO` des parametres : dossiers modeles SolidWorks et AutoCAD,
  sous-dossier de destination, noms des proprietes et cle Document Manager rangee dans le
  gestionnaire d'identifiants du systeme.
- Le journal et la confirmation de creation listent les fichiers CAO crees, ignores ou en
  erreur ; un echec CAO n'annule pas la creation du projet. Le mode demo fournit de faux
  modeles CAO.

## 0.1.44

- Corrige la connexion Microsoft de la 0.1.43 : le navigateur affichait
  « response_mode=query is not supported » et aucune connexion ni autorisation Planner
  n'aboutissait. La redirection utilise maintenant `form_post`, exige par MSAL 1.39.
  Le bouton `Annuler` de la fenetre de connexion interrompt bien l'attente.
- Enregistre la connexion Microsoft a un seul endroit. Le gestionnaire d'identifiants
  Windows refuse les donnees de plus d'environ 1280 caracteres ; une ancienne copie
  pouvait y rester et masquer la connexion en cours, qui etait alors perdue a chaque
  demarrage. Le fichier de secours est ecrit de facon atomique.
- Journalise la duree de chaque requete Microsoft et de chaque renouvellement de
  connexion, sans identifiant ni lien, pour diagnostiquer les postes lents.

## 0.1.43

- Affiche une fenetre `Connexion Microsoft` pendant la connexion, avec les boutons
  `Ouvrir la page de connexion`, `Copier le lien` et `Annuler`. La page est ouverte par
  Windows, y compris quand Edge tourne en arriere-plan, et la fenetre se ferme apres la
  connexion. Le delai de connexion passe a cinq minutes.
- Une seule connexion Microsoft a la fois pour le repertoire et Planner ; la seconde
  reutilise la connexion obtenue. Une autorisation supplementaire (Planner) reprend le
  compte deja connecte au lieu de redemander le choix du compte.
- Ne conserve que le compte Microsoft choisi lors de la connexion, pour ne plus utiliser
  un autre compte enregistre sur le poste sans acces au SharePoint.
- Limite les requetes Planner a 60 secondes : le chargement des membres ne tourne plus
  indefiniment. Les etapes de connexion sont journalisees, sans jeton.

## 0.1.42

- Renouvelle automatiquement la connexion Microsoft avant son expiration (environ une heure)
  et refait une seule fois une requete refusee pour jeton expire. Le repertoire SharePoint
  ne decroche plus apres une longue utilisation de l'application.
- Limite la connexion Microsoft dans le navigateur a trois minutes : une fenetre de
  connexion abandonnee ne bloque plus le chargement du repertoire. Les operations
  simultanees partagent un seul renouvellement de connexion.
- Ajoute dans les parametres le bouton `Se reconnecter au compte Microsoft` : il efface la
  connexion enregistree sur le poste, recree les connexions au repertoire et a Planner,
  puis ouvre le navigateur pour choisir le compte.

## 0.1.41

- Retablit le champ modifiable `Gere par` dans le formulaire principal et la creation rapide,
  a cote des initiales utilisateur. Le responsable est ecrit et relu en C6 ; les initiales
  des parametres restent en C9, pour les projets comme pour les sous-projets.
- Conserve le responsable saisi lors d'un changement d'initiales, et les initiales utilisateur
  lors de la reinitialisation du formulaire. Les dates B9/E2 gardent leur fonctionnement.

## 0.1.40

- Execute les copies de dossiers et les operations sur les fiches Excel en arriere-plan
  pour garder l'interface reactive, y compris dans Sortie dossier. Les acces aux fichiers
  sont serialises pour eviter les ecritures concurrentes.
- Regroupe les lectures simultanees du repertoire pour le tableau, le prochain numero et
  les suggestions clients. Ignore les reponses devenues obsoletes apres un changement de
  configuration ou de projet, sans conserver un ancien repertoire pour les lectures suivantes.
- Mutualise les chargements Planner entre le formulaire principal et la creation rapide,
  empeche les detections en double et ferme les connexions Microsoft apres utilisation.
- Conserve les choix Planner et les suggestions lors d'un changement de parametres sans
  rapport avec eux. Applique les nouveaux parametres Planner aux deux formulaires.
- Empeche les doubles creations et les lectures d'une fiche pendant son ecriture. A la
  fermeture, laisse finir les operations engagees avant de liberer les connexions et le
  verrou d'instance, sans rouvrir de dialogue de confirmation.

## 0.1.39

- Inscrit en B9 la date de creation du dossier au format JJ.MM.AAAA, meme lorsque le
  modele contient deja une ancienne date ou un libelle. Cette date reste conservee lors
  des mises a jour et des sorties dossier. E2 reste reservee a la date de sortie.

## 0.1.38

- Separe l'ouverture du repertoire dans Excel de ses modifications cloud : un fichier
  OneDrive synchronise peut etre choisi pour le bouton d'ouverture, sans changer la cible
  Microsoft Graph. Les liens cloud sont resolus vers le document puis ouverts dans Excel.
- Conserve la boite mail Outlook, le plan et la colonne Planner a la reouverture des
  parametres, y compris apres une detection vide, partielle ou en erreur.
- Ajoute les initiales utilisateur dans les parametres et les inscrit en C9 lors de la
  creation ou de la mise a jour d'une fiche, y compris pour les sous-projets.
- Reserve E2 a la date de sortie dossier : une nouvelle fiche ne reprend pas une ancienne
  date d'atelier du modele, et seule la copie de sortie recoit la date du jour.
- Masque les liens de partage et leurs identifiants encodes dans les nouveaux journaux.
  Voir `docs/repertoire-opening.md` pour l'ouverture Excel et le choix des droits du lien.

## 0.1.37

- Reconnait les bibliotheques SharePoint synchronisees, les comptes OneDrive deplaces et les
  liens cloud afin d'eviter toute reecriture locale du repertoire partage.
- Les lectures du repertoire local n'enregistrent plus le classeur. Les modifications utilisent
  une sauvegarde atomique avec controle de concurrence et de verrouillage Excel.
- Isole les sessions Excel cloud concurrentes et nettoie leur etat apres erreur ; les insertions
  ne sont plus rejouees aveuglement apres une erreur serveur.
- Ajoute une reconnexion explicite au repertoire dans les parametres et refuse les copies non
  fusionnees et les recherches cloud ambigues. Avec plusieurs comptes OneDrive sur le poste,
  un lien explicite est demande lors de la resolution initiale d'un chemin local.
  Voir `docs/repertoire-recovery.md` pour recuperer
  les changements deja en conflit ou repartir de l'original sans les recuperer.

## 0.1.36

- Republie les changements de `0.1.35` apres l'echec du controle Ruff dans GitHub Actions.
- Fige la version de Ruff utilisee en developpement et en CI afin d'eviter qu'une nouvelle regle
  publiee automatiquement bloque les prochaines releases.

## 0.1.35

- Corrige la fiche dossier : `Gere par` est renseigne en `C9`, la date de creation en `B9`,
  et la date d'atelier en `E2` reste reservee a la copie produite par `Sortie dossier`.
- Ajoute l'auto-completion des champs `Societe` et `Contact` depuis le repertoire chantier de
  l'annee selectionnee, dans le formulaire principal comme dans la creation rapide.
- Normalise les doublons de casse, d'accents et d'espaces, puis filtre les contacts selon la
  societe reconnue, tout en conservant la saisie libre pour les nouveaux clients.
- Ajoute dans l'onglet `Repertoire chantier` les actions `Charger le projet`,
  `Creer sous-projet` et `Dupliquer` vers le prochain numero principal disponible.
- Ajoute une suppression globale avec confirmation : les informations `B:E` sont effacees sans
  toucher au numero `A` ni aux colonnes comptables `F:L`, le dossier OneDrive est place dans la
  corbeille, et les dossiers Outlook et taches Planner correspondants sont supprimes.
- Lors de la suppression d'un projet principal, traite aussi ses sous-projets lies et refuse
  l'operation si le repertoire partage a change depuis son chargement.

## 0.1.34

- Isole les integrations Outlook et Planner lors de la creation ou de la mise a jour d'un projet :
  une erreur Outlook ne bloque plus la creation de la tache Planner.
- Affiche l'erreur de l'integration en echec dans les logs au lieu de terminer silencieusement
  la tache asynchrone de creation.

## 0.1.33

- Ajoute l'onglet `Sortie dossier` pour preparer une sortie complete par numero de projet.
- Repertorie les disponibilites de la fiche, du PDF de prise de cote, des photos et des plans,
  puis ouvre les dialogues `Parcourir` directement dans les bons sous-dossiers.
- Remplace la liste complete des photos par une liste des fichiers ajoutes manuellement et un
  apercu simple de la photo selectionnee.
- Remplace l'impression composite par un dossier horodate contenant une copie de chaque document
  selectionne, sans modifier les originaux ni melanger les formats A4/A3.
- Demande si l'utilisateur souhaite ouvrir le dossier de sortie juste apres sa creation.
- Complete la cellule `E2` des fiches avec `fiche d'atelier le JJ.MM.AAAA`, sans ajouter la date
  une seconde fois lors d'une mise a jour.
- Repare aussi `E2` lors de la recreation d'un projet existant, sans reecrire les informations
  deja presentes dans la fiche ni modifier `B9`.
- Ajoute l'onglet `Repertoire chantier` avec recherche par numero/client/contact/designation,
  defilement libre dans les anciennes lignes et positionnement initial autour de la prochaine
  ligne disponible.
- Permet de modifier directement les colonnes ProjectFlow `A:E` avec verification de conflit
  avant ecriture. Les colonnes comptables `F:L` restent hors du modele et ne sont jamais reecrites.
- Ajoute `Mettre à jour le projet` dans cet onglet : après confirmation, la fiche et le répertoire
  sont mis à jour, puis Outlook, Planner et l'épinglage configurés sont réappliqués sans doublon.
- Surligne les cellules modifiées dans le tableau et retire la surbrillance après application
  de la modification.

## 0.1.32

- Supprime le timeout applicatif de 30 secondes sur les appels Microsoft Graph et passe
  explicitement le flux de connexion Microsoft en attente illimitee.
- Ajoute un bouton `Ouvrir dossier` dans la barre d'actions du formulaire principal.

## 0.1.31

- `Charger` et `Ouvrir fiche` retrouvent aussi les fiches rangees dans un sous-dossier
  numerote, par exemple `2026-5093/2026-5093/` ou `2026-5093/2026-5093-2/`.
- Le formulaire Planner charge automatiquement les colonnes et les membres en arriere-plan
  quand l'utilisateur active Planner ou interagit avec la selection.

## 0.1.30

- `Mettre a jour` reapplique maintenant les integrations selectionnees sans doublon.
- Les sous-projets peuvent creer ou mettre a jour leur propre tache Planner, sans creation Outlook.
- Outlook Windows reutilise et renomme le dossier projet existant si seule la designation change.

## 0.1.29

- Corrige l'affichage des membres Planner en ajoutant `User.ReadBasic.All`.
- Affiche une erreur claire si Microsoft Graph ne renvoie que les identifiants techniques des membres.
- Garde la confirmation de creation rapide ouverte apres `Ouvrir fiche` ou `Ouvrir repertoire`.
- Corrige le clic simple sur l'icone macOS pour ouvrir uniquement le formulaire rapide, sans afficher le menu.

## 0.1.28

- Ajoute la selection Planner directement dans le formulaire principal et le menu rapide.
- Permet de choisir la colonne Planner, un ou plusieurs membres assignes et une echeance par projet.
- Garde l'echeance Planner desactivee par defaut pour chaque nouvelle creation.
- Met a jour les taches Planner existantes sans doublon en appliquant la colonne et les assignations choisies.
- Remplace le droit Planner `Group.Read.All` par `GroupMember.Read.All` pour lister les membres du plan.

## 0.1.27

- Republie les corrections de `0.1.26` apres un echec GitHub Actions du job de publication.
- Garde la creation depuis le menu rapide dans le flux rapide, sans ouvrir la fenetre principale.
- Ajoute une confirmation rapide avec `Ouvrir fiche`, `Ouvrir repertoire`, `Modifier` et `Suivant`.
- Demande `Group.Read.All` pour Planner et charge les colonnes via l'endpoint officiel du plan.

## 0.1.26

- Republie les corrections de `0.1.25` apres un echec du runner GitHub macOS au checkout.
- Garde la creation depuis le menu rapide dans le flux rapide, sans ouvrir la fenetre principale.
- Ajoute une confirmation rapide avec `Ouvrir fiche`, `Ouvrir repertoire`, `Modifier` et `Suivant`.
- Demande `Group.Read.All` pour Planner et charge les colonnes via l'endpoint officiel du plan.

## 0.1.25

- Garde la creation depuis le menu rapide dans le flux rapide, sans ouvrir la fenetre principale.
- Ajoute une confirmation rapide avec `Ouvrir fiche`, `Ouvrir repertoire`, `Modifier` et `Suivant`.
- Demande `Group.Read.All` pour Planner et charge les colonnes via l'endpoint officiel du plan.

## 0.1.24

- Remplace le logo ProjectFlow et regenere les icones Windows/macOS aux formats natifs.
- Libere correctement les fichiers Excel de fiche dossier apres creation, mise a jour ou lecture.

## 0.1.23

- Decouple les droits Microsoft du repertoire OneDrive et de Planner pour ne plus bloquer le
  repertoire tant que Planner n'est pas autorise.
- Ajoute un connecteur macOS pour creer l'arborescence dans l'application native Mail.
- Ajoute l'entitlement macOS Apple Events necessaire au pilotage de Mail dans l'app signee.

## 0.1.22

- Ajoute l'integration Microsoft Planner optionnelle.
- Permet de detecter les plans et les colonnes Planner dans les parametres.
- Cree ou met a jour une tache Planner par projet principal, sans doublon, assignee a l'utilisateur connecte.

## 0.1.21

- Empeche l'ouverture de plusieurs mini-formulaires rapides depuis l'icone ProjectFlow.
- Empeche le lancement simultane de plusieurs instances de ProjectFlow.
- La deuxieme ouverture de l'application renvoie vers la fenetre deja ouverte.

## 0.1.20

- Ouvre le mini-formulaire rapide au clic simple sur l'icone ProjectFlow.
- Ajoute une fleche dans `Nouveau projet rapide` pour basculer vers la fenetre complete.
- Ajoute `Suivant disponible` dans le mini-formulaire rapide.

## 0.1.19

- Ajoute une icone de zone de notification Windows / barre des menus macOS.
- Ajoute un mini-formulaire `Nouveau projet rapide` accessible depuis cette icone.
- Garde ProjectFlow actif en arriere-plan quand la fenetre principale est fermee.

## 0.1.18

- Ajoute un vrai installateur Windows par utilisateur avec Inno Setup.
- Securise les mises a jour par verification SHA256 avant installation.
- Remplace la mise a jour Windows par copie d'executable par le lancement de l'installateur.

## 0.1.17

- Embarque le Client ID Microsoft public par defaut pour eviter une release macOS sans connecteur Graph.
- Ameliore l'affichage macOS des chemins longs avec une troncature au milieu et le chemin complet en infobulle.
- Stabilise la hauteur des sections du formulaire pour eviter les grands espaces verticaux sur macOS.
- Remplace les icones Windows, macOS et Qt par le nouveau logo ProjectFlow.

## 0.1.16

- Ajoute l'ecriture cloud directe du repertoire chantier OneDrive via Microsoft Graph Excel.
- Ajoute un bouton `Ouvrir repertoire` dans la barre d'actions.
- Demande `Files.ReadWrite.All` pour acceder aux repertoires synchronises via raccourcis ou bibliotheques partagees.
- Refuse l'ecriture locale dans un fichier OneDrive synchronise quand le connecteur cloud n'est pas embarque.
- Ajoute une connexion Microsoft silencieuse apres le premier login, avec cache token local.
- Conserve la logique de securite: ProjectFlow n'ecrit que `A:E` et nettoie la ligne inseree `A:L` avant un sous-projet.
- Corrige l'insertion des sous-projets dans les tableaux Excel structures via l'API `tables/.../rows/add`.

## 0.1.15

- Version de secours: retour au comportement applicatif de `0.1.9`.
- Retire les changements experimentaux de synchronisation automatique du repertoire chantier.
- Retire le moteur Excel COM ajoute apres `0.1.9`.
- Retire les modifications de mise a jour introduites apres `0.1.9`.
- Conserve les protections critiques de `0.1.9` sur les colonnes comptables `F:L`.

## 0.1.9

- Corrige un risque critique de duplication des colonnes comptables `F:L` lors de la creation d'un sous-projet.
- Verrouille le repertoire chantier: ProjectFlow n'ecrit plus jamais au-dela de `A:E`.
- Insere les sous-projets comme lignes entieres pour conserver l'alignement du tableau `A:L`, puis laisse `F:L` vides sur la nouvelle ligne.
- Ajoute des tests anti-regression garantissant que les valeurs comptables existantes en `F:L` restent intactes.

## 0.1.8

- Corrige le remplissage du repertoire chantier: date en colonne B, societe en colonne C, contact en colonne D et designation en colonne E.
- Ne renseigne plus la localisation dans le repertoire chantier; elle reste uniquement dans la fiche projet.
- Ajoute la date du jour au repertoire pour les projets et sous-projets.
- Renomme les dossiers Outlook projet avec la designation, par exemple `2026-4995 (Escalier)`.
- Affiche les notes de version dans la fenetre de mise a jour.
- Ameliore le DMG macOS avec un raccourci Applications pour installer par glisser-deposer.

## 0.1.0

- Initialisation du socle ProjectFlow Automator.
