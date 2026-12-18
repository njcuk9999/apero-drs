#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Language entries owned by the APERO reduction interface."""
from aperocore.drs_lang import drs_lang_list
from apero_ri.base import base


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.lang.tables.ari_text'
__PACKAGE__ = base.__PACKAGE__
__INSTRUMENT__ = 'None'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__
langlist = drs_lang_list.LanguageList(__NAME__)

SSH_MACHINE_UI_TEXT = dict(
    ssh_key_unreadable=(
        'The local private key is missing, encrypted or unreadable. '
        'Import a usable key or generate a dedicated key.',
        'La clé privée locale est absente, chiffrée ou illisible. '
        'Importez une clé utilisable ou générez une clé dédiée.',
        'La clave privada local falta, está cifrada o es ilegible. '
        'Importe una clave utilizable o genere una clave dedicada.'),
    ssh_key_exists=('A local key already exists; it was not overwritten.',
                    'Une clé locale existe déjà ; elle est conservée.',
                    'Ya existe una clave local; no se ha sobrescrito.'),
    ssh_invalid_jump=('Select existing jump machines without a cycle.',
                      'Choisissez des machines de rebond sans cycle.',
                      'Seleccione máquinas de salto existentes sin ciclos.'),
    ssh_invalid_name=('Use letters, numbers, underscores or hyphens.',
                      'Utilisez lettres, chiffres, tirets ou soulignements.',
                      'Use letras, números, guiones o guiones bajos.'),
    ssh_invalid_destination=('Enter a valid hostname and remote username.',
                             'Indiquez un hôte et un utilisateur valides.',
                             'Introduzca un host y usuario remoto válidos.'),
    ssh_invalid_port=('SSH port must be between 1 and 65535.',
                      'Le port SSH doit être compris entre 1 et 65535.',
                      'El puerto SSH debe estar entre 1 y 65535.'),
    ssh_connection_required=('Select a machine in Manage SSH first.',
                             'Choisissez une machine dans Gérer SSH.',
                             'Seleccione una máquina en Gestionar SSH.'),
    ssh_migration_proxy=(
        'This custom proxy needs manual configuration; nothing was imported.',
        'Ce proxy personnalisé exige une configuration manuelle.',
        'Este proxy personalizado requiere configuración manual.'),
    ssh_migration_failed=('Could not resolve the existing SSH setup.',
                          'Impossible de résoudre la configuration SSH.',
                          'No se pudo resolver la configuración SSH.'),
    ssh_https_required=(
        'HTTPS is required for credentials or interactive SSH. Choose Manual '
        'setup commands to run the same steps in server terminals.',
        'HTTPS est requis pour les identifiants ou SSH interactif. Choisissez '
        'Commandes de configuration manuelle pour exécuter les mêmes étapes.',
        'Se requiere HTTPS para credenciales o SSH interactivo. Elija Comandos '
        'de configuración manual para ejecutar los mismos pasos.'),
    ssh_session_forbidden=('This SSH session belongs to another administrator.',
                            'Cette session SSH appartient à un autre compte.',
                            'Esta sesión SSH pertenece a otro administrador.'),
    ssh_operation_failed=(
        'SSH operation failed. Check local setup and tools.',
        'Échec SSH. Vérifiez la configuration et les outils.',
        'Falló SSH. Revise la configuración y herramientas.'),
    ssh_master_required=('Enable interactive login reuse for this machine.',
                          'Activez la réutilisation de connexion interactive.',
                          'Active la reutilización del acceso interactivo.'),
    ssh_absolute_mount_required=('Choose an absolute local mount directory.',
                                  'Choisissez un dossier de montage absolu.',
                                  'Elija un directorio de montaje absoluto.'),
    ssh_forbidden=('Permission denied.', 'Accès refusé.', 'Acceso denegado.'),
    ssh_login_required=('Login required.', 'Connexion requise.',
                        'Se requiere iniciar sesión.'),
    ssh_invalid_request=('Invalid request.', 'Requête invalide.',
                         'Solicitud no válida.'),
    ssh_post_required=('POST request required.', 'Requête POST requise.',
                       'Se requiere una solicitud POST.'),
    ssh_invalid_action=('Unknown SSH action.', 'Action SSH inconnue.',
                         'Acción SSH desconocida.'),
    NEEDS_KEY=('Needs local key', 'Clé locale requise', 'Falta clave local'),
    NOT_TESTED=('Not tested on this server', 'Non testé sur ce serveur',
                'Sin probar en este servidor'),
    PASSED=('Passed', 'Réussi', 'Correcto'),
    FAILED=('Failed', 'Échec', 'Falló'),
    SERVER=('ARI server', 'Serveur ARI', 'Servidor ARI'),
    MANUAL=('Manual setup commands', 'Commandes de configuration manuelle',
            'Comandos de configuración manual'),
    MANUAL_INTRO=(
        'Complete one machine at a time, starting with the first jump '
        'machine. Every command below names where it must run. Do not copy '
        'private keys.',
        'Terminez une machine à la fois, en commençant par le premier saut. '
        'Chaque commande indique où l’exécuter. Ne copiez aucune clé privée.',
        'Complete una máquina a la vez, empezando por el primer salto. Cada '
        'comando indica dónde ejecutarse. No copie claves privadas.'),
    MANUAL_ROUTE=('Connection route', 'Chemin de connexion',
                  'Ruta de conexión'),
    MANUAL_MACHINE=('Machine', 'Machine', 'Máquina'),
    MANUAL_RUN_ARI=('Run in a terminal on the ARI server as',
                    'Exécuter sur le serveur ARI en tant que',
                    'Ejecutar en el servidor ARI como'),
    MANUAL_RUN_REMOTE=('Run in a terminal on the remote machine as',
                       'Exécuter sur la machine distante en tant que',
                       'Ejecutar en la máquina remota como'),
    MANUAL_TRUST=('1. Verify and trust this host identity',
                  '1. Vérifier et approuver cette identité',
                  '1. Verificar y confiar en esta identidad'),
    MANUAL_AUTHORIZE=('2A. Install the public key from ARI',
                      '2A. Installer la clé publique depuis ARI',
                      '2A. Instalar la clave pública desde ARI'),
    MANUAL_REMOTE_AUTHORIZE=(
        '2B. Alternative: authorize through an existing remote login',
        '2B. Alternative : autoriser depuis une connexion distante existante',
        '2B. Alternativa: autorizar mediante un acceso remoto existente'),
    MANUAL_MASTER=('Optional: start reusable password or MFA login',
                   'Option : ouvrir une connexion réutilisable, mot de passe '
                   'ou MFA',
                   'Opcional: iniciar un acceso reutilizable con contraseña '
                   'o MFA'),
    MANUAL_TEST=('3. Test unattended access',
                 '3. Tester l’accès sans interaction',
                 '3. Probar el acceso desatendido'),
    MANUAL_COPY=('Copy command', 'Copier la commande', 'Copiar comando'),
    MANUAL_COPY_FAILED=(
        'Copy failed. Select the command text and copy it manually.',
        'La copie a échoué. Sélectionnez la commande et copiez-la '
        'manuellement.',
        'No se pudo copiar. Seleccione el texto y cópielo manualmente.'),
    EDIT=('Edit', 'Modifier', 'Editar'),
    SETUP=('Set up', 'Configurer', 'Configurar'),
    TEST=('Test', 'Tester', 'Probar'),
    LINK=('Link machine', 'Associer une machine', 'Vincular máquina'),
    GENERATE=('Create a new key on ARI', 'Créer une clé sur ARI',
              'Crear una clave en ARI'),
    TRUST=('Verify the remote host from ARI', 'Vérifier l’hôte depuis ARI',
           'Verificar el host remoto desde ARI'),
    AUTHORIZE=('Install ARI public key on the remote account',
               'Installer la clé publique ARI sur le compte distant',
               'Instalar la clave pública de ARI en la cuenta remota'),
    MASTER=('Start a reusable login session on ARI',
            'Ouvrir une session réutilisable sur ARI',
            'Iniciar una sesión reutilizable en ARI'),
    REPLACE_KEY_CONFIRM=(
        'Replace the managed key on this ARI server? The remote account '
        'may need to authorize the new public key.',
        'Remplacer la clé gérée sur ce serveur ARI ? Le compte distant '
        'peut devoir autoriser la nouvelle clé publique.',
        '¿Reemplazar la clave gestionada en este servidor ARI? La cuenta '
        'remota puede necesitar autorizar la nueva clave pública.'),
    TEST_BATCH=('Test access from ARI without prompts',
                'Tester l’accès depuis ARI sans invite',
                'Probar acceso desde ARI sin preguntas'),
    SERVER_KEY_LOADING=('Looking for keys on the ARI server...',
                         'Recherche de clés sur le serveur ARI...',
                         'Buscando claves en el servidor ARI...'),
    SERVER_KEY_NONE=('No private keys found in the ARI account SSH folders.',
                      'Aucune clé privée trouvée dans les dossiers SSH ARI.',
                      'No hay claves privadas en las carpetas SSH de ARI.'),
    KEY_INVALID=('The existing ARI key is unreadable. Reuse a valid server '
                 'key or import a replacement; it will not be overwritten '
                 'by key generation.',
                 'La clé ARI est illisible. Réutilisez une clé valide ou '
                 'importez un remplacement ; la génération ne l’écrase pas.',
                 'La clave de ARI es ilegible. Reutilice una válida o '
                 'importe otra; la generación no la sobrescribe.'),
    INTERACTIVE_DONE=('Interactive login finished. Run the final test to '
                      'confirm that ARI can connect without prompts.',
                      'Connexion interactive terminée. Lancez le test final '
                      'pour vérifier l’accès ARI sans invite.',
                      'Acceso interactivo finalizado. Ejecute la prueba '
                      'final para verificar acceso de ARI sin preguntas.'),
    ssh_server_key_invalid=(
        'Select an owned private-key file in the ARI account SSH or ARI '
        'key directories. Public-key files are not private credentials.',
        'Choisissez une clé privée appartenant au compte ARI dans ses '
        'dossiers SSH ou de clés ARI.',
        'Seleccione una clave privada de la cuenta ARI en sus carpetas '
        'SSH o de claves ARI.'),
    REMOTE=('Run on remote machine as', 'Exécuter sur la machine distante :',
            'Ejecutar en la máquina remota como'),
    KEY_FIRST=('Generate or import a local key first.',
               'Générez ou importez une clé locale.',
               'Primero genere o importe una clave local.'),
    TESTING=('Testing', 'Test en cours', 'Probando'),
    EXIT=('Exit status', 'Code de sortie', 'Código de salida'),
    VERBOSE_LOG=('Verbose log', 'Journal détaillé', 'Registro detallado'),
    CONTINUE=('Continue', 'Continuer', 'Continuar'),
    FINISH=('Close setup', 'Fermer la configuration', 'Cerrar configuración'),
    KEY_KEEP_HELP=(
        'ARI already has a readable private key at the path below. '
        'You do not need to create or upload another one. Keep this key '
        'and choose Continue to check the remote server identity.',
        'ARI possède déjà une clé privée lisible au chemin indiqué. '
        'Inutile d’en créer ou transférer une autre. Conservez-la et '
        'continuez pour vérifier l’identité du serveur distant.',
        'ARI ya tiene una clave privada legible en la ruta indicada. '
        'No necesita crear ni subir otra. Consérvela y continúe para '
        'verificar la identidad del servidor remoto.'),
    KEY_CREATE_HELP=(
        'This ARI server has no managed key for this machine yet. '
        'Create a new key on ARI, or reuse an existing server-side key '
        'below. The create action runs ssh-keygen on ARI, not in your browser.',
        'Ce serveur ARI ne possède pas encore de clé pour cette machine. '
        'Créez une clé sur ARI ou réutilisez une clé du serveur. '
        'La création lance ssh-keygen sur ARI, pas dans le navigateur.',
        'Este servidor ARI aún no tiene clave para esta máquina. Cree '
        'una clave en ARI o reutilice una existente en el servidor. '
        'La creación ejecuta ssh-keygen en ARI, no en el navegador.'),
    KEY_REPAIR_HELP=(
        'A managed key exists, but ARI cannot read it for unattended '
        'login. Reuse a valid server-side key below or deliberately '
        'import a replacement. Key generation will not overwrite it.',
        'Une clé existe, mais ARI ne peut pas la lire sans intervention. '
        'Réutilisez une clé valide ou importez un remplacement. '
        'La génération ne l’écrasera pas.',
        'Existe una clave, pero ARI no puede leerla para acceso automático. '
        'Reutilice una válida o importe otra deliberadamente. '
        'La generación no la sobrescribirá.'),
    ADD_MANUAL=('Add new machine manually', 'Ajouter une machine manuellement',
                'Añadir una máquina manualmente'),
    LOADING_ALIASES=('Reading SSH config aliases...',
                     'Lecture des alias de configuration SSH...',
                     'Leyendo alias de configuración SSH...'),
    NO_ALIASES=('No importable SSH aliases were found on this ARI server.',
                'Aucun alias SSH importable trouvé sur ce serveur ARI.',
                'No se encontraron alias SSH importables en este servidor.'),
    KEY_READY=('Local key is readable.', 'La clé locale est lisible.',
               'La clave local es legible.'),
    JUMP_FIRST=('Set up the jump machine first',
                'Configurer la machine de rebond en premier',
                'Configure primero la máquina de salto'),
    MOUNTS=('Mounts', 'Montages', 'Montajes'),
    DATABASES=('Database tunnels', 'Tunnels de base de données',
               'Túneles de base de datos'),
    QUEUES=('Queues', 'Files', 'Colas'),
    MACHINE_PENDING=(
        'Open Manage SSH to configure and test this machine on this server.',
        'Ouvrez Gérer SSH pour configurer et tester cette machine ici.',
        'Abra Gestionar SSH para configurar y probar esta máquina aquí.'),
    QUEUE_PORT_PENDING=('Choose a free local queue forwarding port.',
                         'Choisissez un port local libre pour la file.',
                         'Elija un puerto local libre para la cola.'),
    DELETE=('Delete', 'Supprimer', 'Eliminar'),
    ssh_machine_in_use=(
        'This machine is still linked to consumers or jump machines.',
        'Cette machine est encore associée à des services ou rebonds.',
        'Esta máquina sigue vinculada a servicios o máquinas de salto.'),
    ssh_test_busy=('A connection test is already running. Try again shortly.',
                    'Un test de connexion est déjà en cours. Réessayez.',
                    'Ya hay una prueba de conexión en curso. Reintente.'),
)
for ssh_label, ssh_translations in SSH_MACHINE_UI_TEXT.items():
    item = langlist.create('SSH_MACHINE_' + ssh_label, kind='text')
    for language, translation in zip(('ENG', 'FR', 'ES'), ssh_translations):
        item.value[language] = translation
    item.arguments = 'None'
    item.comment = 'ARI central SSH machine administration and diagnostics'
    langlist.add(item)

PROFILE_EDITOR_UI_TEXT = dict(
    ADVANCED=('Advanced', 'Avancé', 'Avanzado'),
    INSTRUMENT_HINT=('Choose where this profile will be saved.',
                     'Choisir où enregistrer ce profil.',
                     'Elija dónde guardar este perfil.'),
    REPLACE=('Replace', 'Remplacer', 'Reemplazar'),
    WITH=('With', 'Par', 'Por'),
    ACCEPT=('Apply changes', 'Appliquer les modifications', 'Aplicar cambios'),
    CANCEL=('Cancel', 'Annuler', 'Cancelar'),
    REPLACE_TITLE=('Replace data paths', 'Remplacer les chemins de données',
                   'Reemplazar rutas de datos'),
    PREVIEW=('Preview changes', 'Aperçu des modifications',
             'Vista previa de los cambios'),
    BEFORE=('Before', 'Avant', 'Antes'),
    AFTER=('After', 'Après', 'Después'),
    PATHS_TO_UPDATE=('Paths to update', 'Chemins à modifier',
                     'Rutas que se actualizarán'),
    NO_CHANGES=('No paths match this replacement.',
                'Aucun chemin ne correspond à ce remplacement.',
                'Ninguna ruta coincide con este reemplazo.'),
    PREVIEW_STALE=('Paths changed. Preview again before applying.',
                   'Les chemins ont changé. Actualisez l’aperçu.',
                   'Las rutas cambiaron. Actualice la vista previa.'),
    CONFIRM_HINT=('Review each change below, then apply to the form.',
                  'Vérifiez chaque modification, puis appliquez au formulaire.',
                  'Revise cada cambio y aplíquelo al formulario.'),
    REPLACE_HINT=('Replace literal text in data paths only; save to persist.',
                  'Remplacer le texte des chemins, puis enregistrer.',
                  'Reemplazar texto solo en rutas; guardar para conservar.'),
    FIND_REQUIRED=('Enter the text to replace.',
                   'Saisissez le texte à remplacer.',
                   'Introduzca el texto que desea reemplazar.'),
    CREATE_DIRS=(
        'Create missing directories when testing (including parents)',
        'Créer les dossiers manquants au test (y compris les parents)',
        'Crear directorios al probar (incluidos los padres)'),
    CREATE_FAILED=('Could not create directory',
                   'Impossible de créer le dossier',
                   'No se pudo crear el directorio'),
    DIR_ONLY=('Only directories can be created.',
              'Seuls les dossiers peuvent être créés.',
              'Solo se pueden crear directorios.'),
    REFRESH_TABLES=('Refresh from profile name',
                    'Actualiser depuis le nom du profil',
                    'Actualizar desde el nombre del perfil'),
    REFRESH_HINT=('Reset table filters and selections using the profile name.',
                  'Réinitialiser les filtres et tables avec le nom du profil.',
                  'Restablecer filtros y tablas con el nombre del perfil.'),
    RESOLVE=('Attempt to resolve APERO profile',
             'Tenter de résoudre le profil APERO',
             'Intentar resolver el perfil APERO'),
    RESOLVE_DIRECTORY=('ARI-local DRS_UCONFIG directory',
                       'Répertoire DRS_UCONFIG local à ARI',
                       'Directorio DRS_UCONFIG local de ARI'),
    RESOLVE_ARI=('ARI-local path', 'Chemin local à ARI', 'Ruta local de ARI'),
    RESOLVE_APERO=('APERO-local path', 'Chemin local à APERO',
                   'Ruta local de APERO'),
    RESOLVE_ADD=('Add mapping', 'Ajouter une correspondance',
                 'Añadir correspondencia'),
    RESOLVE_MOUNT=('Start with an SSHFS mount',
                   'Commencer avec un montage SSHFS',
                   'Empezar con un montaje SSHFS'),
    RESOLVE_MOUNT_NONE=('Select a mount', 'Choisir un montage',
                        'Seleccione un montaje'),
    RESOLVE_REMOVE=('Remove mapping', 'Supprimer la correspondance',
                    'Eliminar correspondencia'),
    RESOLVE_BROWSE=('Browse directories', 'Parcourir les répertoires',
                    'Explorar directorios'),
    RESOLVE_APPLY=('Auto fill', 'Remplir automatiquement',
                   'Completar automáticamente'),
    RESOLVE_QUEUE=('Queue host uses the mapped APERO path',
                   'La file utilise le chemin APERO correspondant',
                   'La cola usa la ruta APERO correspondiente'),
    RESOLVE_UNMAPPED=('Unmapped paths', 'Chemins sans correspondance',
                      'Rutas sin correspondencia'),
    RESOLVE_DB=('Select a database definition and test all sections.',
                'Choisissez une base de données et testez chaque section.',
                'Seleccione una base de datos y pruebe cada sección.'),
    RESOLVE_HOST=('APERO database host', 'Hôte de base APERO',
                  'Servidor de base APERO'),
    RESOLVE_SERVER=('Reduction server suggestion (verify)',
                    'Serveur de réduction suggéré (à vérifier)',
                    'Servidor de reducción sugerido (verificar)'),
    RESOLVE_MISMATCH=('The profile instrument does not match this tab.',
                      'L’instrument du profil ne correspond pas à cet onglet.',
                      'El instrumento no coincide con esta pestaña.'),
    RESOLVE_ERROR=('Could not resolve the profile; check the paths and files.',
                   'Résolution impossible ; vérifiez les chemins et fichiers.',
                   'No se pudo resolver el perfil; revise rutas y archivos.'),
    RESOLVE_UNMAPPED_CONFIG=(
        'Map the DRS_UCONFIG directory before continuing.',
        'Associez le répertoire DRS_UCONFIG.',
        'Asocie el directorio DRS_UCONFIG.'),
    RESOLVE_MAPPING_ERROR=('Both mapping paths must be absolute.',
                           'Les deux chemins doivent être absolus.',
                           'Ambas rutas deben ser absolutas.'),
)
for label, translations in PROFILE_EDITOR_UI_TEXT.items():
    item = langlist.create('PROFILE_EDITOR_' + label, kind='text')
    for language, translation in zip(('ENG', 'FR', 'ES'), translations):
        item.value[language] = translation
    item.arguments = 'None'
    item.comment = 'ARI APERO profile table refresh and data path editor'
    langlist.add(item)

async_task_labels = dict(
    TASKS=('Tasks', 'Tâches', 'Tareas'),
    INSTRUMENT=('Instrument', 'Instrument', 'Instrumento'),
    PROFILE=('APERO profile', 'Profil APERO', 'Perfil APERO'),
    ALL=('All', 'Tous', 'Todos'),
    GLOBAL=('Global', 'Global', 'Global'),
    DEFAULTS=('Parallel defaults', 'Valeurs parallèles par défaut',
              'Valores paralelos predeterminados'),
    NCORES=('NCORES', 'NCORES', 'NCORES'),
    BACKEND=('Parallel backend', 'Moteur parallèle', 'Motor paralelo'),
    START=('Process start method', 'Démarrage des processus',
           'Inicio de procesos'),
    SET_DEFAULTS=('Set by default', 'Définir par défaut',
                  'Establecer por defecto'),
    UPDATE_ALL=('Update all tasks', 'Mettre à jour toutes les tâches',
                'Actualizar todas las tareas'),
    OVERRIDE=('Override parallel defaults', 'Remplacer les valeurs par défaut',
              'Reemplazar valores predeterminados'),
    INVALID=('Invalid parallel settings.', 'Paramètres parallèles invalides.',
             'Configuración paralela no válida.'),
    SAVED=('Parallel settings saved.', 'Paramètres parallèles enregistrés.',
           'Configuración paralela guardada.'),
    LAST_RUN=('Last run', 'Dernière exécution', 'Última ejecución'),
    AUTOMATIC=('Pre-computed, otherwise server', 'Pré-calculé, sinon serveur',
               'Precalculado, o servidor'),
    TIMEOUT=('Task list request timed out.',
             'Délai dépassé lors du chargement des tâches.',
             'Se agotó el tiempo de espera al cargar las tareas.'),
)
for label, translations in async_task_labels.items():
    item = langlist.create('ASYNC_TASKS_' + label, kind='text')
    for language, translation in zip(('ENG', 'FR', 'ES'), translations):
        item.value[language] = translation
    item.arguments = 'None'
    item.comment = 'ARI async task dashboard and parallel management'
    langlist.add(item)

AWARDS_UI_TEXT = [
    ('TITLE', 'Awards', 'Récompenses', 'Premios'),
    ('SUMMARY', 'Your awards', 'Vos récompenses', 'Tus premios'),
    ('RANK', 'Rank', 'Classement', 'Posición'),
    ('UNRANKED', 'Unranked', 'Non classé', 'Sin clasificación'),
    ('UNAVAILABLE', 'Awards are temporarily unavailable.',
     'Les récompenses sont temporairement indisponibles.',
     'Los premios no están disponibles temporalmente.'),
    ('ACTIVE_USERS', 'Most active users', 'Utilisateurs les plus actifs',
     'Usuarios más activos'),
    ('ACTIVE_DAYS', 'Active days', 'Jours actifs', 'Días activos'),
    ('MONITORS', 'Instrument monitors', 'Moniteurs par instrument',
     'Monitores por instrumento'),
    ('DOWNLOADS', 'Downloads', 'Téléchargements', 'Descargas'),
    ('BYTES', 'Download volume', 'Volume téléchargé', 'Volumen descargado'),
    ('FILES', 'Files downloaded', 'Fichiers téléchargés',
     'Archivos descargados'),
    ('SERVICE', 'Service and issues', 'Service et problèmes',
     'Servicio e incidencias'),
    ('HOURS', 'Total hours', 'Heures totales', 'Horas totales'),
    ('ISSUES', 'Issues resolved', 'Problèmes résolus',
     'Incidencias resueltas'),
    ('USERNAME', 'Username', "Nom d'utilisateur", 'Usuario'),
    ('NAME', 'Name', 'Nom', 'Nombre'),
    ('FILTER', 'Filter', 'Filtrer', 'Filtrar'),
    ('ROWS', 'Rows per page', 'Lignes par page', 'Filas por página'),
    ('PAGE', 'Page', 'Page', 'Página'),
    ('FIRST', 'First page', 'Première page', 'Primera página'),
    ('PREVIOUS', 'Previous page', 'Page précédente', 'Página anterior'),
    ('NEXT', 'Next page', 'Page suivante', 'Página siguiente'),
    ('LAST', 'Last page', 'Dernière page', 'Última página'),
    ('LOADING', 'Loading...', 'Chargement...', 'Cargando...'),
    ('EMPTY', 'No awards found.', 'Aucune récompense trouvée.',
     'No se encontraron premios.'),
    ('GOLD', 'Gold', 'Or', 'Oro'),
    ('SILVER', 'Silver', 'Argent', 'Plata'),
    ('BRONZE', 'Bronze', 'Bronze', 'Bronce'),
    ('USER_UNKNOWN', 'User not found.', 'Utilisateur introuvable.',
     'Usuario no encontrado.'),
    ('USER_UNAVAILABLE', 'User information unavailable.',
     'Informations utilisateur indisponibles.',
     'Información del usuario no disponible.'),
]
for awards_key, awards_eng, awards_fr, awards_es in AWARDS_UI_TEXT:
    item = langlist.create('AWARDS_' + awards_key, kind='text')
    item.value['ENG'] = awards_eng
    item.value['FR'] = awards_fr
    item.value['ES'] = awards_es
    item.arguments = 'None'
    item.comment = 'Used in: ARI shared awards leaderboard'
    langlist.add(item)

FILE_BROWSER_UI_TEXT = [
    ('DEFAULT', 'All processed (out, QC passed or not recorded)',
     'Tous les produits traités (out, QC réussi ou non enregistré)',
     'Todos los productos procesados (out, QC aprobado o no registrado)'),
    ('EXT2D', 'Extracted 2D spectra [e.fits]',
     'Spectres 2D extraits [e.fits]', 'Espectros 2D extraídos [e.fits]'),
    ('TCORR2D', 'Telluric corrected 2D spectra [t.fits]',
     'Spectres 2D corrigés des raies telluriques [t.fits]',
     'Espectros 2D corregidos de absorción telúrica [t.fits]'),
    ('TCORR1D', 'Telluric corrected 1D spectra [s.fits]',
     'Spectres 1D corrigés des raies telluriques [s.fits]',
     'Espectros 1D corregidos de absorción telúrica [s.fits]'),
    ('TEMPLATE', 'Templates', 'Modèles', 'Plantillas'),
]
for browser_key, browser_eng, browser_fr, browser_es in FILE_BROWSER_UI_TEXT:
    item = langlist.create('FILE_BROWSER_' + browser_key, kind='text')
    item.value['ENG'] = browser_eng
    item.value['FR'] = browser_fr
    item.value['ES'] = browser_es
    item.arguments = 'None'
    item.comment = 'Used in: ARI data portal file-browser presets'
    langlist.add(item)


large_data_share_text = dict(
    ERROR=('Share request could not be completed: {0}',
           'La demande de partage a echoue : {0}',
           'No se pudo completar la solicitud de uso compartido: {0}'),
    INTRO=('Share a server directory through a public, read-only file '
           'browser.',
           'Partagez un dossier du serveur dans un navigateur public en '
           'lecture seule.',
           'Comparta un directorio del servidor mediante un navegador publico '
           'de solo lectura.'),
    WARNING=('Anyone with this URL can browse and download all shared files.',
             'Toute personne avec cette URL peut parcourir et telecharger tous '
             'les fichiers partages.',
             'Cualquier persona con esta URL puede explorar y descargar todos '
             'los archivos compartidos.'),
    ADD=('Add new public share', 'Ajouter un partage public',
         'Agregar un recurso compartido publico'),
    EDIT=('Edit share', 'Modifier le partage', 'Editar recurso compartido'),
    EMPTY=('No public shares are configured.',
           'Aucun partage public nest configure.',
           'No hay recursos publicos configurados.'),
    PATH=('Local server directory', 'Dossier local du serveur',
          'Directorio local del servidor'),
    PATH_HELP=('Enter an absolute server path, or choose a directory.',
               'Saisissez un chemin serveur absolu ou choisissez un dossier.',
               'Introduzca una ruta absoluta del servidor o elija un '
               'directorio.'),
    BROWSE=('Browse directories', 'Parcourir les dossiers',
            'Examinar directorios'),
    SLUG=('Page link', 'Lien de la page', 'Enlace de pagina'),
    SLUG_HELP=('Lowercase letters and numbers only.',
               'Lettres minuscules et chiffres uniquement.',
               'Solo letras minusculas y numeros.'),
    SLUG_EXISTS=('That page link is already used by another directory. Edit '
                 'the existing share or choose a different page link.',
                 'Ce lien est deja utilise par un autre dossier. Modifiez le '
                 'partage existant ou choisissez un autre lien.',
                 'Ese enlace ya usa otro directorio. Edite el recurso '
                 'existente o elija otro enlace.'),
    URL=('Public URL', 'URL publique', 'URL publica'),
    OPEN=('Open public browser', 'Ouvrir le navigateur public',
          'Abrir navegador publico'),
    COPY=('Copy URL', 'Copier URL', 'Copiar URL'),
    COPIED=('Public URL copied.', 'URL publique copiee.',
            'URL publica copiada.'),
    COPY_FAILED=('Could not copy the public URL.',
                 'Impossible de copier URL publique.',
                 'No se pudo copiar la URL publica.'),
    DUPLICATE=('Duplicate share', 'Dupliquer le partage',
               'Duplicar recurso compartido'),
    REMOVE=('Remove share', 'Supprimer le partage',
            'Eliminar recurso compartido'),
    EDIT_ACTION=('Edit', 'Modifier', 'Editar'),
    DUPLICATE_ACTION=('Duplicate', 'Dupliquer', 'Duplicar'),
    REMOVE_ACTION=('Remove', 'Supprimer', 'Eliminar'),
    CANCEL=('Cancel', 'Annuler', 'Cancelar'),
    SAVE=('Save share', 'Enregistrer le partage', 'Guardar recurso'),
    SAVED=('Public share saved.', 'Partage public enregistre.',
           'Recurso publico guardado.'),
    DUPLICATED=('Public share duplicated.', 'Partage public duplique.',
                'Recurso publico duplicado.'),
    REMOVED=('Public share removed.', 'Partage public supprime.',
             'Recurso publico eliminado.'),
    REMOVE_CONFIRM=('Remove this share? The files will not be deleted.',
                    'Supprimer ce partage ? Les fichiers resteront intacts.',
                    'Eliminar este recurso? Los archivos no se borraran.'),
    FAILED=('Could not load public shares.',
            'Impossible de charger les partages publics.',
            'No se pudieron cargar los recursos publicos.'),
    FILES=('files', 'fichiers', 'archivos'),
    DIRECTORIES=('directories', 'dossiers', 'directorios'),
    SCANNING=('Scanning shared directory', 'Analyse du dossier partage',
              'Analizando directorio compartido'),
    SCANNING_COUNTS=('Scanned', 'Analyses', 'Examinados'),
    SUMMARY_FAILED=('Could not summarize this directory.',
                    'Impossible de resumer ce dossier.',
                    'No se pudo resumir este directorio.'),
    UNAVAILABLE=('Unavailable', 'Indisponible', 'No disponible'),
    SIZE=('Size', 'Taille', 'Tamano'),
    WGET=('Download the directory tree with wget:',
          'Telechargez larborescence avec wget :',
          'Descargue el arbol de directorios con wget:'),
    CHOOSE=('Choose directory', 'Choisir le dossier', 'Elegir directorio'),
    PARENT=('Parent directory', 'Dossier parent', 'Directorio principal'),
    SELECT=('Select', 'Selectionner', 'Seleccionar'),
    PUBLIC_BROWSER=('Public read-only file browser',
                    'Navigateur public en lecture seule',
                    'Navegador publico de solo lectura'),
    DIRECTORY_EMPTY=('This directory is empty.', 'Ce dossier est vide.',
                     'Este directorio esta vacio.'),
    NAME=('Name', 'Nom', 'Nombre'),
    DOWNLOAD=('Download file', 'Telecharger le fichier',
              'Descargar archivo'),
    DOWNLOAD_DIRECTORY=('Download directory as ZIP',
                        'Telecharger le dossier en ZIP',
                        'Descargar directorio como ZIP'),
)
for share_key, translations in large_data_share_text.items():
    item = langlist.create('ARI_LARGE_DATA_SHARE_' + share_key, kind='text')
    for language, translation in zip(('ENG', 'FR', 'ES'), translations):
        item.value[language] = translation
    if share_key == 'ERROR':
        item.arguments = ['code']
    else:
        item.arguments = 'None'
    item.comment = 'ARI large-data public directory sharing UI'
    langlist.add(item)

for diag_key, diag_eng, diag_fr, diag_es, diag_args in [
    ('ARI_DIAGNOSTICS_CLEANUP_NAME', 'Diagnostics Cleanup',
     'Nettoyage des diagnostics', 'Limpieza de diagnosticos', 'None'),
    ('ARI_DIAGNOSTICS_CLEANUP_DESC',
     'Remove expired diagnostic reports and share links.',
     'Supprimer les rapports et liens de diagnostic expires.',
     'Eliminar informes y enlaces de diagnostico caducados.', 'None'),
    ('ARI_DIAGNOSTICS_CLEANUP_COUNT', 'Expired reports removed: {0}',
     'Rapports expires supprimes : {0}',
     'Informes caducados eliminados: {0}', ['count']),
]:
    item = langlist.create(diag_key, kind='text')
    item.value['ENG'] = diag_eng
    item.value['FR'] = diag_fr
    item.value['ES'] = diag_es
    item.arguments = diag_args
    item.comment = 'ARI scheduled private diagnostics cleanup task'
    langlist.add(item)

for diag_key, diag_eng, diag_fr, diag_es, diag_args in [
    ('ARI_DIAGNOSTICS_CLI_DESCRIPTION',
     'Download scoped ARI and queue diagnostics for local analysis.',
     'Telecharger les diagnostics ARI et des files pour analyse locale.',
     'Descargar diagnosticos ARI y de colas para analisis local.', 'None'),
    ('ARI_DIAGNOSTICS_KEY_PROMPT', 'Expiring diagnostic key: ',
     'Cle de diagnostic temporaire : ',
     'Clave temporal de diagnostico: ', 'None'),
    ('ARI_DIAGNOSTICS_DOWNLOADED', 'Diagnostic reports downloaded:\n{0}',
     'Rapports de diagnostic telecharges :\n{0}',
     'Informes de diagnostico descargados:\n{0}', ['paths']),
    ('ARI_DIAGNOSTICS_CLI_CONNECT',
     'Asking {0} which profiles this key may access...',
     'Demande a {0} des profils accessibles avec cette cle...',
     'Consultando a {0} los perfiles accesibles con esta clave...',
     ['host']),
    ('ARI_DIAGNOSTICS_CLI_PROFILES', 'Key authorizes {0} profile(s): {1}',
     'La cle autorise {0} profil(s) : {1}',
     'La clave autoriza {0} perfil(es): {1}', ['count', 'profiles']),
    ('ARI_DIAGNOSTICS_CLI_COLLECT',
     'Collecting report {0}/{1} for {2} on the server '
     '(this can take several minutes)',
     'Collecte du rapport {0}/{1} pour {2} sur le serveur '
     '(cela peut prendre plusieurs minutes)',
     'Recopilando informe {0}/{1} de {2} en el servidor '
     '(puede tardar varios minutos)', ['index', 'total', 'profile']),
    ('ARI_DIAGNOSTICS_CLI_PROGRESS', '{0}: {1}% - stage {2}',
     '{0} : {1} % - etape {2}', '{0}: {1} % - etapa {2}',
     ['profile', 'percent', 'stage']),
    ('ARI_DIAGNOSTICS_CLI_WAITING',
     '{0}: still collecting ({1} s elapsed, stage {2})',
     '{0} : collecte en cours ({1} s ecoulees, etape {2})',
     '{0}: recopilacion en curso ({1} s transcurridos, etapa {2})',
     ['profile', 'seconds', 'stage']),
    ('ARI_DIAGNOSTICS_CLI_SAVED', '{0}: saved {1} ({2} MB) after {3} s',
     '{0} : {1} enregistre ({2} Mo) apres {3} s',
     '{0}: {1} guardado ({2} MB) tras {3} s',
     ['profile', 'path', 'size', 'seconds']),
]:
    item = langlist.create(diag_key, kind='text')
    item.value['ENG'] = diag_eng
    item.value['FR'] = diag_fr
    item.value['ES'] = diag_es
    item.arguments = diag_args
    item.comment = 'apero_ri_debug local diagnostic download CLI'
    langlist.add(item)

item = langlist.create('ARI_ASYNC_TASKS_MIGRATED', kind='text')
item.value['ENG'] = ('Moved the run state of {0} async tasks out of {1} '
                     '(original kept as {2})')
item.value['FR'] = ("Etat d'execution de {0} taches asynchrones deplace "
                    'hors de {1} (original conserve dans {2})')
item.value['ES'] = ('Estado de ejecucion de {0} tareas asincronas movido '
                    'fuera de {1} (original guardado en {2})')
item.arguments = ['count', 'settings_file', 'backup_file']
item.comment = ('ARI startup: one-time split of async task runtime state '
                'from async_tasks.yaml into per-task state files')
langlist.add(item)

item = langlist.create('APERO_QUEUE_STARTUP_LOAD_FAILED', kind='text')
item.value['ENG'] = 'Could not load APERO queue definitions at startup: {0}'
item.value['FR'] = (
    'Impossible de charger les définitions des files APERO au démarrage : {0}'
)
item.value['ES'] = (
    'No se pudieron cargar las definiciones de colas APERO al iniciar: {0}'
)
item.arguments = '0: configuration error'
item.comment = 'Logged when ARI cannot load queue definitions at startup'
langlist.add(item)

item = langlist.create('APERO_QUEUE_STARTUP_TUNNEL_FAILED', kind='text')
item.value['ENG'] = 'Could not restore the APERO queue tunnel for {0}: {1}'
item.value['FR'] = (
    'Impossible de rétablir le tunnel de la file APERO pour {0} : {1}'
)
item.value['ES'] = (
    'No se pudo restablecer el túnel de la cola APERO para {0}: {1}'
)
item.arguments = '0: queue name; 1: tunnel error'
item.comment = 'Logged when ARI cannot restore an enabled queue tunnel'
langlist.add(item)

item = langlist.create('APERO_QUEUE_GUI_HTTP_ERROR', kind='text')
item.value['ENG'] = 'Dashboard returned HTTP {0}.'
item.value['FR'] = 'Le tableau de bord a renvoyé HTTP {0}.'
item.value['ES'] = 'El panel devolvió HTTP {0}.'
item.arguments = '0: HTTP status code'
item.comment = 'ARI APERO queue dashboard health probe error'
langlist.add(item)

item = langlist.create('APERO_QUEUE_GUI_PROBE_ERROR', kind='text')
item.value['ENG'] = 'Dashboard probe failed: {0}'
item.value['FR'] = 'La vérification du tableau de bord a échoué : {0}'
item.value['ES'] = 'La comprobación del panel falló: {0}'
item.arguments = '0: probe error'
item.comment = 'ARI APERO queue dashboard health probe failure'
langlist.add(item)

item = langlist.create('APERO_QUEUE_TUNNEL_REQUIRED', kind='text')
item.value['ENG'] = (
    'The SSH tunnel is not active. Use Start / Verify Tunnel first.'
)
item.value['FR'] = (
    "Le tunnel SSH n'est pas actif. Utilisez Démarrer / Vérifier le tunnel "
    "d'abord."
)
item.value['ES'] = (
    'El túnel SSH no está activo. Primero use Iniciar / Verificar túnel.'
)
item.arguments = 'None'
item.comment = 'ARI error before retrying an unreachable queue dashboard'
langlist.add(item)

item = langlist.create('APERO_QUEUE_GUI_ALREADY_ALIVE', kind='text')
item.value['ENG'] = 'Queue dashboard is already answering.'
item.value['FR'] = 'Le tableau de bord de la file répond déjà.'
item.value['ES'] = 'El panel de la cola ya responde.'
item.arguments = 'None'
item.comment = 'ARI result when a queue dashboard retry is unnecessary'
langlist.add(item)

item = langlist.create('APERO_QUEUE_GUI_SUPERVISOR_ERROR', kind='text')
item.value['ENG'] = 'Could not reach queue supervisor: {0}'
item.value['FR'] = 'Impossible de joindre le superviseur de la file : {0}'
item.value['ES'] = 'No se pudo contactar con el supervisor de la cola: {0}'
item.arguments = '0: supervisor connection error'
item.comment = 'ARI error when the queue supervisor retry request fails'
langlist.add(item)

item = langlist.create('APERO_QUEUE_GUI_RESTART_REJECTED', kind='text')
item.value['ENG'] = (
    'Queue supervisor rejected the restart (HTTP {0}): {1}'
)
item.value['FR'] = (
    'Le superviseur de la file a refusé le redémarrage (HTTP {0}) : {1}'
)
item.value['ES'] = (
    'El supervisor de la cola rechazó el reinicio (HTTP {0}): {1}'
)
item.arguments = '0: HTTP status; 1: response detail'
item.comment = 'ARI error when the queue supervisor refuses a restart'
langlist.add(item)

item = langlist.create('APERO_QUEUE_GUI_RESTART_REQUESTED', kind='text')
item.value['ENG'] = (
    'Dashboard worker restart requested. The page will refresh health '
    'status automatically.'
)
item.value['FR'] = (
    'Redémarrage du processus du tableau de bord demandé. La page '
    'actualisera automatiquement son état.'
)
item.value['ES'] = (
    'Se solicitó reiniciar el proceso del panel. La página actualizará '
    'automáticamente su estado.'
)
item.arguments = 'None'
item.comment = 'ARI success after requesting a queue dashboard restart'
langlist.add(item)

item = langlist.create('USER_STATISTICS_RESET', kind='text')
item.value['ENG'] = 'Reset statistics'
item.value['FR'] = 'Réinitialiser les statistiques'
item.value['ES'] = 'Restablecer estadísticas'
item.arguments = 'None'
item.comment = 'ARI user activity reset button'
langlist.add(item)

item = langlist.create('USER_STATISTICS_RESET_CONFIRM', kind='text')
item.value['ENG'] = ('Delete all user activity history and activity awards? '
                     'This cannot be undone.')
item.value['FR'] = ("Supprimer tout l'historique et les récompenses "
                    "d'activité ? Cette action est irréversible.")
item.value['ES'] = ('¿Eliminar todo el historial y los premios de actividad? '
                    'Esta acción no se puede deshacer.')
item.arguments = 'None'
item.comment = 'ARI user activity reset confirmation'
langlist.add(item)

item = langlist.create('USER_STATISTICS_RESET_ERROR', kind='text')
item.value['ENG'] = 'Unable to reset user statistics.'
item.value['FR'] = 'Impossible de réinitialiser les statistiques.'
item.value['ES'] = 'No se pueden restablecer las estadísticas.'
item.arguments = 'None'
item.comment = 'ARI user activity reset failure'
langlist.add(item)

# =============================================================================
# 40-513-00057
# =============================================================================
item = langlist.create('40-513-00057', kind='all-code')
item.value['ENG'] = 'Queue profile identity could not be verified.'
item.value['FR'] = 'Impossible de verifier le profil de la file.'
item.value['ES'] = 'No se pudo verificar el perfil de la cola.'
item.arguments = 'None'
item.comment = 'Used in: apero_ri/application/apero_queue_api_helpers.py'
langlist.add(item)

# =============================================================================
# 40-513-00058
# =============================================================================
item = langlist.create('40-513-00058', kind='all-code')
item.value['ENG'] = 'APERO queue requires a configured APERO 0.8 profile.'
item.value['FR'] = 'La file APERO exige un profil APERO 0.8 configure.'
item.value['ES'] = 'La cola APERO requiere un perfil APERO 0.8 configurado.'
item.arguments = 'None'
item.comment = 'Used in: apero_ri/application/apero_queue_api_helpers.py'
langlist.add(item)

# =============================================================================
# 40-513-00059
# =============================================================================
item = langlist.create('40-513-00059', kind='all-code')
item.value['ENG'] = 'DRS_UCONFIG must be an absolute remote directory.'
item.value['FR'] = 'DRS_UCONFIG doit etre un repertoire distant absolu.'
item.value['ES'] = 'DRS_UCONFIG debe ser un directorio remoto absoluto.'
item.arguments = 'None'
item.comment = 'Used in: apero_ri/core/apero_queues.py'
langlist.add(item)

GEOLOCATE_UI = [
    ('SETUP', 'Setup', 'Configuration', 'Configuración'),
    ('DATABASE', 'GeoLite database', 'Base GeoLite', 'Base GeoLite'),
    ('NETWORK', 'Server and network', 'Serveur et réseau', 'Servidor y red'),
    ('INTRO', 'Configure location statistics for user activity.',
     "Configurer les statistiques de localisation des utilisateurs.",
     'Configurar las estadísticas de ubicación de usuarios.'),
    ('STEPS', 'Install GeoLite, configure trusted proxies, then visit two '
     'different pages and check User Statistics.',
     'Installez GeoLite, configurez les mandataires et visitez deux pages '
     'avant de consulter les statistiques.',
     'Instale GeoLite, configure los proxies y visite dos páginas antes '
     'de consultar las estadísticas.'),
    ('PRIVACY', 'Only country and region are stored; IP addresses are not '
     'saved. Private, loopback and unresolved addresses remain Unknown.',
     'Seuls le pays et la région sont stockés ; les adresses IP ne le sont '
     'pas. Les adresses privées ou non résolues restent inconnues.',
     'Solo se almacenan país y región, no direcciones IP. Las direcciones '
     'privadas o no resueltas permanecen desconocidas.'),
    ('COUNT', 'Trusted forwarding proxies', 'Mandataires de confiance',
     'Proxies de confianza'),
    ('ACTIVE', 'Currently active', 'Actuellement actif', 'Activo actualmente'),
    ('SAVED', 'Configured for next restart', 'Prévu au redémarrage',
     'Configurado para el próximo reinicio'),
    ('RESTART', 'Restart ARI after saving. The saved value overrides '
     'ARI_PROXY_COUNT; before a value is saved, the environment still applies.',
     'Redémarrez ARI après l’enregistrement. La valeur enregistrée remplace '
     'ARI_PROXY_COUNT ; sinon la variable reste utilisée.',
     'Reinicie ARI tras guardar. El valor guardado sustituye '
     'ARI_PROXY_COUNT; antes de guardarlo se usa la variable de entorno.'),
    ('DIRECT', '0: direct access or router port forwarding without an HTTP '
     'reverse proxy. Private and local addresses cannot be geolocated.',
     '0 : accès direct ou redirection de port sans mandataire HTTP. Les '
     'adresses locales et privées ne peuvent pas être localisées.',
     '0: acceso directo o redirección de puertos sin proxy HTTP. Las '
     'direcciones locales y privadas no se pueden localizar.'),
    ('ONE', '1: one trusted HTTP reverse proxy, such as Caddy, nginx, Apache '
     'or a NAS reverse proxy, forwarding X-Forwarded-For and HTTPS headers.',
     '1 : un mandataire HTTP de confiance, tel que Caddy, nginx, Apache ou '
     'un NAS, transmettant X-Forwarded-For et les en-têtes HTTPS.',
     '1: un proxy HTTP de confianza, como Caddy, nginx, Apache o un NAS, '
     'que reenvía X-Forwarded-For y las cabeceras HTTPS.'),
    ('MANY', '2 or more: only when that many trusted proxies append correct '
     'forwarded headers. Count the actual trusted chain, not router hops.',
     '2 ou plus : uniquement si chaque mandataire de confiance transmet les '
     'bons en-têtes. Ne comptez pas les routeurs.',
     '2 o más: solo si los proxies de confianza reenvían las cabeceras '
     'correctas. No cuente los routers.'),
    ('WARNING', 'Security: restrict direct access to ARI’s port to trusted '
     'proxies. Otherwise clients can forge forwarded addresses and headers.',
     'Sécurité : limitez l’accès au port ARI aux mandataires de confiance. '
     'Sinon les clients peuvent falsifier les en-têtes.',
     'Seguridad: limite el acceso al puerto de ARI a proxies de confianza. '
     'De lo contrario los clientes pueden falsificar las cabeceras.'),
    ('OTHER', 'HTTPS must be configured on the server or proxy. ARI_HTTPS '
     'enables secure cookies and HSTS; use it only when HTTPS is available '
     'for all clients. ARI_GEOIP_DB can override the database path.',
     'HTTPS doit être configuré sur le serveur ou le mandataire. ARI_HTTPS '
     'active les cookies sécurisés et HSTS ; utilisez-le uniquement si tous '
     'les clients ont HTTPS. ARI_GEOIP_DB modifie le chemin de la base.',
     'Configure HTTPS en el servidor o proxy. ARI_HTTPS activa cookies '
     'seguras y HSTS; úselo solo si todos usan HTTPS. ARI_GEOIP_DB permite '
     'cambiar la ruta de la base.'),
    ('SAVE', 'Save network settings', 'Enregistrer les paramètres réseau',
     'Guardar configuración de red'),
    ('SAVED_MSG', 'Saved. Restart ARI to apply the new proxy count.',
     'Enregistré. Redémarrez ARI pour appliquer ce nombre.',
     'Guardado. Reinicie ARI para aplicar el número de proxies.'),
    ('ERROR', 'Unable to save network settings.',
     'Impossible d’enregistrer les paramètres réseau.',
     'No se pudo guardar la configuración de red.'),
]
for geo_key, geo_eng, geo_fr, geo_es in GEOLOCATE_UI:
    item = langlist.create('GEOLOCATE_' + geo_key, kind='text')
    item.value['ENG'] = geo_eng
    item.value['FR'] = geo_fr
    item.value['ES'] = geo_es
    item.arguments = 'None'
    item.comment = 'Used in: ARI geolocation configuration'
    langlist.add(item)


# =============================================================================
# APERO_CHECK_DEBUG_* - ARI APERO-check debug log viewer
# =============================================================================
APERO_CHECK_DEBUG_TEXT = [
    ('ADVANCED_REQUIRED', 'None',
     'APERO-check debug logs require moderator, developer or admin access',
     'Les journaux de débogage des vérifications APERO nécessitent un accès '
     'modérateur, développeur ou administrateur',
     'Los registros de depuración de las comprobaciones APERO requieren '
     'acceso de moderador, desarrollador o administrador'),
    ('MISSING_ARGS', 'None',
     'Missing profile_id or obsdir',
     'profile_id ou obsdir manquant',
     'Falta profile_id u obsdir'),
    ('PROFILE_DENIED', 'None',
     'Profile not found or access denied',
     'Profil introuvable ou accès refusé',
     'Perfil no encontrado o acceso denegado'),
    ('BAD_OBSDIR', '0: observation directory name',
     'Invalid observation directory name: {0}',
     "Nom de répertoire d'observation invalide : {0}",
     'Nombre de directorio de observación no válido: {0}'),
    ('NOT_FOUND', '0: observation directory name',
     'No debug log has been recorded for {0} yet. Re-run the checks for '
     'this night to create one.',
     "Aucun journal de débogage n'a encore été enregistré pour {0}. "
     'Relancez les vérifications de cette nuit pour en créer un.',
     'Todavía no se ha registrado ningún registro de depuración para {0}. '
     'Vuelva a ejecutar las comprobaciones de esta noche para crearlo.'),
    ('READ_FAILED', '0: read error',
     'Could not read the debug log file: {0}',
     'Impossible de lire le fichier journal de débogage : {0}',
     'No se pudo leer el archivo de registro de depuración: {0}'),
]
for dbg_key, dbg_args, dbg_eng, dbg_fr, dbg_es in APERO_CHECK_DEBUG_TEXT:
    item = langlist.create('APERO_CHECK_DEBUG_' + dbg_key, kind='text')
    item.value['ENG'] = dbg_eng
    item.value['FR'] = dbg_fr
    item.value['ES'] = dbg_es
    item.arguments = dbg_args
    item.comment = ('Used in: ARI apero_checks_api_helpers '
                    'api_apero_checks_view_debug')
    langlist.add(item)


# =============================================================================
# ASTROM_UNRESOLVED_* - ARI astrometrics "Unresolved objects" tab
# =============================================================================
ASTROM_UNRESOLVED_TEXT = [
    ('LOGIN_REQUIRED',
     'Log in to see unresolved astrometric objects',
     'Connectez-vous pour voir les objets astrométriques non résolus',
     'Inicie sesión para ver los objetos astrométricos no resueltos'),
    ('NO_PERMISSION',
     'Unresolved astrometric objects require monitor, developer, '
     'moderator or admin access',
     'Les objets astrométriques non résolus nécessitent un accès '
     'moniteur, développeur, modérateur ou administrateur',
     'Los objetos astrométricos no resueltos requieren acceso de '
     'monitor, desarrollador, moderador o administrador'),
]
for unres_key, unres_eng, unres_fr, unres_es in ASTROM_UNRESOLVED_TEXT:
    item = langlist.create('ASTROM_UNRESOLVED_' + unres_key, kind='text')
    item.value['ENG'] = unres_eng
    item.value['FR'] = unres_fr
    item.value['ES'] = unres_es
    item.arguments = 'None'
    item.comment = ('Used in: ARI astrometrics_unresolved_helpers '
                    'api_astrometrics_unresolved')
    langlist.add(item)

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
