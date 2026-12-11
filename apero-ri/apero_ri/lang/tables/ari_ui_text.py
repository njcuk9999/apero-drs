#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Readable ARI interface language entries with English aliases."""
from aperocore.drs_lang import drs_lang_list
from apero_ri.base import base


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.lang.tables.ari_ui_text'
__PACKAGE__ = base.__PACKAGE__
__INSTRUMENT__ = 'None'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__
langlist = drs_lang_list.LanguageList(__NAME__)
UI_KEYS = dict()

# =============================================================================
# Define entries
# =============================================================================
item = langlist.create('ARI_UI_4B98AFFDCA38', kind='text')
item.value['ENG'] = 'Manage SSH'
item.value['FR'] = 'Gérer SSH'
item.value['ES'] = 'Gestionar SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0DD6174C9947', kind='text')
item.value['ENG'] = 'Manage SSH guide'
item.value['FR'] = 'Guide de gestion SSH'
item.value['ES'] = 'Guía de gestión SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C6F4C70CC4DC', kind='text')
item.value['ENG'] = (
    'Set up connections before the resources that use them. Define and '
    'test every SSH machine, including jump machines, then configure '
    'mounts and databases, create APERO profiles, and link queue '
    'dashboards.'
)
item.value['FR'] = (
    'Configurez les connexions avant les ressources qui les utilisent. '
    'Définissez et testez chaque machine SSH, puis configurez les '
    'montages et bases, créez les profils APERO et associez les files.'
)
item.value['ES'] = (
    'Configure las conexiones antes que los recursos. Defina y pruebe '
    'cada máquina SSH, incluidos los saltos, luego configure montajes y '
    'bases, cree perfiles APERO y vincule las colas.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_71DC1491423B', kind='text')
item.value['ENG'] = 'Manage SSH Machines'
item.value['FR'] = 'Gérer les machines SSH'
item.value['ES'] = 'Gestionar máquinas SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8237899AD84F', kind='text')
item.value['ENG'] = 'Refresh health'
item.value['FR'] = 'Actualiser l’état'
item.value['ES'] = 'Actualizar estado'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_10A118FC5630', kind='text')
item.value['ENG'] = 'Add mount'
item.value['FR'] = 'Ajouter un montage'
item.value['ES'] = 'Añadir montaje'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_56D372290F97', kind='text')
item.value['ENG'] = 'Manage SSH machines'
item.value['FR'] = 'Gérer les machines SSH'
item.value['ES'] = 'Gestionar máquinas SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_91F6F7999334', kind='text')
item.value['ENG'] = (
    'SSHFS uses a tested Manage SSH machine and owns the remote '
    'directory, local mount point, and mount health on this server.'
)
item.value['FR'] = (
    'SSHFS utilise une machine SSH testée et gère le dossier distant, '
    'le point de montage local et son état sur ce serveur.'
)
item.value['ES'] = (
    'SSHFS usa una máquina SSH probada y gestiona el directorio remoto, '
    'el punto de montaje local y su estado en este servidor.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_553B5AA12A2E', kind='text')
item.value['ENG'] = 'Managed SSH machine'
item.value['FR'] = 'Machine SSH gérée'
item.value['ES'] = 'Máquina SSH gestionada'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_078EF685F751', kind='text')
item.value['ENG'] = 'Local mount point on this ARI server'
item.value['FR'] = 'Point de montage local sur ce serveur ARI'
item.value['ES'] = 'Punto de montaje local en este servidor ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3E85D50FE345', kind='text')
item.value['ENG'] = (
    'Create, authorize, and test this machine on Manage SSH first.'
)
item.value['FR'] = (
    'Créez, autorisez et testez cette machine dans Gérer SSH au '
    'préalable.'
)
item.value['ES'] = (
    'Cree, autorice y pruebe esta máquina primero en Gestionar SSH.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3703CD216881', kind='text')
item.value['ENG'] = 'Health'
item.value['FR'] = 'État'
item.value['ES'] = 'Estado'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8CA84976CCC4', kind='text')
item.value['ENG'] = 'Last issue'
item.value['FR'] = 'Dernier problème'
item.value['ES'] = 'Último problema'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_688896A14E0C', kind='text')
item.value['ENG'] = 'Mount command'
item.value['FR'] = 'Commande de montage'
item.value['ES'] = 'Comando de montaje'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DE425AC1FA34', kind='text')
item.value['ENG'] = 'Saved mount diagnostics'
item.value['FR'] = 'Diagnostics de montage enregistrés'
item.value['ES'] = 'Diagnósticos de montaje guardados'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_36DFFFD1F249', kind='text')
item.value['ENG'] = (
    'Define or migrate every SSH machine once, including jump machines. '
    'Configure, trust, authorize, and test each one on this ARI server '
    'before using it elsewhere.'
)
item.value['FR'] = (
    'Définissez ou migrez chaque machine SSH, y compris les rebonds. '
    'Configurez, approuvez, autorisez et testez chacune depuis ce '
    'serveur ARI.'
)
item.value['ES'] = (
    'Defina o migre cada máquina SSH, incluidos los saltos. Configure, '
    'confíe, autorice y pruebe cada una desde este servidor ARI.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FC9DFA7CE451', kind='text')
item.value['ENG'] = (
    'Migrate or add the machine definitions used by this server.'
)
item.value['FR'] = (
    'Migrez ou ajoutez les définitions de machine utilisées par ce '
    'serveur.'
)
item.value['ES'] = (
    'Migre o añada las definiciones de máquina usadas por este '
    'servidor.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2B1DB5B7D875', kind='text')
item.value['ENG'] = (
    'Set up jump machines first, followed by their destination '
    'machines.'
)
item.value['FR'] = (
    'Configurez d’abord les machines de rebond, puis leurs '
    'destinations.'
)
item.value['ES'] = (
    'Configure primero las máquinas de salto y luego sus destinos.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AAC6979B1D96', kind='text')
item.value['ENG'] = (
    'Confirm every required machine passes an unattended test on this '
    'ARI server.'
)
item.value['FR'] = (
    'Confirmez que chaque machine requise passe le test sans '
    'interaction sur ce serveur ARI.'
)
item.value['ES'] = (
    'Confirme que cada máquina requerida pase la prueba sin interacción '
    'en este servidor ARI.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FD1E5C65C698', kind='text')
item.value['ENG'] = (
    'After Server Sync, repeat local key and trust setup here; '
    'definition sync never transfers readiness.'
)
item.value['FR'] = (
    'Après une synchronisation, répétez ici la configuration locale des '
    'clés et de confiance ; la synchronisation ne transfère pas l’état '
    'prêt.'
)
item.value['ES'] = (
    'Después de sincronizar, repita aquí claves y confianza locales; la '
    'sincronización no transfiere el estado listo.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_297B9A265413', kind='text')
item.value['ENG'] = (
    'Mount remote APERO directories needed by profiles. Select a tested '
    "machine from Manage SSH, then set this server's remote and local "
    'paths.'
)
item.value['FR'] = (
    'Montez les dossiers APERO distants nécessaires. Sélectionnez une '
    'machine SSH testée, puis définissez les chemins distant et local.'
)
item.value['ES'] = (
    'Monte los directorios APERO remotos necesarios. Seleccione una '
    'máquina SSH probada y defina las rutas remota y local.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_57657F88E232', kind='text')
item.value['ENG'] = (
    'Define local or remote databases. For remote access, select a '
    'tested Manage SSH machine and set the database forwarding ports.'
)
item.value['FR'] = (
    'Définissez les bases locales ou distantes. Pour l’accès distant, '
    'choisissez une machine SSH testée et les ports transférés.'
)
item.value['ES'] = (
    'Defina bases locales o remotas. Para acceso remoto, seleccione una '
    'máquina SSH probada y los puertos de reenvío.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B0A439D56619', kind='text')
item.value['ENG'] = (
    'Create APERO profiles after their database and filesystem '
    'dependencies are ready, then test their paths and tables.'
)
item.value['FR'] = (
    'Créez les profils APERO une fois bases et systèmes de fichiers '
    'prêts, puis testez chemins et tables.'
)
item.value['ES'] = (
    'Cree perfiles APERO cuando bases y archivos estén listos, y pruebe '
    'rutas y tablas.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_57B01A505700', kind='text')
item.value['ENG'] = (
    'Optional: expose queue dashboards through a tested Manage SSH '
    'machine and link each queue to its APERO profile.'
)
item.value['FR'] = (
    'Facultatif : exposez les tableaux de file via une machine SSH '
    'testée et associez chaque file à son profil APERO.'
)
item.value['ES'] = (
    'Opcional: exponga paneles de cola mediante una máquina SSH probada '
    'y vincule cada cola con su perfil APERO.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_361D7A870E3D', kind='text')
item.value['ENG'] = (
    'ARI returned a non-JSON response (HTTP {status}) for {action}: '
    '{detail}. Check the ARI server log or reverse proxy.'
)
item.value['FR'] = (
    'ARI a renvoyé une réponse non JSON (HTTP {status}) pour {action} : '
    '{detail}. Consultez le journal ARI ou le proxy inverse.'
)
item.value['ES'] = (
    'ARI devolvió una respuesta no JSON (HTTP {status}) para {action}: '
    '{detail}. Revise el registro ARI o el proxy inverso.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7FFA66606B2E', kind='text')
item.value['ENG'] = 'Your ARI session expired. Sign in again, then retry.'
item.value['FR'] = (
    'Votre session ARI a expiré. Reconnectez-vous puis réessayez.'
)
item.value['ES'] = 'Su sesión ARI caducó. Inicie sesión de nuevo y reintente.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_24CEC3AE441B', kind='text')
item.value['ENG'] = 'SSH setup steps'
item.value['FR'] = 'Étapes de configuration SSH'
item.value['ES'] = 'Pasos de configuración SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_25275934DE50', kind='text')
item.value['ENG'] = '1. Key on ARI'
item.value['FR'] = '1. Clé sur ARI'
item.value['ES'] = '1. Clave en ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E8D0CB90E2C8', kind='text')
item.value['ENG'] = '2. Remote identity'
item.value['FR'] = '2. Identité distante'
item.value['ES'] = '2. Identidad remota'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_21BE47016834', kind='text')
item.value['ENG'] = '3. Remote permission'
item.value['FR'] = '3. Autorisation distante'
item.value['ES'] = '3. Permiso remoto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3BF1C17DBFDF', kind='text')
item.value['ENG'] = '4. Connection test'
item.value['FR'] = '4. Test de connexion'
item.value['ES'] = '4. Prueba de conexión'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DA2104411B95', kind='text')
item.value['ENG'] = 'Alternative: authorize through the remote administrator'
item.value['FR'] = 'Alternative : autoriser via l’administrateur distant'
item.value['ES'] = 'Alternativa: autorizar mediante el administrador remoto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_69DEC1E5D4AF', kind='text')
item.value['ENG'] = (
    'Use this alternative only if ARI cannot install the public key '
    'automatically. Ask the administrator of the named remote account '
    'to run these commands there. These commands add permission; they '
    'do not remove it. Do not run them on the ARI account.'
)
item.value['FR'] = (
    'Utilisez cette alternative uniquement si ARI ne peut pas installer '
    'la clé publique automatiquement. Demandez à l’administrateur du '
    'compte distant indiqué d’y exécuter ces commandes. Elles ajoutent '
    'une autorisation sans la supprimer. Ne les exécutez pas sur le '
    'compte ARI.'
)
item.value['ES'] = (
    'Use esta alternativa solo si ARI no puede instalar la clave '
    'pública automáticamente. Pida al administrador de la cuenta remota '
    'indicada que ejecute allí estos comandos. Añaden permiso, no lo '
    'eliminan. No los ejecute en la cuenta ARI.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F7670F76DD12', kind='text')
item.value['ENG'] = (
    'Commands for the remote account; not executed automatically'
)
item.value['FR'] = (
    'Commandes pour le compte distant ; non exécutées automatiquement'
)
item.value['ES'] = (
    'Comandos para la cuenta remota; no se ejecutan automáticamente'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_216D0FCEAC60', kind='text')
item.value['ENG'] = 'Saved connection-test output'
item.value['FR'] = 'Résultat enregistré du test de connexion'
item.value['ES'] = 'Salida guardada de la prueba de conexión'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3C4A598266EE', kind='text')
item.value['ENG'] = 'Optional: run the test in a terminal on the ARI server'
item.value['FR'] = 'Facultatif : lancer le test dans un terminal du serveur ARI'
item.value['ES'] = (
    'Opcional: ejecutar la prueba en un terminal del servidor ARI'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9C3C28C5C9EE', kind='text')
item.value['ENG'] = 'Manual command on the ARI server'
item.value['FR'] = 'Commande manuelle sur le serveur ARI'
item.value['ES'] = 'Comando manual en el servidor ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F4A531939D9A', kind='text')
item.value['ENG'] = 'Live SSH session on the ARI server'
item.value['FR'] = 'Session SSH en direct sur le serveur ARI'
item.value['ES'] = 'Sesión SSH en directo en el servidor ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_48370F54CE56', kind='text')
item.value['ENG'] = 'Saved SSH diagnostic log'
item.value['FR'] = 'Journal de diagnostic SSH enregistré'
item.value['ES'] = 'Registro guardado de diagnóstico SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6C2B72D77E97', kind='text')
item.value['ENG'] = 'Reply to the current SSH prompt'
item.value['FR'] = 'Répondre à l’invite SSH actuelle'
item.value['ES'] = 'Responder a la pregunta SSH actual'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_24FE2EE6A362', kind='text')
item.value['ENG'] = (
    'Enter the remote account password, MFA response, or yes/no answer '
    'requested by SSH. Responses are hidden and are not saved. This is '
    'not a general command shell.'
)
item.value['FR'] = (
    'Saisissez le mot de passe distant, la réponse MFA ou oui/non '
    'demandé par SSH. Les réponses sont masquées et non enregistrées. '
    'Ce n’est pas un terminal de commandes général.'
)
item.value['ES'] = (
    'Introduzca la contraseña remota, respuesta MFA o sí/no solicitado '
    'por SSH. Las respuestas se ocultan y no se guardan. No es un '
    'intérprete de comandos general.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C1D35993275C', kind='text')
item.value['ENG'] = 'All actions below run on this ARI server'
item.value['FR'] = 'Les actions ci-dessous sont exécutées sur ce serveur ARI'
item.value['ES'] = 'Las acciones siguientes se ejecutan en este servidor ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EA63CD46B695', kind='text')
item.value['ENG'] = 'Connection source: this ARI server'
item.value['FR'] = 'Source de connexion : ce serveur ARI'
item.value['ES'] = 'Origen de la conexión: este servidor ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5D6A3DF28D51', kind='text')
item.value['ENG'] = (
    'Your browser computer is not the SSH client. Keys are created or '
    'reused on the ARI server, which connects to the remote account '
    'shown above.'
)
item.value['FR'] = (
    'L’ordinateur du navigateur n’est pas le client SSH. Les clés sont '
    'créées ou réutilisées sur le serveur ARI, qui se connecte au '
    'compte distant indiqué ci-dessus.'
)
item.value['ES'] = (
    'El ordenador del navegador no es el cliente SSH. Las claves se '
    'crean o reutilizan en el servidor ARI, que se conecta a la cuenta '
    'remota indicada arriba.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5F17286CC55E', kind='text')
item.value['ENG'] = 'Give this ARI server a login key'
item.value['FR'] = 'Fournir une clé de connexion à ce serveur ARI'
item.value['ES'] = 'Dar una clave de acceso a este servidor ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_45023FD862D3', kind='text')
item.value['ENG'] = (
    'The create button runs ssh-keygen on this ARI server to generate '
    'an Ed25519 key pair. Alternatively, reuse a private key already on '
    'ARI. If ARI already has a working key, keep it and continue. You '
    'do not need a key on the computer running your browser.'
)
item.value['FR'] = (
    'Le bouton de création lance ssh-keygen sur ce serveur ARI pour '
    'générer une paire Ed25519. Vous pouvez aussi réutiliser une clé '
    'privée déjà sur ARI. Si une clé fonctionne déjà, conservez-la et '
    'continuez. Aucune clé n’est requise sur l’ordinateur du '
    'navigateur.'
)
item.value['ES'] = (
    'El botón de creación ejecuta ssh-keygen en este servidor ARI para '
    'generar un par Ed25519. También puede reutilizar una clave privada '
    'ya en ARI. Si ya funciona una clave, consérvela y continúe. No '
    'necesita una clave en el ordenador del navegador.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_885CC0F6B063', kind='text')
item.value['ENG'] = 'Managed private key on ARI'
item.value['FR'] = 'Clé privée gérée sur ARI'
item.value['ES'] = 'Clave privada gestionada en ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D2A88EA67BF5', kind='text')
item.value['ENG'] = 'Transfer selected key to ARI'
item.value['FR'] = 'Transférer la clé sélectionnée vers ARI'
item.value['ES'] = 'Transferir la clave seleccionada a ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5878E9886F45', kind='text')
item.value['ENG'] = 'Reuse a key already on the ARI server'
item.value['FR'] = 'Réutiliser une clé déjà sur le serveur ARI'
item.value['ES'] = 'Reutilizar una clave ya en el servidor ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7B01EB20F1F5', kind='text')
item.value['ENG'] = (
    'Select an existing server-side private key, or enter its path on '
    'the ARI server. ARI validates and copies it into managed storage; '
    'the original is unchanged. Choose the key used by your existing '
    'working SSH connection.'
)
item.value['FR'] = (
    'Sélectionnez une clé privée du serveur ou indiquez son chemin sur '
    'ARI. ARI la valide et en conserve une copie gérée sans modifier '
    'l’original. Choisissez la clé de votre connexion SSH '
    'fonctionnelle.'
)
item.value['ES'] = (
    'Seleccione una clave privada del servidor o indique su ruta en '
    'ARI. ARI la valida y copia al almacenamiento gestionado sin '
    'cambiar el original. Elija la clave de su conexión SSH existente '
    'que funciona.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FD3D24425FE4', kind='text')
item.value['ENG'] = 'Private keys found on the ARI server'
item.value['FR'] = 'Clés privées trouvées sur le serveur ARI'
item.value['ES'] = 'Claves privadas encontradas en el servidor ARI'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AC4D017E8B72', kind='text')
item.value['ENG'] = (
    'Private-key path on the ARI server, not your browser computer'
)
item.value['FR'] = (
    'Chemin de clé privée sur ARI, pas sur l’ordinateur du navigateur'
)
item.value['ES'] = (
    'Ruta de clave privada en ARI, no en el ordenador del navegador'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CA9C9B9808A7', kind='text')
item.value['ENG'] = 'Use this server-side key'
item.value['FR'] = 'Utiliser cette clé du serveur'
item.value['ES'] = 'Usar esta clave del servidor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_710891E15462', kind='text')
item.value['ENG'] = 'Advanced: upload a key from the browser computer'
item.value['FR'] = (
    'Avancé : transférer une clé depuis l’ordinateur du navigateur'
)
item.value['ES'] = 'Avanzado: subir una clave desde el ordenador del navegador'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E14A364C09BF', kind='text')
item.value['ENG'] = (
    'This file picker reads files on the computer where your browser '
    'runs, not on the ARI server. Use it only to deliberately transfer '
    'an existing private key over HTTPS. Generating or reusing a key on '
    'ARI is usually preferable.'
)
item.value['FR'] = (
    'Ce sélecteur lit les fichiers de l’ordinateur du navigateur, pas '
    'ceux du serveur ARI. Utilisez-le seulement pour transférer '
    'volontairement une clé privée existante via HTTPS. Il est '
    'généralement préférable de créer ou réutiliser une clé sur ARI.'
)
item.value['ES'] = (
    'Este selector lee archivos del ordenador del navegador, no del '
    'servidor ARI. Úselo solo para transferir deliberadamente una clave '
    'privada existente mediante HTTPS. Suele ser preferible crear o '
    'reutilizar una clave en ARI.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EEFDF6882313', kind='text')
item.value['ENG'] = 'Private-key file on the browser computer'
item.value['FR'] = 'Fichier de clé privée sur l’ordinateur du navigateur'
item.value['ES'] = 'Archivo de clave privada en el ordenador del navegador'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8989EC6CA63F', kind='text')
item.value['ENG'] = 'Check the remote server identity'
item.value['FR'] = 'Vérifier l’identité du serveur distant'
item.value['ES'] = 'Comprobar la identidad del servidor remoto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_31A9F26AB645', kind='text')
item.value['ENG'] = (
    'ARI connects to the remote SSH server and asks whether its host '
    'fingerprint is trusted. Confirm it with your administrator or a '
    'known-good connection before accepting. This records the remote '
    'identity on ARI; it does not install your login key remotely.'
)
item.value['FR'] = (
    'ARI se connecte au serveur SSH distant et demande de vérifier son '
    'empreinte. Confirmez-la auprès de l’administrateur ou d’une '
    'connexion fiable avant d’accepter. Cela enregistre l’identité '
    'distante sur ARI, sans installer votre clé de connexion à '
    'distance.'
)
item.value['ES'] = (
    'ARI se conecta al servidor SSH remoto y solicita verificar su '
    'huella. Confírmela con el administrador o una conexión fiable '
    'antes de aceptar. Esto registra la identidad remota en ARI; no '
    'instala su clave de acceso en el destino.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9DB17A079815', kind='text')
item.value['ENG'] = 'Allow this ARI key on the remote account'
item.value['FR'] = 'Autoriser cette clé ARI sur le compte distant'
item.value['ES'] = 'Autorizar esta clave de ARI en la cuenta remota'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_899B8231D9BA', kind='text')
item.value['ENG'] = (
    'ARI runs ssh-copy-id to install only its public key on the remote '
    'account. Enter the password for that remote account or its MFA '
    'response if requested. Skip this if the migrated key already '
    'works. For Alliance, register the public key in CCDB instead.'
)
item.value['FR'] = (
    'ARI lance ssh-copy-id pour installer uniquement sa clé publique '
    'sur le compte distant. Saisissez le mot de passe de ce compte ou '
    'sa réponse MFA si demandé. Ignorez cette étape si la clé migrée '
    'fonctionne déjà. Pour Alliance, enregistrez la clé publique dans '
    'CCDB.'
)
item.value['ES'] = (
    'ARI ejecuta ssh-copy-id para instalar solo su clave pública en la '
    'cuenta remota. Introduzca la contraseña de esa cuenta o su '
    'respuesta MFA si se solicita. Omita este paso si la clave migrada '
    'ya funciona. Para Alliance, registre la clave pública en CCDB.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BCC928212C21', kind='text')
item.value['ENG'] = 'Confirm ARI can connect unattended'
item.value['FR'] = 'Confirmer l’accès ARI sans intervention'
item.value['ES'] = 'Confirmar que ARI puede conectarse sin intervención'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BAFCF6718444', kind='text')
item.value['ENG'] = (
    'Run this after the steps above. ARI tests the jump chain, login '
    'without password prompts, and SFTP. A successful interactive login '
    'alone is not enough. Then test the actual mount, database, or '
    'queue on its own admin page.'
)
item.value['FR'] = (
    'Après les étapes précédentes, ARI teste les rebonds, la connexion '
    'sans invite et SFTP. Une connexion interactive réussie ne suffit '
    'pas. Testez ensuite le montage, la base ou la file sur sa propre '
    'page d’administration.'
)
item.value['ES'] = (
    'Tras los pasos anteriores, ARI prueba los saltos, el acceso sin '
    'preguntas de contraseña y SFTP. Un acceso interactivo correcto no '
    'basta. Pruebe después el montaje, la base de datos o la cola en su '
    'propia página de administración.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EC4B755207A2', kind='text')
item.value['ENG'] = 'Optional: password or MFA session reuse'
item.value['FR'] = (
    'Facultatif : réutiliser une session avec mot de passe ou MFA'
)
item.value['ES'] = 'Opcional: reutilizar una sesión con contraseña o MFA'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_592531ACC117', kind='text')
item.value['ENG'] = (
    'If this site requires a password or MFA for each new connection, '
    'start a reusable authenticated session on ARI. This does not save '
    'the password or remove MFA requirements. It must be renewed after '
    'expiry, network loss, or an ARI server restart.'
)
item.value['FR'] = (
    'Si le site exige un mot de passe ou MFA à chaque connexion, ouvrez '
    'une session authentifiée réutilisable sur ARI. Cela ne conserve '
    'pas le mot de passe et ne supprime pas MFA. Renouvelez-la après '
    'expiration, coupure réseau ou redémarrage ARI.'
)
item.value['ES'] = (
    'Si el sitio exige contraseña o MFA en cada conexión, inicie una '
    'sesión autenticada reutilizable en ARI. No guarda la contraseña ni '
    'elimina MFA. Debe renovarse tras caducar, perder la red o '
    'reiniciar el servidor ARI.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0C1A14475658', kind='text')
item.value['ENG'] = (
    'Run these commands while logged into the named remote account, not '
    'in the ARI account or your browser computer account. They '
    'authorize the public key only. For Alliance, register the public '
    'key in CCDB instead.'
)
item.value['FR'] = (
    'Exécutez ces commandes connecté au compte distant indiqué, pas au '
    'compte ARI ou à celui du navigateur. Elles autorisent uniquement '
    'la clé publique. Pour Alliance, utilisez CCDB.'
)
item.value['ES'] = (
    'Ejecute estos comandos dentro de la cuenta remota indicada, no en '
    'la cuenta ARI ni la del navegador. Solo autorizan la clave '
    'pública. Para Alliance, use CCDB.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B117B94E0ED8', kind='text')
item.value['ENG'] = 'Currently used'
item.value['FR'] = 'Utilisation actuelle'
item.value['ES'] = 'Uso actual'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_01B99018D649', kind='text')
item.value['ENG'] = (
    'M: mounts. D: database tunnels. Q: queues. Open the corresponding '
    'admin page to change machine links.'
)
item.value['FR'] = (
    'M : montages. D : tunnels de base de données. Q : files. Ouvrez la '
    'page correspondante pour modifier les associations.'
)
item.value['ES'] = (
    'M : montajes. D : túneles de base de datos. Q : colas. Abra la '
    'página correspondiente para cambiar vínculos.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_88BB64DF5D70', kind='text')
item.value['ENG'] = 'Add new machine manually'
item.value['FR'] = 'Ajouter une machine manuellement'
item.value['ES'] = 'Añadir una máquina manualmente'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B0A0E77537D5', kind='text')
item.value['ENG'] = 'Add new machine from SSH config'
item.value['FR'] = 'Ajouter une machine depuis la configuration SSH'
item.value['ES'] = 'Añadir una máquina desde la configuración SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E03E7B3AE9D7', kind='text')
item.value['ENG'] = 'Save and set up'
item.value['FR'] = 'Enregistrer et configurer'
item.value['ES'] = 'Guardar y configurar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1E1EF0D4C6AE', kind='text')
item.value['ENG'] = '1. Local key'
item.value['FR'] = '1. Clé locale'
item.value['ES'] = '1. Clave local'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_82A147D769DD', kind='text')
item.value['ENG'] = 'Local key'
item.value['FR'] = 'Clé locale'
item.value['ES'] = 'Clave local'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9BF9E9DDC8FC', kind='text')
item.value['ENG'] = 'Verify the remote host'
item.value['FR'] = 'Vérifier l’hôte distant'
item.value['ES'] = 'Verificar el host remoto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_78EA3A7D377A', kind='text')
item.value['ENG'] = 'Authorize access'
item.value['FR'] = 'Autoriser l’accès'
item.value['ES'] = 'Autorizar el acceso'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A9E8FF632D65', kind='text')
item.value['ENG'] = 'Test this server'
item.value['FR'] = 'Tester ce serveur'
item.value['ES'] = 'Probar este servidor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3A1171444F6D', kind='text')
item.value['ENG'] = '2. Verify the remote host'
item.value['FR'] = '2. Vérifier l’hôte distant'
item.value['ES'] = '2. Verificar el host remoto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_08E7ABCEE6DC', kind='text')
item.value['ENG'] = '3. Authorize access'
item.value['FR'] = '3. Autoriser l’accès'
item.value['ES'] = '3. Autorizar el acceso'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_26DA12B21A55', kind='text')
item.value['ENG'] = '4. Test this server'
item.value['FR'] = '4. Tester ce serveur'
item.value['ES'] = '4. Probar este servidor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E8FE3A2DC872', kind='text')
item.value['ENG'] = 'Remote authorization commands'
item.value['FR'] = 'Commandes d’autorisation distante'
item.value['ES'] = 'Comandos de autorización remota'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0E8DE6CB112E', kind='text')
item.value['ENG'] = 'Advanced diagnostics'
item.value['FR'] = 'Diagnostics avancés'
item.value['ES'] = 'Diagnósticos avanzados'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_838AE6F2A6DF', kind='text')
item.value['ENG'] = 'Verbose log'
item.value['FR'] = 'Journal détaillé'
item.value['ES'] = 'Registro detallado'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BD8E29659E0B', kind='text')
item.value['ENG'] = 'Copy log'
item.value['FR'] = 'Copier le journal'
item.value['ES'] = 'Copiar registro'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_65BB1B78BE82', kind='text')
item.value['ENG'] = 'Machine'
item.value['FR'] = 'Machine'
item.value['ES'] = 'Máquina'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2940FF1E5FDE', kind='text')
item.value['ENG'] = 'Machines'
item.value['FR'] = 'Machines'
item.value['ES'] = 'Máquinas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E8FD41FAAB86', kind='text')
item.value['ENG'] = 'Jump machine'
item.value['FR'] = 'Machine de rebond'
item.value['ES'] = 'Máquina de salto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D75B2349294E', kind='text')
item.value['ENG'] = 'This server'
item.value['FR'] = 'Ce serveur'
item.value['ES'] = 'Este servidor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6DFA9D24E764', kind='text')
item.value['ENG'] = 'Machine alias'
item.value['FR'] = 'Alias de machine'
item.value['ES'] = 'Alias de máquina'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C0B4028BC4A2', kind='text')
item.value['ENG'] = 'Machine definition'
item.value['FR'] = 'Définition de machine'
item.value['ES'] = 'Definición de máquina'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B17DC791DDFE', kind='text')
item.value['ENG'] = 'SSH port'
item.value['FR'] = 'Port SSH'
item.value['ES'] = 'Puerto SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AC0FCE48CF96', kind='text')
item.value['ENG'] = 'Test all machines'
item.value['FR'] = 'Tester toutes les machines'
item.value['ES'] = 'Probar todas las máquinas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CE6F7C681373', kind='text')
item.value['ENG'] = (
    'A reusable ARI machine definition selected by mounts, database '
    'tunnels and queues.'
)
item.value['FR'] = (
    'Une définition de machine ARI réutilisable par les montages, '
    'tunnels de base de données et files.'
)
item.value['ES'] = (
    'Una definición de máquina ARI reutilizable por montajes, túneles '
    'de base de datos y colas.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_14B796C8AF07', kind='text')
item.value['ENG'] = (
    'The remote SSH account, hostname and SSH port. This is not the ARI '
    'server.'
)
item.value['FR'] = (
    'Le compte SSH distant, le nom d’hôte et le port SSH. Ce n’est pas '
    'le serveur ARI.'
)
item.value['ES'] = (
    'La cuenta SSH remota, el nombre de host y el puerto SSH. No es el '
    'servidor ARI.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0585B9A9B292', kind='text')
item.value['ENG'] = (
    'An intermediary SSH machine used to reach the destination. '
    'Configure and test it first.'
)
item.value['FR'] = (
    'Une machine SSH intermédiaire pour atteindre la destination. '
    'Configurez-la et testez-la en premier.'
)
item.value['ES'] = (
    'Una máquina SSH intermediaria para alcanzar el destino. '
    'Configúrela y pruébela primero.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7492D53B10C6', kind='text')
item.value['ENG'] = (
    'Key readiness and the last test on this ARI server only. '
    'Credentials and test results are not synced.'
)
item.value['FR'] = (
    'L’état de la clé et le dernier test sur ce serveur ARI uniquement. '
    'Identifiants et résultats ne sont pas synchronisés.'
)
item.value['ES'] = (
    'El estado de la clave y la última prueba solo en este servidor '
    'ARI. Las credenciales y los resultados no se sincronizan.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0DE5A96C4612', kind='text')
item.value['ENG'] = (
    'Edit the shared definition, configure local access, test this '
    'server or delete an unused machine.'
)
item.value['FR'] = (
    'Modifier la définition partagée, configurer l’accès local, tester '
    'ce serveur ou supprimer une machine inutilisée.'
)
item.value['ES'] = (
    'Editar la definición compartida, configurar el acceso local, '
    'probar este servidor o eliminar una máquina sin uso.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_622180DA7A93', kind='text')
item.value['ENG'] = (
    'A stable name shared between ARI servers. ARI creates its own '
    'isolated SSH alias; existing user aliases are unchanged.'
)
item.value['FR'] = (
    'Un nom stable partagé entre serveurs ARI. ARI crée son propre '
    'alias SSH isolé sans modifier les alias existants.'
)
item.value['ES'] = (
    'Un nombre estable compartido entre servidores ARI. ARI crea su '
    'propio alias SSH aislado sin cambiar los existentes.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4314D9A22DC3', kind='text')
item.value['ENG'] = (
    'The destination DNS name or IP address. A jump machine can provide '
    'access to an internal host.'
)
item.value['FR'] = (
    'Le nom DNS ou l’adresse IP de destination. Une machine de rebond '
    'peut donner accès à un hôte interne.'
)
item.value['ES'] = (
    'El nombre DNS o la dirección IP del destino. Una máquina de salto '
    'permite acceder a un host interno.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E25A9AEC2698', kind='text')
item.value['ENG'] = (
    'The login account on the destination machine, which may differ '
    'from your ARI username.'
)
item.value['FR'] = (
    'Le compte de connexion sur la destination, qui peut différer de '
    'votre nom d’utilisateur ARI.'
)
item.value['ES'] = (
    'La cuenta de acceso al destino, que puede diferir de su usuario '
    'ARI.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F827D1F6F49D', kind='text')
item.value['ENG'] = (
    'The destination SSH service port, not the database or queue '
    'dashboard port.'
)
item.value['FR'] = (
    'Le port du service SSH distant, pas celui de la base de données ou '
    'du tableau de bord de file.'
)
item.value['ES'] = (
    'El puerto del servicio SSH del destino, no el de la base de datos '
    'ni del panel de cola.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_79B3E3EA6ECA', kind='text')
item.value['ENG'] = (
    'Keep an authenticated SSH master for reuse after password or MFA '
    'login. Sessions can expire and need reauthentication.'
)
item.value['FR'] = (
    'Conserver une connexion SSH authentifiée après mot de passe ou '
    'MFA. Les sessions peuvent expirer et nécessiter une nouvelle '
    'authentification.'
)
item.value['ES'] = (
    'Mantener una conexión SSH autenticada tras contraseña o MFA. Las '
    'sesiones pueden caducar y necesitar nueva autenticación.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E0DCA032F634', kind='text')
item.value['ENG'] = (
    'A saved report may contain unavailable or failed checks. Copy or '
    'download it to review the details before sharing.'
)
item.value['FR'] = (
    'Un rapport enregistré peut contenir des vérifications '
    'indisponibles ou échouées. Copiez-le ou téléchargez-le pour '
    'examiner les détails avant de le partager.'
)
item.value['ES'] = (
    'Un informe guardado puede contener comprobaciones no disponibles o '
    'fallidas. Cópielo o descárguelo para revisar los detalles antes de '
    'compartirlo.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DBDC66D9AA56', kind='text')
item.value['ENG'] = 'Too many requests. Wait a moment and try again.'
item.value['FR'] = 'Trop de requêtes. Attendez un instant et réessayez.'
item.value['ES'] = (
    'Demasiadas solicitudes. Espere un momento y vuelva a intentarlo.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A9D0649046A9', kind='text')
item.value['ENG'] = 'Copy Report'
item.value['FR'] = 'Copier le rapport'
item.value['ES'] = 'Copiar informe'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E2861DF9B263', kind='text')
item.value['ENG'] = 'Report copied to clipboard.'
item.value['FR'] = 'Rapport copié dans le presse-papiers.'
item.value['ES'] = 'Informe copiado al portapapeles.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F498AA879CEC', kind='text')
item.value['ENG'] = 'Could not copy the report. Download it instead.'
item.value['FR'] = 'Impossible de copier le rapport. Téléchargez-le à la place.'
item.value['ES'] = 'No se pudo copiar el informe. Descárguelo en su lugar.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1599951883AC', kind='text')
item.value['ENG'] = 'Saved Reports'
item.value['FR'] = 'Rapports enregistrés'
item.value['ES'] = 'Informes guardados'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4A10FD636901', kind='text')
item.value['ENG'] = 'No saved reports'
item.value['FR'] = 'Aucun rapport enregistré'
item.value['ES'] = 'No hay informes guardados'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_983707B0EAEA', kind='text')
item.value['ENG'] = 'Create Share Link'
item.value['FR'] = 'Créer un lien de partage'
item.value['ES'] = 'Crear enlace para compartir'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8B8BCB12E3C2', kind='text')
item.value['ENG'] = 'Revoke Share Link'
item.value['FR'] = 'Révoquer le lien de partage'
item.value['ES'] = 'Revocar enlace compartido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A2D9E35F2E2B', kind='text')
item.value['ENG'] = 'Delete Report'
item.value['FR'] = 'Supprimer le rapport'
item.value['ES'] = 'Eliminar informe'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6570C62FE1CC', kind='text')
item.value['ENG'] = 'Copy Share URL'
item.value['FR'] = "Copier l'URL de partage"
item.value['ES'] = 'Copiar URL para compartir'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_02D1F28F3E6E', kind='text')
item.value['ENG'] = 'Delete this saved report and revoke its share link?'
item.value['FR'] = (
    'Supprimer ce rapport enregistré et révoquer son lien de partage ?'
)
item.value['ES'] = (
    '¿Eliminar este informe guardado y revocar su enlace compartido?'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_572155DE528F', kind='text')
item.value['ENG'] = 'Saved report deleted.'
item.value['FR'] = 'Rapport enregistré supprimé.'
item.value['ES'] = 'Informe guardado eliminado.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3D85313B9A6F', kind='text')
item.value['ENG'] = 'Share link created. Share it only with trusted people.'
item.value['FR'] = (
    'Lien de partage créé. Transmettez-le uniquement à des personnes de '
    'confiance.'
)
item.value['ES'] = 'Enlace creado. Compártalo solo con personas de confianza.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9C99F302DD57', kind='text')
item.value['ENG'] = 'Share link revoked.'
item.value['FR'] = 'Lien de partage révoqué.'
item.value['ES'] = 'Enlace compartido revocado.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0B5B9F2EB6B2', kind='text')
item.value['ENG'] = 'Shared Diagnostic Report'
item.value['FR'] = 'Rapport de diagnostic partagé'
item.value['ES'] = 'Informe de diagnóstico compartido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_57971E2D111D', kind='text')
item.value['ENG'] = 'Loading shared report...'
item.value['FR'] = 'Chargement du rapport partagé...'
item.value['ES'] = 'Cargando informe compartido...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_884CA8497389', kind='text')
item.value['ENG'] = (
    'This report is unavailable, expired, or its link was revoked.'
)
item.value['FR'] = (
    'Ce rapport est indisponible, expiré ou son lien a été révoqué.'
)
item.value['ES'] = (
    'El informe no está disponible, ha caducado o su enlace fue '
    'revocado.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E2F6BB00F621', kind='text')
item.value['ENG'] = 'Shared report loaded.'
item.value['FR'] = 'Rapport partagé chargé.'
item.value['ES'] = 'Informe compartido cargado.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A1E30910C141', kind='text')
item.value['ENG'] = 'Copy wget Command'
item.value['FR'] = 'Copier la commande wget'
item.value['ES'] = 'Copiar comando wget'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_63677AE3BED5', kind='text')
item.value['ENG'] = 'Reports are saved privately for 24 hours after collection.'
item.value['FR'] = (
    'Les rapports sont conservés en privé pendant 24 heures après leur '
    'collecte.'
)
item.value['ES'] = (
    'Los informes se guardan de forma privada durante 24 horas después '
    'de su recopilación.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_887599841D9E', kind='text')
item.value['ENG'] = (
    'Each completed report gets a share link and wget command straight '
    'away. Anyone with either can read the entire report until it '
    'expires or the link is revoked. Creating a new link replaces the '
    'previous one.'
)
item.value['FR'] = (
    'Chaque rapport terminé reçoit immédiatement un lien de partage et '
    "une commande wget. Toute personne disposant de l'un ou de l'autre "
    "peut lire le rapport entier jusqu'à son expiration ou la "
    'révocation du lien. Créer un nouveau lien remplace le précédent.'
)
item.value['ES'] = (
    'Cada informe completado recibe de inmediato un enlace para '
    'compartir y un comando wget. Quien tenga cualquiera de los dos '
    'puede leer el informe completo hasta que caduque o se revoque el '
    'enlace. Crear un nuevo enlace reemplaza al anterior.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3E5783FE82E7', kind='text')
item.value['ENG'] = (
    'Run the wget command on the target machine to save the report as a '
    'JSON file. The command contains the share secret; treat it like '
    'the share URL.'
)
item.value['FR'] = (
    'Exécutez la commande wget sur la machine cible pour enregistrer le '
    'rapport dans un fichier JSON. La commande contient le secret de '
    "partage ; traitez-la comme l'URL de partage."
)
item.value['ES'] = (
    'Ejecute el comando wget en la máquina de destino para guardar el '
    'informe como archivo JSON. El comando contiene el secreto '
    'compartido; trátelo como la URL para compartir.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F243F5AFBE9E', kind='text')
item.value['ENG'] = (
    'Report ready. Copy, download, or share it from Saved Reports.'
)
item.value['FR'] = (
    'Rapport prêt. Copiez-le, téléchargez-le ou partagez-le depuis '
    'Rapports enregistrés.'
)
item.value['ES'] = (
    'Informe listo. Cópielo, descárguelo o compártalo desde Informes '
    'guardados.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_038E711F5B8D', kind='text')
item.value['ENG'] = (
    'Collection in progress. The report appears in Saved Reports when '
    'it finishes.'
)
item.value['FR'] = (
    'Collecte en cours. Le rapport apparaîtra dans Rapports enregistrés '
    'une fois terminé.'
)
item.value['ES'] = (
    'Recopilación en curso. El informe aparecerá en Informes guardados '
    'cuando termine.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_080A9319C26D', kind='text')
item.value['ENG'] = 'Share URL copied to clipboard.'
item.value['FR'] = 'URL de partage copiée dans le presse-papiers.'
item.value['ES'] = 'URL para compartir copiada al portapapeles.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2C135373A1C9', kind='text')
item.value['ENG'] = 'wget command copied to clipboard.'
item.value['FR'] = 'Commande wget copiée dans le presse-papiers.'
item.value['ES'] = 'Comando wget copiado al portapapeles.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5B0F7590D06F', kind='text')
item.value['ENG'] = 'Collected'
item.value['FR'] = 'Collecté'
item.value['ES'] = 'Recopilado'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EF050958A001', kind='text')
item.value['ENG'] = 'Share Link'
item.value['FR'] = 'Lien de partage'
item.value['ES'] = 'Enlace compartido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A733B809D2F1', kind='text')
item.value['ENG'] = 'Active'
item.value['FR'] = 'Actif'
item.value['ES'] = 'Activo'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0872BF81FDC2', kind='text')
item.value['ENG'] = 'Not shared'
item.value['FR'] = 'Non partagé'
item.value['ES'] = 'No compartido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1F9C16851A54', kind='text')
item.value['ENG'] = 'Select at least one profile above before generating a key.'
item.value['FR'] = (
    'Sélectionnez au moins un profil ci-dessus avant de générer une '
    'clé.'
)
item.value['ES'] = (
    'Seleccione al menos un perfil arriba antes de generar una clave.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2821D29E64F1', kind='text')
item.value['ENG'] = 'Download Report'
item.value['FR'] = 'Télécharger le rapport'
item.value['ES'] = 'Descargar informe'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_22220FA798FC', kind='text')
item.value['ENG'] = 'Loading shared Gaia reference stars...'
item.value['FR'] = 'Chargement des étoiles de référence Gaia partagées...'
item.value['ES'] = 'Cargando estrellas de referencia Gaia compartidas...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FC8069DE0EA8', kind='text')
item.value['ENG'] = (
    'Gaia reference stars are unavailable. The target is shown alone; '
    'try reloading the plot later.'
)
item.value['FR'] = (
    'Les étoiles de référence Gaia sont indisponibles. La cible est '
    'affichée seule ; réessayez de recharger le graphique plus tard.'
)
item.value['ES'] = (
    'Las estrellas de referencia Gaia no están disponibles. Se muestra '
    'solo el objeto; intente recargar el gráfico más tarde.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FC52D127B097', kind='text')
item.value['ENG'] = 'Report collection progress'
item.value['FR'] = 'Progression de la collecte du rapport'
item.value['ES'] = 'Progreso de la recopilación del informe'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C386CD1E1BDA', kind='text')
item.value['ENG'] = 'Inspecting runtime'
item.value['FR'] = "Inspection de l'environnement d'exécution"
item.value['ES'] = 'Inspeccionando el entorno de ejecución'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_39AC31F6C4D0', kind='text')
item.value['ENG'] = 'Collecting linked queues'
item.value['FR'] = 'Collecte des files associées'
item.value['ES'] = 'Recopilando colas vinculadas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8C7305B5C176', kind='text')
item.value['ENG'] = 'Checking profile paths'
item.value['FR'] = 'Vérification des chemins du profil'
item.value['ES'] = 'Comprobando rutas del perfil'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C78F49BB99CD', kind='text')
item.value['ENG'] = 'Inspecting cached tables'
item.value['FR'] = 'Inspection des tableaux en cache'
item.value['ES'] = 'Inspeccionando tablas en caché'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_273F788B6CCC', kind='text')
item.value['ENG'] = 'Checking task manifests'
item.value['FR'] = 'Vérification des manifestes des tâches'
item.value['ES'] = 'Comprobando manifiestos de tareas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6DD2DAAA5337', kind='text')
item.value['ENG'] = 'Inspecting task schedules'
item.value['FR'] = 'Inspection des plannings des tâches'
item.value['ES'] = 'Inspeccionando programación de tareas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3549665C3ED6', kind='text')
item.value['ENG'] = 'Querying live database'
item.value['FR'] = 'Interrogation de la base de données'
item.value['ES'] = 'Consultando la base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B1503836C800', kind='text')
item.value['ENG'] = 'Reading recipe log tails'
item.value['FR'] = 'Lecture des extraits de journaux de recettes'
item.value['ES'] = 'Leyendo finales de registros de recetas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_77394309A6C3', kind='text')
item.value['ENG'] = 'Checking products and FITS headers'
item.value['FR'] = 'Vérification des produits et des en-têtes FITS'
item.value['ES'] = 'Comprobando productos y cabeceras FITS'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FDB8515B4DCF', kind='text')
item.value['ENG'] = 'Redacting and preparing report'
item.value['FR'] = 'Masquage et préparation du rapport'
item.value['ES'] = 'Depurando y preparando el informe'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2526507EA6DA', kind='text')
item.value['ENG'] = 'Finishing report'
item.value['FR'] = 'Finalisation du rapport'
item.value['ES'] = 'Finalizando el informe'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CF2D4FB07591', kind='text')
item.value['ENG'] = 'Report collection failed. Please try again.'
item.value['FR'] = 'La collecte du rapport a échoué. Veuillez réessayer.'
item.value['ES'] = 'La recopilación del informe falló. Vuelva a intentarlo.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F3B610F6E4CC', kind='text')
item.value['ENG'] = (
    'The server stopped during collection. Please collect again.'
)
item.value['FR'] = (
    "Le serveur s'est arrêté pendant la collecte. Veuillez la relancer."
)
item.value['ES'] = (
    'El servidor se detuvo durante la recopilación. Vuelva a iniciarla.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2974C2932EF6', kind='text')
item.value['ENG'] = 'Could not check the collection. Refresh to reconnect.'
item.value['FR'] = (
    'Impossible de vérifier la collecte. Actualisez pour vous '
    'reconnecter.'
)
item.value['ES'] = (
    'No se pudo comprobar la recopilación. Actualice para reconectar.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AF4331E66E5F', kind='text')
item.value['ENG'] = 'Copy unavailable; select the text.'
item.value['FR'] = 'Copie indisponible ; sélectionnez le texte.'
item.value['ES'] = 'Copia no disponible; seleccione el texto.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A0BAD1B9BC9D', kind='text')
item.value['ENG'] = 'Diagnostics guide'
item.value['FR'] = 'Guide des diagnostics'
item.value['ES'] = 'Guía de diagnósticos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_21889C43BAB7', kind='text')
item.value['ENG'] = 'Profile scope'
item.value['FR'] = 'Portée des profils'
item.value['ES'] = 'Alcance de los perfiles'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0A20D18B7146', kind='text')
item.value['ENG'] = 'Key and remote access guide'
item.value['FR'] = "Guide des clés et de l'accès à distance"
item.value['ES'] = 'Guía de claves y acceso remoto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B97CADA33C30', kind='text')
item.value['ENG'] = 'Report options and contents'
item.value['FR'] = 'Options et contenu du rapport'
item.value['ES'] = 'Opciones y contenido del informe'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FFDDE46A9325', kind='text')
item.value['ENG'] = (
    'Collect read-only diagnostics for an APERO profile or grant '
    'temporary access to a trusted collaborator investigating a '
    'problem.'
)
item.value['FR'] = (
    'Recueillez des diagnostics en lecture seule pour un profil APERO '
    'ou accordez un accès temporaire à un collaborateur de confiance '
    'qui examine un problème.'
)
item.value['ES'] = (
    'Recopile diagnósticos de solo lectura para un perfil APERO o '
    'conceda acceso temporal a un colaborador de confianza que '
    'investigue un problema.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6AC854ABE5AA', kind='text')
item.value['ENG'] = (
    'Inspect a profile to investigate missing products, slow pages, '
    'processing failures, or queue statistics. Reports are read-only '
    'and do not rerun processing or refresh caches.'
)
item.value['FR'] = (
    'Examinez un profil pour comprendre les produits manquants, les '
    'pages lentes, les échecs de traitement ou les statistiques de '
    'file. Les rapports sont en lecture seule et ne relancent ni les '
    'traitements ni les caches.'
)
item.value['ES'] = (
    'Examine un perfil para investigar productos ausentes, páginas '
    'lentas, fallos de procesamiento o estadísticas de cola. Los '
    'informes son de solo lectura y no ejecutan procesos ni actualizan '
    'cachés.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_235004D7F989', kind='text')
item.value['ENG'] = (
    'Select the profiles a diagnostic key may access. The report below '
    'uses its own profile selector; selecting a profile here does not '
    'collect a report.'
)
item.value['FR'] = (
    'Sélectionnez les profils accessibles à une clé de diagnostic. Le '
    'rapport ci-dessous possède son propre sélecteur ; cette sélection '
    'ne crée pas de rapport.'
)
item.value['ES'] = (
    'Seleccione los perfiles accesibles con una clave de diagnóstico. '
    'El informe inferior tiene su propio selector; esta selección no '
    'genera ningún informe.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8781BC6EE42C', kind='text')
item.value['ENG'] = (
    'Generate a key only when a trusted collaborator needs to collect '
    'diagnostics from this ARI server. It grants read-only access to '
    'the selected profiles, expires after 1 to 24 hours, and can be '
    'revoked here. A key is not needed to collect a report on this '
    'page.'
)
item.value['FR'] = (
    "Générez une clé uniquement lorsqu'un collaborateur de confiance "
    'doit recueillir des diagnostics sur ce serveur ARI. Elle donne un '
    'accès en lecture seule aux profils sélectionnés, expire après 1 à '
    "24 heures et peut être révoquée ici. Aucune clé n'est nécessaire "
    'pour créer un rapport sur cette page.'
)
item.value['ES'] = (
    'Genere una clave solo cuando un colaborador de confianza necesite '
    'recopilar diagnósticos de este servidor ARI. Concede acceso de '
    'solo lectura a los perfiles seleccionados, caduca entre 1 y 24 '
    'horas y se puede revocar aquí. No se necesita una clave para '
    'generar un informe en esta página.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8CD7133D57F1', kind='text')
item.value['ENG'] = (
    'The key is shown once. Share it privately, never in chat or a URL; '
    'the local command prompts for it without displaying it. HTTP sends '
    'keys and reports unencrypted, so use HTTPS or an SSH tunnel on '
    'untrusted networks.'
)
item.value['FR'] = (
    "La clé ne s'affiche qu'une fois. Transmettez-la en privé, jamais "
    'dans une conversation ni une URL ; la commande locale la demande '
    "sans l'afficher. HTTP transmet les clés et rapports sans "
    'chiffrement ; utilisez HTTPS ou un tunnel SSH sur les réseaux non '
    'fiables.'
)
item.value['ES'] = (
    'La clave se muestra una sola vez. Compártala de forma privada, '
    'nunca por chat ni en una URL; el comando local la solicita sin '
    'mostrarla. HTTP transmite claves e informes sin cifrar; use HTTPS '
    'o un túnel SSH en redes no fiables.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F1C333CCDA21', kind='text')
item.value['ENG'] = (
    'A report includes profile configuration and paths, cache and task '
    'state, manifests, and available linked queue diagnostics. With '
    'live database enabled it also includes indexed product counts and '
    'recent recipe records. Credentials are redacted; reports may still '
    'contain sensitive paths, logs, and science metadata.'
)
item.value['FR'] = (
    'Un rapport comprend la configuration et les chemins du profil, '
    "l'état des caches et des tâches, les manifestes et les diagnostics "
    'disponibles des files associées. Avec la base active, il comprend '
    'aussi les nombres de produits indexés et les recettes récentes. '
    'Les identifiants sont masqués, mais les chemins, journaux et '
    'métadonnées scientifiques peuvent être sensibles.'
)
item.value['ES'] = (
    'Un informe incluye configuración y rutas del perfil, estado de '
    'cachés y tareas, manifiestos y diagnósticos disponibles de colas '
    'vinculadas. Con la base activa incluye también recuentos de '
    'productos indexados y recetas recientes. Se ocultan las '
    'credenciales, pero las rutas, registros y metadatos científicos '
    'pueden ser sensibles.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D479D2E111FB', kind='text')
item.value['ENG'] = (
    'Object is an exact name. Leave it blank for profile-wide product '
    'counts without per-object tables or FITS samples. Recipe PID is an '
    'exact process identifier; leave it blank for the most recent '
    'recipe records.'
)
item.value['FR'] = (
    'Objet est un nom exact. Laissez-le vide pour les nombres de '
    'produits du profil sans tableaux par objet ni échantillons FITS. '
    'PID de recette est un identifiant exact ; laissez-le vide pour les '
    'recettes les plus récentes.'
)
item.value['ES'] = (
    'Objeto es un nombre exacto. Déjelo vacío para obtener recuentos '
    'del perfil sin tablas por objeto ni muestras FITS. PID de receta '
    'es un identificador exacto; déjelo vacío para las recetas más '
    'recientes.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8432E3FC9EAB', kind='text')
item.value['ENG'] = (
    'Include Log Tails adds up to three bounded, redacted recipe log '
    'excerpts selected from database records. It needs Live Database '
    'and accessible log files. Linked queue diagnostics may include '
    'their own bounded log excerpts regardless of this setting.'
)
item.value['FR'] = (
    "Inclure les extraits de journaux ajoute jusqu'à trois extraits "
    'limités et masqués sélectionnés dans la base. Cette option '
    'nécessite la base active et des fichiers accessibles. Les '
    'diagnostics des files associées peuvent inclure leurs propres '
    'extraits limités même si cette option est désactivée.'
)
item.value['ES'] = (
    'Incluir finales de registros añade hasta tres fragmentos limitados '
    'y depurados seleccionados de la base. Requiere la base activa y '
    'archivos accesibles. Los diagnósticos de colas vinculadas pueden '
    'incluir sus propios fragmentos limitados independientemente de '
    'esta opción.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B2D1A4650FA6', kind='text')
item.value['ENG'] = (
    'Live Database performs read-only queries for indexed products, '
    'database schemas, and recipe logs. Turn it off to avoid those '
    'queries; object product examples, FITS samples, and recipe log '
    'tails will then be unavailable.'
)
item.value['FR'] = (
    'La base active lance des requêtes en lecture seule sur les '
    'produits indexés, les schémas et les journaux de recettes. '
    'Désactivez-la pour éviter ces requêtes ; les exemples de produits, '
    'échantillons FITS et extraits des journaux de recettes seront '
    'alors indisponibles.'
)
item.value['ES'] = (
    'La base activa realiza consultas de solo lectura para productos '
    'indexados, esquemas y registros de recetas. Desactívela para '
    'evitarlas; los ejemplos de productos, muestras FITS y finales de '
    'registros de recetas no estarán disponibles.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EB94B605D926', kind='text')
item.value['ENG'] = 'GeoLite Location Database'
item.value['FR'] = 'Base de données de localisation GeoLite'
item.value['ES'] = 'Base de datos de ubicación GeoLite'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D76149DCADC6', kind='text')
item.value['ENG'] = (
    'Optional: enable country and region summaries for qualified user '
    'activity.'
)
item.value['FR'] = (
    'Facultatif : activer les résumés par pays et région pour '
    "l'activité utilisateur qualifiée."
)
item.value['ES'] = (
    'Opcional: habilitar resúmenes por país y región para la actividad '
    'de usuario cualificada.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A77D49AB65F1', kind='text')
item.value['ENG'] = (
    'Use the form below to install or update GeoLite2 City directly '
    'from this running ARI site. No setup rerun or server restart is '
    'needed.'
)
item.value['FR'] = (
    'Utilisez le formulaire ci-dessous pour installer ou actualiser '
    "GeoLite2 City directement depuis ARI. Il n'est pas nécessaire de "
    'relancer la configuration ni de redémarrer le serveur.'
)
item.value['ES'] = (
    'Use el formulario siguiente para instalar o actualizar GeoLite2 '
    'City directamente desde ARI. No es necesario volver a ejecutar la '
    'configuración ni reiniciar el servidor.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1B22DAB64B7B', kind='text')
item.value['ENG'] = 'Open GeoLite Location Database'
item.value['FR'] = 'Ouvrir la base de données de localisation GeoLite'
item.value['ES'] = 'Abrir la base de datos de ubicación GeoLite'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_49183B6143CF', kind='text')
item.value['ENG'] = (
    'Install or update the GeoLite2 City database from this running ARI '
    'site. This does not rerun setup.'
)
item.value['FR'] = (
    'Installez ou actualisez la base GeoLite2 City depuis ARI. Cela ne '
    'relance pas la configuration.'
)
item.value['ES'] = (
    'Instale o actualice la base GeoLite2 City desde ARI. Esto no '
    'vuelve a ejecutar la configuración.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BE80D413A0C6', kind='text')
item.value['ENG'] = 'MaxMind account and license key'
item.value['FR'] = 'Compte MaxMind et clé de licence'
item.value['ES'] = 'Cuenta MaxMind y clave de licencia'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_97F732D84B9D', kind='text')
item.value['ENG'] = 'Database status'
item.value['FR'] = 'État de la base de données'
item.value['ES'] = 'Estado de la base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DB2E321FA811', kind='text')
item.value['ENG'] = 'Database location'
item.value['FR'] = 'Emplacement de la base de données'
item.value['ES'] = 'Ubicación de la base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2FA872E088C3', kind='text')
item.value['ENG'] = 'Last successful update'
item.value['FR'] = 'Dernière mise à jour réussie'
item.value['ES'] = 'Última actualización correcta'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_62994DDFC5E3', kind='text')
item.value['ENG'] = 'Last download attempt'
item.value['FR'] = 'Dernière tentative de téléchargement'
item.value['ES'] = 'Último intento de descarga'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3A1E43548E77', kind='text')
item.value['ENG'] = 'Requests today'
item.value['FR'] = "Requêtes aujourd'hui"
item.value['ES'] = 'Solicitudes de hoy'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1052338C2E49', kind='text')
item.value['ENG'] = 'Total download requests'
item.value['FR'] = 'Nombre total de demandes de téléchargement'
item.value['ES'] = 'Total de solicitudes de descarga'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D20B297EE92E', kind='text')
item.value['ENG'] = 'Database preview'
item.value['FR'] = 'Aperçu de la base de données'
item.value['ES'] = 'Vista previa de la base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_64ABB3CF1559', kind='text')
item.value['ENG'] = 'Edition'
item.value['FR'] = 'Édition'
item.value['ES'] = 'Edición'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DE49C0ACDC4C', kind='text')
item.value['ENG'] = 'Build date'
item.value['FR'] = 'Date de génération'
item.value['ES'] = 'Fecha de compilación'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F0AC0ABFAE0F', kind='text')
item.value['ENG'] = 'IP version'
item.value['FR'] = 'Version IP'
item.value['ES'] = 'Versión IP'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_33960EA661E7', kind='text')
item.value['ENG'] = 'Database nodes'
item.value['FR'] = 'Nœuds de la base de données'
item.value['ES'] = 'Nodos de la base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9AC8C97BF73A', kind='text')
item.value['ENG'] = 'Record size'
item.value['FR'] = 'Taille des enregistrements'
item.value['ES'] = 'Tamaño de registro'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DB07BE184479', kind='text')
item.value['ENG'] = 'Languages'
item.value['FR'] = 'Langues'
item.value['ES'] = 'Idiomas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_80126D8E03D3', kind='text')
item.value['ENG'] = 'Install the database to preview its build metadata.'
item.value['FR'] = (
    'Installez la base pour afficher ses métadonnées de génération.'
)
item.value['ES'] = 'Instale la base para ver sus metadatos de compilación.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5D175AEE1BB8', kind='text')
item.value['ENG'] = 'Update health check'
item.value['FR'] = 'Vérification de mise à jour'
item.value['ES'] = 'Comprobación de actualización'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7356C93488AE', kind='text')
item.value['ENG'] = (
    'ARI suggests updating if the installed database is more than 30 '
    'days old. This check is local only and never contacts MaxMind.'
)
item.value['FR'] = (
    'ARI recommande une mise à jour si la base installée date de plus '
    'de 30 jours. Cette vérification est locale et ne contacte jamais '
    'MaxMind.'
)
item.value['ES'] = (
    'ARI recomienda actualizar si la base instalada tiene más de 30 '
    'días. Esta comprobación es local y nunca contacta con MaxMind.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CBE232CDF89E', kind='text')
item.value['ENG'] = 'Enable the GeoLite freshness check in Admin Health'
item.value['FR'] = (
    "Activer la vérification d'actualité de GeoLite dans l'état de "
    'santé Admin'
)
item.value['ES'] = (
    'Activar la comprobación de vigencia de GeoLite en Salud de '
    'Administración'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4F05E74E9817', kind='text')
item.value['ENG'] = 'Health-check setting saved.'
item.value['FR'] = 'Paramètre de vérification de santé enregistré.'
item.value['ES'] = 'Configuración de comprobación de estado guardada.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F3410C021524', kind='text')
item.value['ENG'] = 'Unable to save health setting.'
item.value['FR'] = (
    "Impossible d'enregistrer le paramètre de vérification de santé."
)
item.value['ES'] = (
    'No se pudo guardar la configuración de comprobación de estado.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2FC3CC65F831', kind='text')
item.value['ENG'] = 'No database installed; check skipped.'
item.value['FR'] = 'Aucune base installée ; vérification ignorée.'
item.value['ES'] = 'No hay base instalada; se omite la comprobación.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3D31839E09CF', kind='text')
item.value['ENG'] = 'GeoLite freshness check is disabled.'
item.value['FR'] = "La vérification d'actualité de GeoLite est désactivée."
item.value['ES'] = 'La comprobación de vigencia de GeoLite está desactivada.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2490F1C3E5C7', kind='text')
item.value['ENG'] = (
    'GeoLite database was last updated {days} days ago; consider '
    'updating it.'
)
item.value['FR'] = (
    'La base GeoLite a été mise à jour il y a {days} jours ; envisagez '
    "de l'actualiser."
)
item.value['ES'] = (
    'La base GeoLite se actualizó hace {days} días; considere '
    'actualizarla.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_216C55ADCD9E', kind='text')
item.value['ENG'] = 'GeoLite database is within the update window.'
item.value['FR'] = (
    'La base GeoLite est dans la période de mise à jour recommandée.'
)
item.value['ES'] = (
    'La base GeoLite está dentro del período recomendado de '
    'actualización.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6153B83AAD15', kind='text')
item.value['ENG'] = 'GeoLite database is installed, but update time is unknown.'
item.value['FR'] = (
    'La base GeoLite est installée, mais sa date de mise à jour est '
    'inconnue.'
)
item.value['ES'] = (
    'La base GeoLite está instalada, pero se desconoce cuándo se '
    'actualizó.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_032D9E9FFAB1', kind='text')
item.value['ENG'] = 'GeoLite database update time is invalid.'
item.value['FR'] = 'La date de mise à jour de la base GeoLite est invalide.'
item.value['ES'] = 'La fecha de actualización de la base GeoLite no es válida.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4D6E4E1DE71B', kind='text')
item.value['ENG'] = (
    'MaxMind currently limits GeoLite database downloads to 30 per '
    'account per day. ARI allows at most 3 attempts per day and '
    'enforces a one-hour cooldown.'
)
item.value['FR'] = (
    'MaxMind limite actuellement les téléchargements GeoLite à 30 par '
    'compte et par jour. ARI autorise au plus 3 tentatives par jour et '
    "impose un délai d'une heure entre elles."
)
item.value['ES'] = (
    'MaxMind limita actualmente las descargas de GeoLite a 30 por '
    'cuenta y día. ARI permite como máximo 3 intentos al día e impone '
    'una espera de una hora.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1B2E90DFC7CF', kind='text')
item.value['ENG'] = 'Create a free MaxMind GeoLite account'
item.value['FR'] = 'Créer un compte GeoLite MaxMind gratuit'
item.value['ES'] = 'Crear una cuenta gratuita de MaxMind GeoLite'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9CC041A32E17', kind='text')
item.value['ENG'] = 'Sign in and accept the GeoLite End User License Agreement.'
item.value['FR'] = (
    'Connectez-vous et acceptez le contrat de licence utilisateur final '
    'GeoLite.'
)
item.value['ES'] = (
    'Inicie sesión y acepte el acuerdo de licencia de usuario final de '
    'GeoLite.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0EA9F3F7CE71', kind='text')
item.value['ENG'] = 'Open Manage License Keys'
item.value['FR'] = 'Ouvrir la gestion des clés de licence'
item.value['ES'] = 'Abrir la gestión de claves de licencia'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_74EE2C82167E', kind='text')
item.value['ENG'] = (
    'Create a license key and enter it below with your account ID.'
)
item.value['FR'] = (
    'Créez une clé de licence et saisissez-la ci-dessous avec votre '
    'identifiant de compte.'
)
item.value['ES'] = (
    'Cree una clave de licencia e introdúzcala abajo junto con el ID de '
    'cuenta.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_13C1B23E3045', kind='text')
item.value['ENG'] = (
    'The account ID and license key are used only for the download. ARI '
    'does not save them.'
)
item.value['FR'] = (
    "L'identifiant de compte et la clé de licence servent uniquement au "
    'téléchargement. ARI ne les enregistre pas.'
)
item.value['ES'] = (
    'El ID de cuenta y la clave de licencia solo se usan para la '
    'descarga. ARI no los guarda.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_ED983DD7E7EF', kind='text')
item.value['ENG'] = (
    'MaxMind requires GeoLite databases to be kept current. Return to '
    'this page to update the database.'
)
item.value['FR'] = (
    'MaxMind exige que les bases GeoLite restent à jour. Revenez sur '
    'cette page pour actualiser la base.'
)
item.value['ES'] = (
    'MaxMind requiere mantener actualizadas las bases GeoLite. Vuelva a '
    'esta página para actualizarla.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CC074B721628', kind='text')
item.value['ENG'] = 'Review GeoLite terms'
item.value['FR'] = 'Consulter les conditions GeoLite'
item.value['ES'] = 'Consultar los términos de GeoLite'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4E90E15A8E08', kind='text')
item.value['ENG'] = 'Downloading and validating GeoLite2 City...'
item.value['FR'] = 'Téléchargement et validation de GeoLite2 City...'
item.value['ES'] = 'Descargando y validando GeoLite2 City...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_97E22452E84D', kind='text')
item.value['ENG'] = 'GeoLite update failed.'
item.value['FR'] = 'La mise à jour de GeoLite a échoué.'
item.value['ES'] = 'Falló la actualización de GeoLite.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8F09B02DB60F', kind='text')
item.value['ENG'] = 'GeoLite2 City database installed and active.'
item.value['FR'] = 'La base GeoLite2 City est installée et active.'
item.value['ES'] = 'La base GeoLite2 City está instalada y activa.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F681359789A1', kind='text')
item.value['ENG'] = (
    'After ARI starts, install or update GeoLite from the Admin Portal '
    'First Time Guide. You do not need to rerun setup.'
)
item.value['FR'] = (
    "Après le démarrage d'ARI, installez ou actualisez GeoLite dans le "
    "guide de première configuration du portail Admin. Il n'est pas "
    'nécessaire de relancer la configuration.'
)
item.value['ES'] = (
    'Después de iniciar ARI, instale o actualice GeoLite desde la guía '
    'de configuración inicial del Portal de Administración. No es '
    'necesario volver a ejecutar la configuración.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DCBFD8C81FFF', kind='text')
item.value['ENG'] = 'Submit GeoLite credentials over HTTPS or from localhost.'
item.value['FR'] = (
    'Saisissez les identifiants GeoLite via HTTPS ou depuis localhost.'
)
item.value['ES'] = (
    'Envíe las credenciales de GeoLite por HTTPS o desde localhost.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0F6816FD6D51', kind='text')
item.value['ENG'] = 'Request origin rejected.'
item.value['FR'] = "L'origine de la requête a été refusée."
item.value['ES'] = 'Se rechazó el origen de la solicitud.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5B262A72DD68', kind='text')
item.value['ENG'] = 'JSON request required.'
item.value['FR'] = 'Une requête JSON est requise.'
item.value['ES'] = 'Se requiere una solicitud JSON.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1D53FF4C3858', kind='text')
item.value['ENG'] = (
    'Use a MaxMind account ID and license key. The credentials are used '
    'only for the download and are not saved.'
)
item.value['FR'] = (
    'Utilisez un identifiant de compte MaxMind et une clé de licence. '
    'Ces identifiants servent uniquement au téléchargement et ne sont '
    'pas enregistrés.'
)
item.value['ES'] = (
    'Use un ID de cuenta MaxMind y una clave de licencia. Las '
    'credenciales solo se usan para la descarga y no se guardan.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AA019180EC2E', kind='text')
item.value['ENG'] = (
    'Restart ARI after installation. Keep the database current under '
    'MaxMind terms.'
)
item.value['FR'] = (
    "Redémarrez ARI après l'installation. Maintenez la base à jour "
    'conformément aux conditions de MaxMind.'
)
item.value['ES'] = (
    'Reinicie ARI después de la instalación. Mantenga la base '
    'actualizada según los términos de MaxMind.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5FBA60DC19EA', kind='text')
item.value['ENG'] = 'No GeoLite2 City database is installed.'
item.value['FR'] = "Aucune base de données GeoLite2 City n'est installée."
item.value['ES'] = 'No hay instalada una base de datos GeoLite2 City.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FC6DA1499238', kind='text')
item.value['ENG'] = 'Optional: Country and region statistics'
item.value['FR'] = 'Statistiques facultatives par pays et région'
item.value['ES'] = 'Estadísticas opcionales por país y región'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CD93FF491123', kind='text')
item.value['ENG'] = (
    'Install or refresh the GeoLite2 City database using a MaxMind '
    'account ID and license key. The credentials are used for this '
    'download only and are not saved. ARI stores the database locally '
    'under its cache.'
)
item.value['FR'] = (
    'Installez ou actualisez la base GeoLite2 City avec un identifiant '
    'de compte MaxMind et une clé de licence. Ces identifiants ne '
    "servent qu'à ce téléchargement et ne sont pas enregistrés. ARI "
    'stocke la base localement dans son cache.'
)
item.value['ES'] = (
    'Instale o actualice la base GeoLite2 City con un ID de cuenta '
    'MaxMind y una clave de licencia. Las credenciales solo se usan '
    'para esta descarga y no se guardan. ARI almacena la base '
    'localmente en su caché.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A521F88870AF', kind='text')
item.value['ENG'] = 'A GeoLite2 City database is installed.'
item.value['FR'] = 'Une base de données GeoLite2 City est installée.'
item.value['ES'] = 'Hay una base de datos GeoLite2 City instalada.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_15508062AE5C', kind='text')
item.value['ENG'] = (
    "GeoLite users must keep the database current under MaxMind's "
    'terms.'
)
item.value['FR'] = (
    'Les utilisateurs de GeoLite doivent maintenir la base à jour '
    'conformément aux conditions de MaxMind.'
)
item.value['ES'] = (
    'Los usuarios de GeoLite deben mantener la base actualizada según '
    'los términos de MaxMind.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2B0F054862D8', kind='text')
item.value['ENG'] = 'Review the'
item.value['FR'] = 'Consultez les'
item.value['ES'] = 'Consulte los'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_32E6B2BA3A29', kind='text')
item.value['ENG'] = 'GeoLite terms'
item.value['FR'] = 'conditions de GeoLite'
item.value['ES'] = 'términos de GeoLite'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7945500CF529', kind='text')
item.value['ENG'] = 'before downloading.'
item.value['FR'] = 'avant le téléchargement.'
item.value['ES'] = 'antes de descargar.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B41B1C9E59E9', kind='text')
item.value['ENG'] = 'MaxMind account ID'
item.value['FR'] = 'Identifiant de compte MaxMind'
item.value['ES'] = 'ID de cuenta de MaxMind'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5D4C648AF441', kind='text')
item.value['ENG'] = 'MaxMind license key'
item.value['FR'] = 'Clé de licence MaxMind'
item.value['ES'] = 'Clave de licencia de MaxMind'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_32B1FB93D94F', kind='text')
item.value['ENG'] = 'Sign up for a free MaxMind GeoLite account'
item.value['FR'] = 'Créer un compte GeoLite MaxMind gratuit'
item.value['ES'] = (
    'Registrarse para obtener una cuenta gratuita de MaxMind GeoLite'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BF01E57907EE', kind='text')
item.value['ENG'] = 'Get or manage a MaxMind license key'
item.value['FR'] = 'Obtenir ou gérer une clé de licence MaxMind'
item.value['ES'] = 'Obtener o administrar una clave de licencia de MaxMind'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A888E59F285A', kind='text')
item.value['ENG'] = (
    'I have permission to download GeoLite and agree to its terms.'
)
item.value['FR'] = (
    "Je suis autorisé à télécharger GeoLite et j'accepte ses "
    'conditions.'
)
item.value['ES'] = 'Tengo permiso para descargar GeoLite y acepto sus términos.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A479C9C34E87', kind='text')
item.value['ENG'] = 'Download'
item.value['FR'] = 'Télécharger'
item.value['ES'] = 'Descargar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FB91E24FA52D', kind='text')
item.value['ENG'] = 'Update'
item.value['FR'] = 'Actualiser'
item.value['ES'] = 'Actualizar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_91B969EDAFF1', kind='text')
item.value['ENG'] = 'GeoLite database'
item.value['FR'] = 'la base de données GeoLite'
item.value['ES'] = 'la base de datos GeoLite'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3A8ADCBEC519', kind='text')
item.value['ENG'] = 'The setup form expired. Reload the page and try again.'
item.value['FR'] = (
    'Le formulaire de configuration a expiré. Rechargez la page et '
    'réessayez.'
)
item.value['ES'] = (
    'El formulario de configuración caducó. Recargue la página e '
    'inténtelo de nuevo.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F2E5CFD17929', kind='text')
item.value['ENG'] = 'Complete APERO RI setup before installing GeoLite.'
item.value['FR'] = (
    "Terminez la configuration d'APERO RI avant d'installer GeoLite."
)
item.value['ES'] = (
    'Complete la configuración de APERO RI antes de instalar GeoLite.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_45A741A787C7', kind='text')
item.value['ENG'] = 'Submit GeoLite credentials from localhost or use HTTPS.'
item.value['FR'] = (
    'Saisissez les identifiants GeoLite depuis localhost ou utilisez '
    'HTTPS.'
)
item.value['ES'] = (
    'Envíe las credenciales de GeoLite desde localhost o use HTTPS.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A0CE2E747E0E', kind='text')
item.value['ENG'] = 'TEST MODE: GeoLite was not downloaded.'
item.value['FR'] = "MODE TEST : GeoLite n'a pas été téléchargé."
item.value['ES'] = 'MODO DE PRUEBA: no se descargó GeoLite.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8131E722FD03', kind='text')
item.value['ENG'] = 'Accept the GeoLite terms before downloading the database.'
item.value['FR'] = (
    'Acceptez les conditions de GeoLite avant de télécharger la base.'
)
item.value['ES'] = 'Acepte los términos de GeoLite antes de descargar la base.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_757CAC33B38B', kind='text')
item.value['ENG'] = (
    'GeoLite download failed. Check the account ID, license key, '
    'network access, and database permission.'
)
item.value['FR'] = (
    "Échec du téléchargement GeoLite. Vérifiez l'identifiant du compte, "
    "la clé de licence, l'accès réseau et les autorisations de la base."
)
item.value['ES'] = (
    'No se pudo descargar GeoLite. Compruebe el ID de cuenta, la clave '
    'de licencia, el acceso a la red y los permisos de la base.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EB0D7CE72761', kind='text')
item.value['ENG'] = 'GeoLite2 City database installed. Restart ARI to use it.'
item.value['FR'] = (
    'La base GeoLite2 City est installée. Redémarrez ARI pour '
    "l'utiliser."
)
item.value['ES'] = 'Se instaló la base GeoLite2 City. Reinicie ARI para usarla.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_07F0D6E5A2E9', kind='text')
item.value['ENG'] = 'MaxMind account ID and license key are required.'
item.value['FR'] = (
    "L'identifiant de compte MaxMind et la clé de licence sont "
    'obligatoires.'
)
item.value['ES'] = (
    'Se requieren el ID de cuenta de MaxMind y la clave de licencia.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8DB25F40A94E', kind='text')
item.value['ENG'] = 'User Statistics'
item.value['FR'] = 'Statistiques des utilisateurs'
item.value['ES'] = 'Estadísticas de usuarios'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9E44E0B469B3', kind='text')
item.value['ENG'] = 'Authentication required.'
item.value['FR'] = 'Authentification requise.'
item.value['ES'] = 'Se requiere autenticación.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_03907AF47F46', kind='text')
item.value['ENG'] = 'User statistics permission required.'
item.value['FR'] = (
    'Autorisation requise pour les statistiques des utilisateurs.'
)
item.value['ES'] = 'Se requiere permiso para las estadísticas de usuarios.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_399B5FE39109', kind='text')
item.value['ENG'] = 'User-days'
item.value['FR'] = 'Jours-utilisateurs'
item.value['ES'] = 'Días-usuario'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A9EB359C952A', kind='text')
item.value['ENG'] = 'Active users'
item.value['FR'] = 'Utilisateurs actifs'
item.value['ES'] = 'Usuarios activos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_025775B9FF19', kind='text')
item.value['ENG'] = 'Registered users'
item.value['FR'] = 'Utilisateurs inscrits'
item.value['ES'] = 'Usuarios registrados'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_482FFC6C3DA4', kind='text')
item.value['ENG'] = 'Calendar days'
item.value['FR'] = 'Jours calendaires'
item.value['ES'] = 'Días naturales'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_503A834E56AC', kind='text')
item.value['ENG'] = 'Weekly user-days'
item.value['FR'] = 'Jours-utilisateurs par semaine'
item.value['ES'] = 'Días-usuario por semana'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_816DC0C58170', kind='text')
item.value['ENG'] = 'Users by country'
item.value['FR'] = 'Utilisateurs par pays'
item.value['ES'] = 'Usuarios por país'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D523EBBD1014', kind='text')
item.value['ENG'] = 'Country'
item.value['FR'] = 'Pays'
item.value['ES'] = 'País'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0F217179940C', kind='text')
item.value['ENG'] = 'Region'
item.value['FR'] = 'Région'
item.value['ES'] = 'Región'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F82BE68A7FB4', kind='text')
item.value['ENG'] = 'Week'
item.value['FR'] = 'Semaine'
item.value['ES'] = 'Semana'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8467C0D99C79', kind='text')
item.value['ENG'] = 'Countries'
item.value['FR'] = 'Pays'
item.value['ES'] = 'Países'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_039711232507', kind='text')
item.value['ENG'] = 'Regions'
item.value['FR'] = 'Régions'
item.value['ES'] = 'Regiones'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FF99F5B5F794', kind='text')
item.value['ENG'] = 'Start date'
item.value['FR'] = 'Date de début'
item.value['ES'] = 'Fecha de inicio'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_89D10CD6C1E1', kind='text')
item.value['ENG'] = 'End date'
item.value['FR'] = 'Date de fin'
item.value['ES'] = 'Fecha de fin'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_043CB56DAB06', kind='text')
item.value['ENG'] = 'Selected period'
item.value['FR'] = 'Période sélectionnée'
item.value['ES'] = 'Período seleccionado'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3DD7D56A8ED3', kind='text')
item.value['ENG'] = 'Export PDF'
item.value['FR'] = 'Exporter en PDF'
item.value['ES'] = 'Exportar PDF'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BC7819B34FF8', kind='text')
item.value['ENG'] = 'Unknown'
item.value['FR'] = 'Inconnu'
item.value['ES'] = 'Desconocido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_69216E6424D3', kind='text')
item.value['ENG'] = 'No qualified activity in this period.'
item.value['FR'] = 'Aucune activité qualifiée sur cette période.'
item.value['ES'] = 'No hay actividad válida en este período.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3F08BD96FE04', kind='text')
item.value['ENG'] = 'Loading user statistics...'
item.value['FR'] = 'Chargement des statistiques des utilisateurs...'
item.value['ES'] = 'Cargando estadísticas de usuarios...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5BE482666014', kind='text')
item.value['ENG'] = 'Unable to load user statistics.'
item.value['FR'] = 'Impossible de charger les statistiques des utilisateurs.'
item.value['ES'] = 'No se pueden cargar las estadísticas de usuarios.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_66B96F956C55', kind='text')
item.value['ENG'] = 'Enter valid ISO dates with start on or before end.'
item.value['FR'] = (
    'Saisissez des dates ISO valides, avec le début avant ou égal à la '
    'fin.'
)
item.value['ES'] = (
    'Introduzca fechas ISO válidas, con el inicio anterior o igual al '
    'final.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2E93390AB5CE', kind='text')
item.value['ENG'] = (
    'A user-day requires two distinct successful navigations per UTC '
    'day. Counts begin at rollout; no IP addresses are saved. '
    'Unavailable locations are listed as unknown.'
)
item.value['FR'] = (
    'Un jour-utilisateur nécessite deux navigations réussies distinctes '
    'par jour UTC. Les comptes commencent au déploiement ; aucune '
    "adresse IP n'est enregistrée. Les localisations indisponibles sont "
    'indiquées comme inconnues.'
)
item.value['ES'] = (
    'Un día-usuario requiere dos navegaciones correctas distintas por '
    'día UTC. Los recuentos comienzan con el despliegue; no se guardan '
    'direcciones IP. Las ubicaciones no disponibles figuran como '
    'desconocidas.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F05F363353E3', kind='text')
item.value['ENG'] = 'Instrument'
item.value['FR'] = 'Instrument'
item.value['ES'] = 'Instrumento'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E44C4A6E822E', kind='text')
item.value['ENG'] = (
    'Changing the instrument moves this profile; it does not create a '
    'copy.'
)
item.value['FR'] = (
    "Changer l'instrument déplace ce profil sans en créer une copie."
)
item.value['ES'] = (
    'Cambiar el instrumento mueve este perfil; no crea una copia.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A60A161DCF1D', kind='text')
item.value['ENG'] = 'Invalid instrument'
item.value['FR'] = 'Instrument non valide'
item.value['ES'] = 'Instrumento no válido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C009B451B816', kind='text')
item.value['ENG'] = 'Profile not found'
item.value['FR'] = 'Profil introuvable'
item.value['ES'] = 'Perfil no encontrado'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_02F10162367F', kind='text')
item.value['ENG'] = (
    'A profile with this name already exists for that instrument.'
)
item.value['FR'] = 'Un profil portant ce nom existe déjà pour cet instrument.'
item.value['ES'] = 'Ya existe un perfil con este nombre para ese instrumento.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BAA7A276D2E9', kind='text')
item.value['ENG'] = 'APERO Check Information'
item.value['FR'] = 'Informations sur les vérifications APERO'
item.value['ES'] = 'Información de las comprobaciones de APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1DB100BA4E26', kind='text')
item.value['ENG'] = 'APERO Checks'
item.value['FR'] = 'Vérifications APERO'
item.value['ES'] = 'Comprobaciones de APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2B1FE5616795', kind='text')
item.value['ENG'] = 'APERO Checks Policy'
item.value['FR'] = 'Politique des vérifications APERO'
item.value['ES'] = 'Política de comprobaciones de APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D376F7C96011', kind='text')
item.value['ENG'] = 'APERO Data Portal'
item.value['FR'] = 'Portail de données APERO'
item.value['ES'] = 'Portal de datos de APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_64C010CAE6DC', kind='text')
item.value['ENG'] = (
    'APERO Monitors help keep the instrument data reduction pipelines '
    'running smoothly — a great, flexible way to gain hands-on '
    'experience with real telescope data.'
)
item.value['FR'] = (
    'Les moniteurs APERO aident à assurer le bon fonctionnement des '
    'pipelines de réduction des données des instruments — une '
    "excellente façon, flexible, d'acquérir une expérience pratique "
    'avec de vraies données de télescope.'
)
item.value['ES'] = (
    'Los monitores de APERO ayudan a que los pipelines de reducción de '
    'datos de los instrumentos funcionen sin problemas — una forma '
    'excelente y flexible de adquirir experiencia práctica con datos '
    'reales de telescopio.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C82080A7D8FE', kind='text')
item.value['ENG'] = 'APERO Queue'
item.value['FR'] = "File d'attente APERO"
item.value['ES'] = 'Cola de APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F1B540CFF73A', kind='text')
item.value['ENG'] = 'APERO Queue Setup'
item.value['FR'] = "Configuration de la file d'attente APERO"
item.value['ES'] = 'Configuración de la cola de APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BD8CB68912D4', kind='text')
item.value['ENG'] = 'Multiple APERO 0.8 profiles'
item.value['FR'] = 'Plusieurs profils APERO 0.8'
item.value['ES'] = 'Varios perfiles APERO 0.8'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1AF26B5AFF5B', kind='text')
item.value['ENG'] = (
    '2) Fill in the SSH host and ports. Use a free local port, or reuse '
    'the same local port for profiles sharing one GUI.'
)
item.value['FR'] = (
    "2) Indiquez l'hôte SSH et les ports. Utilisez un port local libre "
    'ou réutilisez le même port pour les profils partageant une '
    'interface.'
)
item.value['ES'] = (
    '2) Indique el host SSH y los puertos. Use un puerto local libre o '
    'reutilice el mismo puerto para los perfiles que comparten una '
    'interfaz.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4660BBA7528A', kind='text')
item.value['ENG'] = (
    '# Start this shared GUI once for all profiles on this port.'
)
item.value['FR'] = (
    '# Lancez cette interface partagée une fois pour tous les profils '
    'de ce port.'
)
item.value['ES'] = (
    '# Inicie esta interfaz compartida una vez para todos los perfiles '
    'de este puerto.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_ECE5400FCDE3', kind='text')
item.value['ENG'] = (
    'Start one queue GUI with --allprofiles on the remote machine. Copy '
    'Command provides the commands; run the GUI only once per shared '
    'port.'
)
item.value['FR'] = (
    'Lancez une interface de file avec --allprofiles sur la machine '
    'distante. Copier la commande fournit les commandes ; lancez '
    "l'interface une seule fois par port partagé."
)
item.value['ES'] = (
    'Inicie una interfaz de cola con --allprofiles en la máquina '
    'remota. Copiar comando proporciona los comandos; inicie la '
    'interfaz una sola vez por puerto compartido.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F33AF1E18A92', kind='text')
item.value['ENG'] = (
    'Create a separate queue definition for each APERO 0.8 profile. '
    "Enter that profile's absolute DRS_UCONFIG directory on the remote "
    'machine.'
)
item.value['FR'] = (
    'Créez une définition de file pour chaque profil APERO 0.8. '
    'Saisissez le chemin absolu DRS_UCONFIG de chaque profil sur la '
    'machine distante.'
)
item.value['ES'] = (
    'Cree una definición de cola para cada perfil APERO 0.8. Introduzca '
    'la ruta absoluta DRS_UCONFIG de cada perfil en la máquina remota.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_26254142BC43', kind='text')
item.value['ENG'] = (
    'Use the same SSH host, remote host, remote port, local port, and '
    'tunnel mode for all profiles sharing the GUI. Start or verify the '
    'tunnel once.'
)
item.value['FR'] = (
    'Utilisez le même hôte SSH, hôte distant, port distant, port local '
    "et mode de tunnel pour tous les profils partageant l'interface. "
    'Lancez ou vérifiez le tunnel une fois.'
)
item.value['ES'] = (
    'Use el mismo host SSH, host remoto, puerto remoto, puerto local y '
    'modo de túnel para todos los perfiles que comparten la interfaz. '
    'Inicie o verifique el túnel una vez.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_01E4FBBE30EF', kind='text')
item.value['ENG'] = (
    'ARI checks each queue against its linked profile and hides profile '
    'switching. Closing the shared tunnel disconnects every queue using '
    'it.'
)
item.value['FR'] = (
    'ARI vérifie chaque file par rapport à son profil associé et masque '
    'le changement de profil. Fermer le tunnel partagé déconnecte '
    "toutes les files qui l'utilisent."
)
item.value['ES'] = (
    'ARI comprueba cada cola con su perfil asociado y oculta el cambio '
    'de perfil. Cerrar el túnel compartido desconecta todas las colas '
    'que lo usan.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7706ED24A343', kind='text')
item.value['ENG'] = (
    'For an existing single-profile GUI without --allprofiles, leave '
    'DRS_UCONFIG empty and keep its existing ports.'
)
item.value['FR'] = (
    'Pour une interface existante à profil unique sans --allprofiles, '
    'laissez DRS_UCONFIG vide et conservez ses ports.'
)
item.value['ES'] = (
    'Para una interfaz existente de un solo perfil sin --allprofiles, '
    'deje DRS_UCONFIG vacío y conserve sus puertos.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7DA78950BCD6', kind='text')
item.value['ENG'] = 'Remote DRS_UCONFIG directory'
item.value['FR'] = 'Répertoire DRS_UCONFIG distant'
item.value['ES'] = 'Directorio DRS_UCONFIG remoto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_54E3912DCC48', kind='text')
item.value['ENG'] = 'Queue host DRS_UCONFIG'
item.value['FR'] = 'DRS_UCONFIG de la machine de la file'
item.value['ES'] = 'DRS_UCONFIG del servidor de la cola'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AA1DD279DBA0', kind='text')
item.value['ENG'] = 'Queue server mode'
item.value['FR'] = 'Mode du serveur de file'
item.value['ES'] = 'Modo del servidor de cola'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FC3A49677819', kind='text')
item.value['ENG'] = 'Single profile'
item.value['FR'] = 'Profil unique'
item.value['ES'] = 'Perfil único'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_872A97B2319C', kind='text')
item.value['ENG'] = 'Shared --allprofiles'
item.value['FR'] = 'Partagé --allprofiles'
item.value['ES'] = 'Compartido --allprofiles'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_662C61FA630E', kind='text')
item.value['ENG'] = (
    'Set the queue host DRS_UCONFIG in each APERO 0.8 profile, then '
    'create a separate queue definition for each profile.'
)
item.value['FR'] = (
    'Définissez DRS_UCONFIG de la machine de file dans chaque profil '
    'APERO 0.8, puis créez une définition de file pour chaque profil.'
)
item.value['ES'] = (
    'Configure DRS_UCONFIG del servidor de cola en cada perfil APERO '
    '0.8 y luego cree una definición de cola para cada perfil.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_01C2F45BFAC4', kind='text')
item.value['ENG'] = (
    'For an existing single-profile GUI without --allprofiles, select '
    'Single profile and keep its existing ports.'
)
item.value['FR'] = (
    'Pour une interface existante sans --allprofiles, sélectionnez '
    'Profil unique et conservez ses ports.'
)
item.value['ES'] = (
    'Para una interfaz existente sin --allprofiles, seleccione Perfil '
    'único y conserve sus puertos.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C4061B6D775B', kind='text')
item.value['ENG'] = (
    'Set this path in the linked APERO profile. It is the path on the '
    'machine running apero_queue, not an SSHFS path or a path on the '
    'ARI server.'
)
item.value['FR'] = (
    "Définissez ce chemin dans le profil APERO associé. C'est le chemin "
    'sur la machine exécutant apero_queue, pas un chemin SSHFS ni un '
    'chemin sur le serveur ARI.'
)
item.value['ES'] = (
    'Configure esta ruta en el perfil APERO asociado. Es la ruta de la '
    'máquina que ejecuta apero_queue, no una ruta SSHFS ni una ruta del '
    'servidor ARI.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BB7A880630D1', kind='text')
item.value['ENG'] = 'Manage APERO profiles'
item.value['FR'] = 'Gérer les profils APERO'
item.value['ES'] = 'Administrar perfiles APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FC3C7364F727', kind='text')
item.value['ENG'] = (
    'Set Queue host DRS_UCONFIG in the linked APERO profile before '
    'generating commands.'
)
item.value['FR'] = (
    'Définissez DRS_UCONFIG de la machine de file dans le profil APERO '
    'associé avant de générer les commandes.'
)
item.value['ES'] = (
    'Configure DRS_UCONFIG del servidor de cola en el perfil APERO '
    'asociado antes de generar comandos.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2EB89387EB28', kind='text')
item.value['ENG'] = (
    'Absolute DRS_UCONFIG directory on the machine running apero_queue. '
    'This is not an SSHFS path or a path on the ARI server. The RI '
    'profile name may differ from the directory name.'
)
item.value['FR'] = (
    'Répertoire DRS_UCONFIG absolu sur la machine exécutant '
    "apero_queue. Ce n'est pas un chemin SSHFS ni un chemin sur le "
    'serveur ARI. Le nom du profil RI peut différer du nom du '
    'répertoire.'
)
item.value['ES'] = (
    'Directorio DRS_UCONFIG absoluto en la máquina que ejecuta '
    'apero_queue. No es una ruta SSHFS ni una ruta en el servidor ARI. '
    'El nombre del perfil RI puede diferir del nombre del directorio.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C045C6067912', kind='text')
item.value['ENG'] = (
    'For security, monitors cannot save batch templates. On shared '
    'servers they cannot shut down the GUI. Some generation options are '
    'restricted.'
)
item.value['FR'] = (
    'Pour des raisons de sécurité, les moniteurs ne peuvent pas '
    'enregistrer les modèles de traitement. Sur les serveurs partagés, '
    "ils ne peuvent pas arrêter l'interface. Certaines options de "
    'génération sont limitées.'
)
item.value['ES'] = (
    'Por seguridad, los monitores no pueden guardar plantillas de '
    'lotes. En servidores compartidos no pueden apagar la interfaz. '
    'Algunas opciones de generación están restringidas.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_770ED5F5902A', kind='text')
item.value['ENG'] = (
    'APERO is a pipeline designed to reduce astrophysical observations '
    '(specifically from echelle spectrographs). This is the APERO data '
    'portal where you can view documentation, install and with '
    'permission access some of our reductions.'
)
item.value['FR'] = (
    'APERO est un pipeline conçu pour réduire des observations '
    'astrophysiques (en particulier de spectrographes échelle). Ceci '
    'est le portail de données APERO où vous pouvez consulter la '
    'documentation, installer APERO et, avec autorisation, accéder à '
    'certaines de nos réductions.'
)
item.value['ES'] = (
    'APERO es un pipeline diseñado para reducir observaciones '
    'astrofísicas (en particular de espectrógrafos echelle). Este es el '
    'portal de datos de APERO donde puede consultar la documentación, '
    'instalar APERO y, con permiso, acceder a algunas de nuestras '
    'reducciones.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7DEE90478054', kind='text')
item.value['ENG'] = 'API Access'
item.value['FR'] = 'Accès API'
item.value['ES'] = 'Acceso a la API'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_85DFA32C97D8', kind='text')
item.value['ENG'] = 'Account'
item.value['FR'] = 'Compte'
item.value['ES'] = 'Cuenta'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DB49CADA85A1', kind='text')
item.value['ENG'] = 'Add Email'
item.value['FR'] = 'Ajouter un courriel'
item.value['ES'] = 'Añadir correo electrónico'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_59885F15474A', kind='text')
item.value['ENG'] = 'Add Institution'
item.value['FR'] = 'Ajouter un établissement'
item.value['ES'] = 'Añadir institución'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C864D803512B', kind='text')
item.value['ENG'] = 'Admin Portal'
item.value['FR'] = "Portail d'administration"
item.value['ES'] = 'Portal de administración'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1696C5DEEA91', kind='text')
item.value['ENG'] = (
    'Admin Portal overview. Use the health cards to identify setup '
    'gaps, then open each section to configure and test.'
)
item.value['FR'] = (
    "Vue d'ensemble du portail d'administration. Utilisez les cartes "
    "d'état pour repérer ce qui manque dans la configuration, puis "
    'ouvrez chaque section pour configurer et tester.'
)
item.value['ES'] = (
    'Resumen del portal de administración. Use las tarjetas de estado '
    'para identificar lo que falta en la configuración y luego abra '
    'cada sección para configurar y probar.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6F7AD17B7FFF', kind='text')
item.value['ENG'] = 'Allowed Python Expressions'
item.value['FR'] = 'Expressions Python autorisées'
item.value['ES'] = 'Expresiones de Python permitidas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4F6695427DC7', kind='text')
item.value['ENG'] = 'An unexpected error occurred. Please try again later.'
item.value['FR'] = (
    "Une erreur inattendue s'est produite. Veuillez réessayer plus "
    'tard.'
)
item.value['ES'] = (
    'Se produjo un error inesperado. Inténtelo de nuevo más tarde.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B63FAAC0A28C', kind='text')
item.value['ENG'] = 'Assets Management'
item.value['FR'] = 'Gestion des ressources'
item.value['ES'] = 'Gestión de recursos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_12BF2DF1F568', kind='text')
item.value['ENG'] = 'Astrometrics'
item.value['FR'] = 'Astrométrie'
item.value['ES'] = 'Astrometría'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B4F839417F45', kind='text')
item.value['ENG'] = 'Async Tasks'
item.value['FR'] = 'Tâches asynchrones'
item.value['ES'] = 'Tareas asíncronas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_75226D73DB5B', kind='text')
item.value['ENG'] = 'Awards'
item.value['FR'] = 'Distinctions'
item.value['ES'] = 'Reconocimientos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CE7472D6A63F', kind='text')
item.value['ENG'] = 'Back to Home'
item.value['FR'] = "Retour à l'accueil"
item.value['ES'] = 'Volver al inicio'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B5CD32158B70', kind='text')
item.value['ENG'] = 'Back to Login'
item.value['FR'] = 'Retour à la connexion'
item.value['ES'] = 'Volver al inicio de sesión'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_367E980A7F07', kind='text')
item.value['ENG'] = 'Backup Settings'
item.value['FR'] = 'Paramètres de sauvegarde'
item.value['ES'] = 'Configuración de copias de seguridad'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_10588307553E', kind='text')
item.value['ENG'] = 'Bad Request'
item.value['FR'] = 'Requête invalide'
item.value['ES'] = 'Solicitud incorrecta'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4AF9CD86FB0C', kind='text')
item.value['ENG'] = (
    'Alliance / Duo aliases: choose Simple / docs-style so SSH can '
    'reuse the authenticated ControlMaster. APERO-managed mode creates '
    'a separate control socket and its batch-mode SSH cannot answer a '
    'new Duo prompt. Authenticate interactively once, then use Start / '
    'Verify Tunnel.'
)
item.value['FR'] = (
    'Alias Alliance / Duo ; choisissez Simple / docs-style afin que SSH '
    'réutilise le ControlMaster authentifié. Le mode géré par APERO '
    'crée un socket de contrôle séparé et son SSH par lots ne peut pas '
    'répondre à une nouvelle demande Duo. Authentifiez-vous une fois de '
    'manière interactive, puis utilisez Démarrer / Vérifier le tunnel.'
)
item.value['ES'] = (
    'Alias Alliance / Duo; elija Simple / docs-style para que SSH '
    'reutilice el ControlMaster autenticado. El modo administrado por '
    'APERO crea un socket de control distinto y su SSH por lotes no '
    'puede responder una nueva solicitud Duo. Autentíquese una vez de '
    'forma interactiva y luego use Iniciar / Verificar túnel.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DD1F112F02C3', kind='text')
item.value['ENG'] = 'Become a Monitor'
item.value['FR'] = 'Devenir moniteur'
item.value['ES'] = 'Hacerse monitor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_22746E8359B5', kind='text')
item.value['ENG'] = 'Become an APERO Monitor'
item.value['FR'] = 'Devenir moniteur APERO'
item.value['ES'] = 'Hacerse monitor de APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F5B2E4959039', kind='text')
item.value['ENG'] = 'Clock Settings'
item.value['FR'] = 'Paramètres des horloges'
item.value['ES'] = 'Configuración de relojes'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0DEA3F5E0525', kind='text')
item.value['ENG'] = 'Clocks'
item.value['FR'] = 'Horloges'
item.value['ES'] = 'Relojes'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BBFA773E5A63', kind='text')
item.value['ENG'] = 'Close'
item.value['FR'] = 'Fermer'
item.value['ES'] = 'Cerrar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_04D2FD852A2B', kind='text')
item.value['ENG'] = 'Coming Soon'
item.value['FR'] = 'Bientôt disponible'
item.value['ES'] = 'Próximamente'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C1AFEA00A8FE', kind='text')
item.value['ENG'] = (
    'Configure and monitor SSHFS mounts used by data paths on this '
    'server. Use SSH config mode to reference host aliases from {c0}.'
)
item.value['FR'] = (
    'Configurez et surveillez les montages SSHFS utilisés par les '
    'chemins de données sur ce serveur. Utilisez le mode configuration '
    "SSH pour faire référence aux alias d'hôtes de {c0}."
)
item.value['ES'] = (
    'Configure y supervise los montajes SSHFS usados por las rutas de '
    'datos en este servidor. Use el modo de configuración SSH para '
    'referirse a los alias de host de {c0}.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C416007738A2', kind='text')
item.value['ENG'] = (
    'Configure backup destinations and schedules. Validate credentials '
    'and paths first, then enable recurring backups.'
)
item.value['FR'] = (
    'Configurez les destinations et les calendriers de sauvegarde. '
    "Validez d'abord les identifiants et les chemins, puis activez les "
    'sauvegardes récurrentes.'
)
item.value['ES'] = (
    'Configure los destinos y los calendarios de las copias de '
    'seguridad. Valide primero las credenciales y las rutas y luego '
    'active las copias periódicas.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_51EA82B77F41', kind='text')
item.value['ENG'] = (
    'Configure outbound email service for alerts and notifications. '
    'Test your settings before enabling automated sends.'
)
item.value['FR'] = (
    'Configurez le service de courriel sortant pour les alertes et les '
    "notifications. Testez vos paramètres avant d'activer les envois "
    'automatiques.'
)
item.value['ES'] = (
    'Configure el servicio de correo saliente para alertas y '
    'notificaciones. Pruebe la configuración antes de activar los '
    'envíos automáticos.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_68DCD71CE6BA', kind='text')
item.value['ENG'] = 'Confirm New Password'
item.value['FR'] = 'Confirmer le nouveau mot de passe'
item.value['ES'] = 'Confirmar la nueva contraseña'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A995FE833FC5', kind='text')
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
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9574D19A3F0C', kind='text')
item.value['ENG'] = (
    'If the tunnel is active but the dashboard is not answering, Retry '
    'Dashboard restarts the queue GUI worker without restarting SSH or '
    'active queue tasks. It works while the remote queue supervisor is '
    'still listening.'
)
item.value['FR'] = (
    'Si le tunnel est actif mais que le tableau de bord ne répond pas, '
    "Réessayer le tableau de bord redémarre le processus de l'interface "
    'de file sans redémarrer SSH ni les tâches actives. Cela fonctionne '
    'tant que le superviseur distant écoute.'
)
item.value['ES'] = (
    'Si el túnel está activo pero el panel no responde, Reintentar '
    'panel reinicia el proceso de la interfaz de cola sin reiniciar SSH '
    'ni las tareas activas. Funciona mientras el supervisor remoto siga '
    'escuchando.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_ECF57062FF9A', kind='text')
item.value['ENG'] = 'Requesting queue dashboard worker restart...'
item.value['FR'] = 'Demande de redémarrage du processus du tableau de bord...'
item.value['ES'] = 'Solicitando el reinicio del proceso del panel...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4925DEB32AAA', kind='text')
item.value['ENG'] = 'Retry Dashboard'
item.value['FR'] = 'Réessayer le tableau de bord'
item.value['ES'] = 'Reintentar panel'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_767894F43C49', kind='text')
item.value['ENG'] = 'SSHFS guide'
item.value['FR'] = 'Guide SSHFS'
item.value['ES'] = 'Guía de SSHFS'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3A724BA510E8', kind='text')
item.value['ENG'] = 'Database setup guide'
item.value['FR'] = 'Guide de configuration de la base de données'
item.value['ES'] = 'Guía de configuración de base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_302471947218', kind='text')
item.value['ENG'] = 'APERO Queue setup guide'
item.value['FR'] = 'Guide de configuration de la file APERO'
item.value['ES'] = 'Guía de configuración de la cola APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6D2E70BAD4E7', kind='text')
item.value['ENG'] = 'Admin Portal guide'
item.value['FR'] = "Guide du portail d'administration"
item.value['ES'] = 'Guía del portal de administración'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_113040593472', kind='text')
item.value['ENG'] = 'Close overlay'
item.value['FR'] = 'Fermer la fenêtre'
item.value['ES'] = 'Cerrar ventana'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_42FE91D932F9', kind='text')
item.value['ENG'] = 'SSH network mode'
item.value['FR'] = 'Mode réseau SSH'
item.value['ES'] = 'Modo de red SSH'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4ABF951DEB89', kind='text')
item.value['ENG'] = 'Standard SSH'
item.value['FR'] = 'SSH standard'
item.value['ES'] = 'SSH estándar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_084E086D272A', kind='text')
item.value['ENG'] = 'Alliance network [Duo]'
item.value['FR'] = 'Réseau Alliance [Duo]'
item.value['ES'] = 'Red Alliance [Duo]'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D6169F1C502B', kind='text')
item.value['ENG'] = (
    'Alliance mode reuses an authenticated ControlMaster and forces '
    'simple SSH tunneling.'
)
item.value['FR'] = (
    'Le mode Alliance réutilise un ControlMaster authentifié et impose '
    'le mode de tunnel SSH simple.'
)
item.value['ES'] = (
    'El modo Alliance reutiliza un ControlMaster autenticado y fuerza '
    'un túnel SSH simple.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_50909EC6EE62', kind='text')
item.value['ENG'] = 'Commands before apero_queue GUI'
item.value['FR'] = "Commandes avant l'interface apero_queue"
item.value['ES'] = 'Comandos antes de la interfaz apero_queue'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_46297220594E', kind='text')
item.value['ENG'] = (
    'One shell command per line. These commands are copied into the '
    'setup shell after hostname and before apero_queue.py gui.'
)
item.value['FR'] = (
    'Une commande shell par ligne. Ces commandes sont copiées dans le '
    'shell de configuration après hostname et avant apero_queue.py gui.'
)
item.value['ES'] = (
    'Un comando de shell por línea. Estos comandos se copian en la '
    'terminal de configuración después de hostname y antes de '
    'apero_queue.py gui.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D670CBAA8AD0', kind='text')
item.value['ENG'] = (
    'Connect ARI to running {c0} dashboards through SSH tunnels. Each '
    'queue is linked to an APERO profile; monitors who can access that '
    'profile see it on the Monitor Portal APERO Queue page, apart from '
    'the actions you block for monitors.'
)
item.value['FR'] = (
    "Connectez ARI aux tableaux de bord {c0} en cours d'exécution via "
    "des tunnels SSH. Chaque file d'attente est liée à un profil APERO "
    '; les moniteurs ayant accès à ce profil la voient sur la page File '
    "d'attente APERO du portail des moniteurs, à l'exception des "
    'actions que vous bloquez pour les moniteurs.'
)
item.value['ES'] = (
    'Conecte ARI a los paneles {c0} en ejecución mediante túneles SSH. '
    'Cada cola está vinculada a un perfil de APERO; los monitores con '
    'acceso a ese perfil la ven en la página Cola de APERO del portal '
    'de monitores, salvo las acciones que bloquee para los monitores.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B1FA3779881A', kind='text')
item.value['ENG'] = (
    'Control group-level database table permissions across science '
    'groups and profiles. Grant minimum required access to balance '
    'security and usability.'
)
item.value['FR'] = (
    'Contrôlez les permissions des tables de base de données par '
    'groupe, pour les groupes scientifiques et les profils. Accordez '
    "l'accès minimum nécessaire pour concilier sécurité et facilité "
    "d'utilisation."
)
item.value['ES'] = (
    'Controle los permisos de las tablas de la base de datos por grupo, '
    'para los grupos científicos y los perfiles. Conceda el acceso '
    'mínimo necesario para equilibrar seguridad y facilidad de uso.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EFF4FD865F1A', kind='text')
item.value['ENG'] = 'Create Account'
item.value['FR'] = 'Créer un compte'
item.value['ES'] = 'Crear una cuenta'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6FF24B7E90D6', kind='text')
item.value['ENG'] = (
    'Create and maintain APERO profiles that drive paths, table names, '
    'and science settings. Database definitions are managed separately '
    'in Database Setup to keep forms simple.'
)
item.value['FR'] = (
    'Créez et maintenez les profils APERO qui définissent les chemins, '
    'les noms de tables et les paramètres scientifiques. Les '
    'définitions de bases de données sont gérées séparément dans '
    'Configuration de la base de données pour garder les formulaires '
    'simples.'
)
item.value['ES'] = (
    'Cree y mantenga los perfiles de APERO que definen las rutas, los '
    'nombres de tablas y los parámetros científicos. Las definiciones '
    'de bases de datos se gestionan por separado en Configuración de la '
    'base de datos para mantener los formularios simples.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_328F43950606', kind='text')
item.value['ENG'] = 'Custom Columns'
item.value['FR'] = 'Colonnes personnalisées'
item.value['ES'] = 'Columnas personalizadas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1C34432614F5', kind='text')
item.value['ENG'] = 'Data Access'
item.value['FR'] = 'Accès aux données'
item.value['ES'] = 'Acceso a los datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_DC2596507131', kind='text')
item.value['ENG'] = 'Data Portal'
item.value['FR'] = 'Portail de données'
item.value['ES'] = 'Portal de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3E65441D068E', kind='text')
item.value['ENG'] = 'Database Query'
item.value['FR'] = 'Requête de base de données'
item.value['ES'] = 'Consulta de base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_42D08E81198C', kind='text')
item.value['ENG'] = 'Database Setup'
item.value['FR'] = 'Configuration de la base de données'
item.value['ES'] = 'Configuración de la base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_61B7D6FCE84A', kind='text')
item.value['ENG'] = (
    'Define reusable local and DB SSH tunnel database connections that '
    'APERO profiles reference. Use Local for direct connections and DB '
    'SSH Tunnel for connections routed through an SSH gateway.'
)
item.value['FR'] = (
    'Définissez des connexions de base de données réutilisables '
    '(locales ou par tunnel SSH) auxquelles les profils APERO font '
    'référence. Utilisez Local pour les connexions directes et DB SSH '
    'Tunnel pour les connexions passant par une passerelle SSH.'
)
item.value['ES'] = (
    'Defina conexiones de base de datos reutilizables (locales o por '
    'túnel SSH) a las que hacen referencia los perfiles de APERO. Use '
    'Local para conexiones directas y DB SSH Tunnel para conexiones a '
    'través de una pasarela SSH.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_36B9D1D98FD0', kind='text')
item.value['ENG'] = (
    'Define science groups and manage run-ID membership for access '
    'control and profile visibility. Use refresh to rescan available '
    'run IDs from object tables.'
)
item.value['FR'] = (
    "Définissez les groupes scientifiques et gérez l'appartenance des "
    "run ID pour le contrôle d'accès et la visibilité des profils. "
    'Utilisez Actualiser pour relire les run ID disponibles dans les '
    "tables d'objets."
)
item.value['ES'] = (
    'Defina los grupos científicos y gestione la pertenencia de los run '
    'ID para el control de acceso y la visibilidad de los perfiles. Use '
    'Actualizar para volver a leer los run ID disponibles en las tablas '
    'de objetos.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_70AFE9EFF3F2', kind='text')
item.value['ENG'] = 'Dismiss'
item.value['FR'] = 'Ignorer'
item.value['ES'] = 'Descartar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9E9CF3221A30', kind='text')
item.value['ENG'] = 'Documentation'
item.value['FR'] = 'Documentation'
item.value['ES'] = 'Documentación'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_628F13BAFAD1', kind='text')
item.value['ENG'] = 'Download Basket'
item.value['FR'] = 'Panier de téléchargement'
item.value['ES'] = 'Cesta de descarga'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_217B66FDF1C5', kind='text')
item.value['ENG'] = 'Download Management'
item.value['FR'] = 'Gestion des téléchargements'
item.value['ES'] = 'Gestión de descargas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C9C97AFE5A93', kind='text')
item.value['ENG'] = 'Edit this page'
item.value['FR'] = 'Modifier cette page'
item.value['ES'] = 'Editar esta página'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9BDEDC71E902', kind='text')
item.value['ENG'] = 'Email Settings'
item.value['FR'] = 'Paramètres de courriel'
item.value['ES'] = 'Configuración de correo electrónico'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1E88DA97A405', kind='text')
item.value['ENG'] = 'Emails (first is primary)'
item.value['FR'] = 'Courriels (le premier est le principal)'
item.value['ES'] = 'Correos electrónicos (el primero es el principal)'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B025A5C0ED06', kind='text')
item.value['ENG'] = 'Enter the 6-digit code sent to your primary email address.'
item.value['FR'] = (
    'Saisissez le code à 6 chiffres envoyé à votre adresse courriel '
    'principale.'
)
item.value['ES'] = (
    'Introduzca el código de 6 dígitos enviado a su dirección de correo '
    'principal.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AE8F44341BA6', kind='text')
item.value['ENG'] = (
    'Enter your username or account email. If a matching account '
    'exists, we will email a reset link.'
)
item.value['FR'] = (
    "Saisissez votre nom d'utilisateur ou le courriel de votre compte. "
    'Si un compte correspondant existe, nous vous enverrons un lien de '
    'réinitialisation par courriel.'
)
item.value['ES'] = (
    'Introduzca su nombre de usuario o el correo de su cuenta. Si '
    'existe una cuenta coincidente, le enviaremos un enlace de '
    'restablecimiento por correo.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4610ACDF7EE4', kind='text')
item.value['ENG'] = 'Favourite Objects'
item.value['FR'] = 'Objets favoris'
item.value['ES'] = 'Objetos favoritos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7E0CC04762CD', kind='text')
item.value['ENG'] = 'First Time Guide'
item.value['FR'] = 'Guide de première utilisation'
item.value['ES'] = 'Guía de primer uso'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_88499294CFDE', kind='text')
item.value['ENG'] = 'First name(s)'
item.value['FR'] = 'Prénom(s)'
item.value['ES'] = 'Nombre(s)'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7BCAB87B0FBB', kind='text')
item.value['ENG'] = (
    'Follow a guided checklist for first-time admin setup. Open each '
    'step in a new tab and use the tick marks to track what is '
    'complete.'
)
item.value['FR'] = (
    'Suivez une liste de contrôle guidée pour la première configuration '
    "de l'administration. Ouvrez chaque étape dans un nouvel onglet et "
    'utilisez les coches pour suivre ce qui est terminé.'
)
item.value['ES'] = (
    'Siga una lista de comprobación guiada para la primera '
    'configuración de la administración. Abra cada paso en una nueva '
    'pestaña y use las marcas para seguir lo que está completado.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3DAB5F6012E3', kind='text')
item.value['ENG'] = 'Forbidden'
item.value['FR'] = 'Accès interdit'
item.value['ES'] = 'Acceso prohibido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4C29F7F03358', kind='text')
item.value['ENG'] = 'Forgot password?'
item.value['FR'] = 'Mot de passe oublié ?'
item.value['ES'] = '¿Olvidó su contraseña?'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CF5AEFDA50CE', kind='text')
item.value['ENG'] = 'Get Involved'
item.value['FR'] = 'Participer'
item.value['ES'] = 'Participar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5442E2B64FA0', kind='text')
item.value['ENG'] = 'GitHub'
item.value['FR'] = 'GitHub'
item.value['ES'] = 'GitHub'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8A28B43F0AC6', kind='text')
item.value['ENG'] = 'Health Status'
item.value['FR'] = 'État de santé'
item.value['ES'] = 'Estado de salud'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_70F8BB9A8A53', kind='text')
item.value['ENG'] = 'Home'
item.value['FR'] = 'Accueil'
item.value['ES'] = 'Inicio'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0EB5ED506E49', kind='text')
item.value['ENG'] = 'Information'
item.value['FR'] = 'Informations'
item.value['ES'] = 'Información'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_914E557BB6D2', kind='text')
item.value['ENG'] = 'Institutions (first is primary)'
item.value['FR'] = 'Établissements (le premier est le principal)'
item.value['ES'] = 'Instituciones (la primera es la principal)'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BE9CA74DC84B', kind='text')
item.value['ENG'] = 'Instrument Calendar'
item.value['FR'] = "Calendrier de l'instrument"
item.value['ES'] = 'Calendario del instrumento'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3C670C176E42', kind='text')
item.value['ENG'] = 'Instrument Links'
item.value['FR'] = "Liens de l'instrument"
item.value['ES'] = 'Enlaces del instrumento'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FFA5578AF85C', kind='text')
item.value['ENG'] = 'Internal Server Error'
item.value['FR'] = 'Erreur interne du serveur'
item.value['ES'] = 'Error interno del servidor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_54E6F20D2EC0', kind='text')
item.value['ENG'] = 'Invalid Link'
item.value['FR'] = 'Lien invalide'
item.value['ES'] = 'Enlace no válido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_30CE4CB25FAA', kind='text')
item.value['ENG'] = 'Issues'
item.value['FR'] = 'Problèmes'
item.value['ES'] = 'Incidencias'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_256A1F2AF619', kind='text')
item.value['ENG'] = 'Known errors'
item.value['FR'] = 'Erreurs connues'
item.value['ES'] = 'Errores conocidos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_89B86AB0E66F', kind='text')
item.value['ENG'] = 'Language'
item.value['FR'] = 'Langue'
item.value['ES'] = 'Idioma'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_ADEC36A821F8', kind='text')
item.value['ENG'] = 'Last name'
item.value['FR'] = 'Nom de famille'
item.value['ES'] = 'Apellido'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8D99E02D43CA', kind='text')
item.value['ENG'] = 'Last updated March 2026'
item.value['FR'] = 'Dernière mise à jour : mars 2026'
item.value['ES'] = 'Última actualización: marzo de 2026'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B04BA49F8486', kind='text')
item.value['ENG'] = 'Loading...'
item.value['FR'] = 'Chargement...'
item.value['ES'] = 'Cargando...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4E5A2893BDCC', kind='text')
item.value['ENG'] = 'Login'
item.value['FR'] = 'Connexion'
item.value['ES'] = 'Iniciar sesión'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_56FE0F7E36D2', kind='text')
item.value['ENG'] = 'Login As'
item.value['FR'] = 'Se connecter en tant que'
item.value['ES'] = 'Iniciar sesión como'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E43D612E11F1', kind='text')
item.value['ENG'] = 'Logout'
item.value['FR'] = 'Déconnexion'
item.value['ES'] = 'Cerrar sesión'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5F7976E06445', kind='text')
item.value['ENG'] = 'Logout ({username})'
item.value['FR'] = 'Déconnexion ({username})'
item.value['ES'] = 'Cerrar sesión ({username})'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5FF71872923C', kind='text')
item.value['ENG'] = (
    'Maintain shared links for team resources and operations. Use '
    'descriptive labels and remove stale links regularly.'
)
item.value['FR'] = (
    'Maintenez les liens partagés vers les ressources et les opérations '
    "de l'équipe. Utilisez des libellés descriptifs et supprimez "
    'régulièrement les liens obsolètes.'
)
item.value['ES'] = (
    'Mantenga los enlaces compartidos a los recursos y operaciones del '
    'equipo. Use etiquetas descriptivas y elimine periódicamente los '
    'enlaces obsoletos.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BF58D17E561B', kind='text')
item.value['ENG'] = 'Manage'
item.value['FR'] = 'Gérer'
item.value['ES'] = 'Gestionar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8FD36BB58D75', kind='text')
item.value['ENG'] = 'Manage APERO Profiles'
item.value['FR'] = 'Gérer les profils APERO'
item.value['ES'] = 'Gestionar los perfiles de APERO'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E5FC1B420CC7', kind='text')
item.value['ENG'] = 'Manage Instruments'
item.value['FR'] = 'Gérer les instruments'
item.value['ES'] = 'Gestionar los instrumentos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A4C13BB96F2C', kind='text')
item.value['ENG'] = 'Manage RUN IDs'
item.value['FR'] = 'Gérer les RUN ID'
item.value['ES'] = 'Gestionar los RUN ID'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A87FAA17ED7A', kind='text')
item.value['ENG'] = 'Manage Science Groups'
item.value['FR'] = 'Gérer les groupes scientifiques'
item.value['ES'] = 'Gestionar los grupos científicos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E26DE7A2749A', kind='text')
item.value['ENG'] = 'Manage Uploads'
item.value['FR'] = 'Gérer les téléversements'
item.value['ES'] = 'Gestionar las cargas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E0B48A466DFF', kind='text')
item.value['ENG'] = (
    'Manage admin calendar entries for team coordination. Keep event '
    'metadata clear for easy filtering and search.'
)
item.value['FR'] = (
    "Gérez les entrées du calendrier d'administration pour la "
    "coordination de l'équipe. Gardez les métadonnées des événements "
    'claires pour faciliter le filtrage et la recherche.'
)
item.value['ES'] = (
    'Gestione las entradas del calendario de administración para la '
    'coordinación del equipo. Mantenga claros los metadatos de los '
    'eventos para facilitar el filtrado y la búsqueda.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1877986A0EE5', kind='text')
item.value['ENG'] = (
    'Manage shared download jobs and storage cleanup. Review old '
    'downloads regularly to prevent unnecessary disk usage.'
)
item.value['FR'] = (
    'Gérez les tâches de téléchargement partagées et le nettoyage du '
    'stockage. Passez régulièrement en revue les anciens '
    'téléchargements pour éviter une utilisation inutile du disque.'
)
item.value['ES'] = (
    'Gestione las tareas de descarga compartidas y la limpieza del '
    'almacenamiento. Revise periódicamente las descargas antiguas para '
    'evitar un uso innecesario del disco.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F1702B468627', kind='text')
item.value['ENG'] = 'Messages'
item.value['FR'] = 'Messages'
item.value['ES'] = 'Mensajes'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5F2CBD107037', kind='text')
item.value['ENG'] = 'Miscellaneous'
item.value['FR'] = 'Divers'
item.value['ES'] = 'Varios'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6A3179181A3E', kind='text')
item.value['ENG'] = 'Monitor Portal'
item.value['FR'] = 'Portail des moniteurs'
item.value['ES'] = 'Portal de monitores'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4B29C410C703', kind='text')
item.value['ENG'] = 'My Calendar'
item.value['FR'] = 'Mon calendrier'
item.value['ES'] = 'Mi calendario'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B35D3824A573', kind='text')
item.value['ENG'] = 'My Links'
item.value['FR'] = 'Mes liens'
item.value['ES'] = 'Mis enlaces'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_60739D13DF29', kind='text')
item.value['ENG'] = 'My Notes'
item.value['FR'] = 'Mes notes'
item.value['ES'] = 'Mis notas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AFB911EF9967', kind='text')
item.value['ENG'] = 'My Uploads'
item.value['FR'] = 'Mes téléversements'
item.value['ES'] = 'Mis cargas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4894CB39EE41', kind='text')
item.value['ENG'] = 'New Password'
item.value['FR'] = 'Nouveau mot de passe'
item.value['ES'] = 'Nueva contraseña'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5A6FAFDEABF8', kind='text')
item.value['ENG'] = 'No sections available with your current permissions.'
item.value['FR'] = 'Aucune section disponible avec vos permissions actuelles.'
item.value['ES'] = 'No hay secciones disponibles con sus permisos actuales.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_753A22B2EB61', kind='text')
item.value['ENG'] = 'Notifications'
item.value['FR'] = 'Notifications'
item.value['ES'] = 'Notificaciones'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_07708492BFC3', kind='text')
item.value['ENG'] = 'Object Groups'
item.value['FR'] = "Groupes d'objets"
item.value['ES'] = 'Grupos de objetos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_35DC9B3F88A1', kind='text')
item.value['ENG'] = 'Object Page: {objname}'
item.value['FR'] = "Page de l'objet : {objname}"
item.value['ES'] = 'Página del objeto: {objname}'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_00593B9B499A', kind='text')
item.value['ENG'] = 'Object Table'
item.value['FR'] = 'Table des objets'
item.value['ES'] = 'Tabla de objetos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_818E488A5441', kind='text')
item.value['ENG'] = 'Observation Table'
item.value['FR'] = 'Table des observations'
item.value['ES'] = 'Tabla de observaciones'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CF9B77061F7B', kind='text')
item.value['ENG'] = 'Open'
item.value['FR'] = 'Ouvrir'
item.value['ES'] = 'Abrir'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E637D9FAEA1E', kind='text')
item.value['ENG'] = 'Page Not Found'
item.value['FR'] = 'Page introuvable'
item.value['ES'] = 'Página no encontrada'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8BE3C943B160', kind='text')
item.value['ENG'] = 'Password'
item.value['FR'] = 'Mot de passe'
item.value['ES'] = 'Contraseña'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_ED0FE9C2E4AF', kind='text')
item.value['ENG'] = 'Pinned Pages'
item.value['FR'] = 'Pages épinglées'
item.value['ES'] = 'Páginas fijadas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BE2196534F41', kind='text')
item.value['ENG'] = 'Pinned pages'
item.value['FR'] = 'Pages épinglées'
item.value['ES'] = 'Páginas fijadas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_76859A914710', kind='text')
item.value['ENG'] = 'Pins'
item.value['FR'] = 'Pages épinglées'
item.value['ES'] = 'Páginas fijadas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1F5F11410890', kind='text')
item.value['ENG'] = 'Plot Cache'
item.value['FR'] = 'Cache des graphiques'
item.value['ES'] = 'Caché de gráficos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E179D11B8AA7', kind='text')
item.value['ENG'] = 'Processing Logs'
item.value['FR'] = 'Journaux de traitement'
item.value['ES'] = 'Registros de procesamiento'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0855684C1444', kind='text')
item.value['ENG'] = 'Publications'
item.value['FR'] = 'Publications'
item.value['ES'] = 'Publicaciones'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AA802162A223', kind='text')
item.value['ENG'] = 'Quality Control Graphs'
item.value['FR'] = 'Graphiques de contrôle qualité'
item.value['ES'] = 'Gráficos de control de calidad'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_728D1AADA54F', kind='text')
item.value['ENG'] = 'Quick TODO'
item.value['FR'] = 'Tâches rapides'
item.value['ES'] = 'Tareas rápidas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_71B0C5DE1CCA', kind='text')
item.value['ENG'] = 'Quick navigation'
item.value['FR'] = 'Navigation rapide'
item.value['ES'] = 'Navegación rápida'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C1FCF32F5F9F', kind='text')
item.value['ENG'] = 'Re-enter Password'
item.value['FR'] = 'Saisir à nouveau le mot de passe'
item.value['ES'] = 'Vuelva a introducir la contraseña'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3CA1939DE1AE', kind='text')
item.value['ENG'] = 'Recently visited pages'
item.value['FR'] = 'Pages récemment consultées'
item.value['ES'] = 'Páginas visitadas recientemente'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F86BE3453E4B', kind='text')
item.value['ENG'] = 'Reduction Interface'
item.value['FR'] = 'Interface de réduction'
item.value['ES'] = 'Interfaz de reducción'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9651B251F1E7', kind='text')
item.value['ENG'] = 'Register New Account'
item.value['FR'] = 'Créer un nouveau compte'
item.value['ES'] = 'Registrar una cuenta nueva'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_238EDF9E1C83', kind='text')
item.value['ENG'] = 'Rejection list'
item.value['FR'] = 'Liste de rejet'
item.value['ES'] = 'Lista de rechazo'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CED7B308A348', kind='text')
item.value['ENG'] = 'Remember me'
item.value['FR'] = 'Se souvenir de moi'
item.value['ES'] = 'Recordarme'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_363F621AD0F6', kind='text')
item.value['ENG'] = 'Request New Reset Link'
item.value['FR'] = 'Demander un nouveau lien de réinitialisation'
item.value['ES'] = 'Solicitar un nuevo enlace de restablecimiento'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_20553F6F01AC', kind='text')
item.value['ENG'] = 'Reset Your Password'
item.value['FR'] = 'Réinitialiser votre mot de passe'
item.value['ES'] = 'Restablecer su contraseña'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A9BC2DA43128', kind='text')
item.value['ENG'] = (
    'Review system health checks across admin subsystems. Warnings '
    'indicate incomplete setup; errors require immediate attention.'
)
item.value['FR'] = (
    'Consultez les vérifications de santé du système pour les '
    "sous-systèmes d'administration. Les avertissements indiquent une "
    'configuration incomplète ; les erreurs nécessitent une attention '
    'immédiate.'
)
item.value['ES'] = (
    'Revise las comprobaciones de salud del sistema en los subsistemas '
    'de administración. Las advertencias indican una configuración '
    'incompleta; los errores requieren atención inmediata.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_B4362F4AB898', kind='text')
item.value['ENG'] = 'SSHFS Management'
item.value['FR'] = 'Gestion SSHFS'
item.value['ES'] = 'Gestión de SSHFS'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0A8ADAC9D6D5', kind='text')
item.value['ENG'] = 'Schedule'
item.value['FR'] = 'Planification'
item.value['ES'] = 'Planificación'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_C28E0F16A463', kind='text')
item.value['ENG'] = (
    'Schedule and monitor automated background tasks. Set cadence, '
    'inspect logs, and pause/resume execution as needed.'
)
item.value['FR'] = (
    'Planifiez et surveillez les tâches automatiques en arrière-plan. '
    'Définissez la cadence, consultez les journaux et '
    "suspendez/reprenez l'exécution au besoin."
)
item.value['ES'] = (
    'Programe y supervise las tareas automáticas en segundo plano. '
    'Defina la frecuencia, consulte los registros y pause/reanude la '
    'ejecución según sea necesario.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BCE06414177F', kind='text')
item.value['ENG'] = 'Search'
item.value['FR'] = 'Recherche'
item.value['ES'] = 'Búsqueda'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EB3EDC29692A', kind='text')
item.value['ENG'] = 'Search docs'
item.value['FR'] = 'Rechercher dans la documentation'
item.value['ES'] = 'Buscar en la documentación'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_D09A6B6CFDE1', kind='text')
item.value['ENG'] = 'Search pages…'
item.value['FR'] = 'Rechercher des pages…'
item.value['ES'] = 'Buscar páginas…'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_666857CD4E54', kind='text')
item.value['ENG'] = 'Section navigation'
item.value['FR'] = 'Navigation de la section'
item.value['ES'] = 'Navegación de la sección'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_987BE45240AC', kind='text')
item.value['ENG'] = 'Send Reset Link'
item.value['FR'] = 'Envoyer le lien de réinitialisation'
item.value['ES'] = 'Enviar el enlace de restablecimiento'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AF99DDF2B235', kind='text')
item.value['ENG'] = 'Server API Config'
item.value['FR'] = "Configuration de l'API du serveur"
item.value['ES'] = 'Configuración de la API del servidor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_25D0BA9C9DA5', kind='text')
item.value['ENG'] = 'Server Information'
item.value['FR'] = 'Informations du serveur'
item.value['ES'] = 'Información del servidor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AFE20BF6C83A', kind='text')
item.value['ENG'] = 'Server Sync'
item.value['FR'] = 'Synchronisation des serveurs'
item.value['ES'] = 'Sincronización de servidores'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A77C46C1D1E3', kind='text')
item.value['ENG'] = 'Set a New Password'
item.value['FR'] = 'Définir un nouveau mot de passe'
item.value['ES'] = 'Establecer una nueva contraseña'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F8492CC1DEAC', kind='text')
item.value['ENG'] = 'Sign In'
item.value['FR'] = 'Se connecter'
item.value['ES'] = 'Iniciar sesión'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2051088938DA', kind='text')
item.value['ENG'] = 'Site Content'
item.value['FR'] = 'Contenu du site'
item.value['ES'] = 'Contenido del sitio'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_BAE7D5BE7082', kind='text')
item.value['ENG'] = 'Status'
item.value['FR'] = 'État'
item.value['ES'] = 'Estado'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F32D5A3B17E6', kind='text')
item.value['ENG'] = 'Support'
item.value['FR'] = 'Assistance'
item.value['ES'] = 'Soporte'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A03DC360EACD', kind='text')
item.value['ENG'] = 'Supported Instruments'
item.value['FR'] = 'Instruments pris en charge'
item.value['ES'] = 'Instrumentos compatibles'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4D839FE3BCAF', kind='text')
item.value['ENG'] = 'The page you are looking for does not exist.'
item.value['FR'] = "La page que vous cherchez n'existe pas."
item.value['ES'] = 'La página que busca no existe.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E9CC24B2C407', kind='text')
item.value['ENG'] = 'The server could not understand the request.'
item.value['FR'] = "Le serveur n'a pas pu comprendre la requête."
item.value['ES'] = 'El servidor no pudo entender la solicitud.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_94D5186BA3EC', kind='text')
item.value['ENG'] = 'Themes'
item.value['FR'] = 'Thèmes'
item.value['ES'] = 'Temas'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AAFE9BB418C9', kind='text')
item.value['ENG'] = (
    'This page controls operational settings. Make one change at a time '
    'and test before saving.'
)
item.value['FR'] = (
    'Cette page contrôle des paramètres opérationnels. Faites une '
    "modification à la fois et testez avant d'enregistrer."
)
item.value['ES'] = (
    'Esta página controla parámetros operativos. Haga un cambio cada '
    'vez y pruebe antes de guardar.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_735C1BADE47B', kind='text')
item.value['ENG'] = (
    'This reset link is invalid or has expired. Request a new password '
    'reset email.'
)
item.value['FR'] = (
    'Ce lien de réinitialisation est invalide ou a expiré. Demandez un '
    'nouveau courriel de réinitialisation du mot de passe.'
)
item.value['ES'] = (
    'Este enlace de restablecimiento no es válido o ha caducado. '
    'Solicite un nuevo correo de restablecimiento de contraseña.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_40FBCF3B7720', kind='text')
item.value['ENG'] = 'This section is under construction.'
item.value['FR'] = 'Cette section est en construction.'
item.value['ES'] = 'Esta sección está en construcción.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1EC0B00D7E4A', kind='text')
item.value['ENG'] = 'Toggle navigation'
item.value['FR'] = 'Afficher/masquer la navigation'
item.value['ES'] = 'Mostrar/ocultar la navegación'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4B29673B82ED', kind='text')
item.value['ENG'] = 'Toggle section'
item.value['FR'] = 'Afficher/masquer la section'
item.value['ES'] = 'Mostrar/ocultar la sección'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4FB0D3A5B689', kind='text')
item.value['ENG'] = (
    'Tune plot and data cache behavior to balance performance and '
    'storage usage. Use conservative limits on constrained disks.'
)
item.value['FR'] = (
    'Ajustez le comportement du cache des graphiques et des données '
    'pour concilier performances et utilisation du stockage. Utilisez '
    'des limites prudentes sur les disques à espace restreint.'
)
item.value['ES'] = (
    'Ajuste el comportamiento de la caché de gráficos y datos para '
    'equilibrar rendimiento y uso del almacenamiento. Use límites '
    'conservadores en discos con poco espacio.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_61DCF34E7092', kind='text')
item.value['ENG'] = 'Update Password'
item.value['FR'] = 'Mettre à jour le mot de passe'
item.value['ES'] = 'Actualizar la contraseña'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E51A11FC6B22', kind='text')
item.value['ENG'] = (
    'Use lowercase letters, numbers, and underscore only (no spaces or '
    'punctuation).'
)
item.value['FR'] = (
    'Utilisez uniquement des lettres minuscules, des chiffres et le '
    "tiret bas (pas d'espaces ni de ponctuation)."
)
item.value['ES'] = (
    'Use solo letras minúsculas, números y guion bajo (sin espacios ni '
    'signos de puntuación).'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_584978407527', kind='text')
item.value['ENG'] = 'User Database Access'
item.value['FR'] = 'Accès des utilisateurs à la base de données'
item.value['ES'] = 'Acceso de usuarios a la base de datos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_5CA6E571E0D3', kind='text')
item.value['ENG'] = 'User Management'
item.value['FR'] = 'Gestion des utilisateurs'
item.value['ES'] = 'Gestión de usuarios'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8338C2BBC12D', kind='text')
item.value['ENG'] = 'User Portal'
item.value['FR'] = 'Portail utilisateur'
item.value['ES'] = 'Portal de usuario'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_84C29015DE33', kind='text')
item.value['ENG'] = 'Username'
item.value['FR'] = "Nom d'utilisateur"
item.value['ES'] = 'Nombre de usuario'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_65FFA04DAAA7', kind='text')
item.value['ENG'] = 'Username (lowercase)'
item.value['FR'] = "Nom d'utilisateur (minuscules)"
item.value['ES'] = 'Nombre de usuario (minúsculas)'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_728AE04E6724', kind='text')
item.value['ENG'] = 'Username or Email'
item.value['FR'] = "Nom d'utilisateur ou courriel"
item.value['ES'] = 'Nombre de usuario o correo electrónico'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_57F2B181D0A5', kind='text')
item.value['ENG'] = 'Users'
item.value['FR'] = 'Utilisateurs'
item.value['ES'] = 'Usuarios'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_FB46E3745FD3', kind='text')
item.value['ENG'] = 'Vault'
item.value['FR'] = 'Coffre-fort'
item.value['ES'] = 'Bóveda'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_50CDC18B7B3E', kind='text')
item.value['ENG'] = 'Verification Code'
item.value['FR'] = 'Code de vérification'
item.value['ES'] = 'Código de verificación'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_0D455A4E2678', kind='text')
item.value['ENG'] = 'Verify Email'
item.value['FR'] = 'Vérifier le courriel'
item.value['ES'] = 'Verificar el correo electrónico'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2DA600BF9404', kind='text')
item.value['ENG'] = 'Version'
item.value['FR'] = 'Version'
item.value['ES'] = 'Versión'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_240B82248B0E', kind='text')
item.value['ENG'] = 'Welcome,'
item.value['FR'] = 'Bienvenue,'
item.value['ES'] = 'Bienvenido/a,'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_F96E0AEBEB31', kind='text')
item.value['ENG'] = 'What does a Monitor do?'
item.value['FR'] = 'Que fait un moniteur ?'
item.value['ES'] = '¿Qué hace un monitor?'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_53CC4F43D8A7', kind='text')
item.value['ENG'] = 'You do not have permission to access this page.'
item.value['FR'] = "Vous n'avez pas la permission d'accéder à cette page."
item.value['ES'] = 'No tiene permiso para acceder a esta página.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_249BA3600002', kind='text')
item.value['ENG'] = 'username'
item.value['FR'] = 'nom_utilisateur'
item.value['ES'] = 'nombre_usuario'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9C986A39AAFF', kind='text')
item.value['ENG'] = 'User not found.'
item.value['FR'] = 'Utilisateur introuvable.'
item.value['ES'] = 'Usuario no encontrado.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3B944243FF56', kind='text')
item.value['ENG'] = 'User information unavailable.'
item.value['FR'] = 'Informations utilisateur indisponibles.'
item.value['ES'] = 'Información del usuario no disponible.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2867CF87B59D', kind='text')
item.value['ENG'] = 'Debug log'
item.value['FR'] = 'Journal de débogage'
item.value['ES'] = 'Registro de depuración'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9DBFD69C37DA', kind='text')
item.value['ENG'] = 'Verbose debug log of every check run for this night'
item.value['FR'] = (
    'Journal de débogage détaillé de toutes les vérifications de cette '
    'nuit'
)
item.value['ES'] = (
    'Registro de depuración detallado de todas las comprobaciones de '
    'esta noche'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3DAD10181FB3', kind='text')
item.value['ENG'] = 'Verbose debug log of the last run of this check'
item.value['FR'] = (
    'Journal de débogage détaillé de la dernière exécution de cette '
    'vérification'
)
item.value['ES'] = (
    'Registro de depuración detallado de la última ejecución de esta '
    'comprobación'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_560EB40E4935', kind='text')
item.value['ENG'] = 'Debug log: all checks for this night'
item.value['FR'] = (
    'Journal de débogage : toutes les vérifications de cette nuit'
)
item.value['ES'] = (
    'Registro de depuración: todas las comprobaciones de esta noche'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EAC3AD110AB8', kind='text')
item.value['ENG'] = 'Debug log: this check only'
item.value['FR'] = 'Journal de débogage : cette vérification uniquement'
item.value['ES'] = 'Registro de depuración: solo esta comprobación'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_E1DD89D3660E', kind='text')
item.value['ENG'] = 'Search debug log...'
item.value['FR'] = 'Rechercher dans le journal de débogage...'
item.value['ES'] = 'Buscar en el registro de depuración...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_CCE7155371FC', kind='text')
item.value['ENG'] = 'Reload'
item.value['FR'] = 'Recharger'
item.value['ES'] = 'Recargar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AF74F7C5362A', kind='text')
item.value['ENG'] = 'Copy'
item.value['FR'] = 'Copier'
item.value['ES'] = 'Copiar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4C4A6D88D990', kind='text')
item.value['ENG'] = 'Loading debug log...'
item.value['FR'] = 'Chargement du journal de débogage...'
item.value['ES'] = 'Cargando el registro de depuración...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_4B1E061BE74C', kind='text')
item.value['ENG'] = 'Could not load the debug log.'
item.value['FR'] = 'Impossible de charger le journal de débogage.'
item.value['ES'] = 'No se pudo cargar el registro de depuración.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9F3E9242C638', kind='text')
item.value['ENG'] = 'matches'
item.value['FR'] = 'correspondances'
item.value['ES'] = 'coincidencias'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_3518DFFE0672', kind='text')
item.value['ENG'] = 'No match'
item.value['FR'] = 'Aucune correspondance'
item.value['ES'] = 'Sin coincidencias'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_13A1891AF75C', kind='text')
item.value['ENG'] = 'updated'
item.value['FR'] = 'mis à jour'
item.value['ES'] = 'actualizado'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_88FC77E78F48', kind='text')
item.value['ENG'] = 'multiple'
item.value['FR'] = 'multiples'
item.value['ES'] = 'múltiples'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_53A96A872E28', kind='text')
item.value['ENG'] = 'all nights'
item.value['FR'] = 'toutes les nuits'
item.value['ES'] = 'todas las noches'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_EF993C413D00', kind='text')
item.value['ENG'] = 'all checks'
item.value['FR'] = 'toutes les vérifications'
item.value['ES'] = 'todas las comprobaciones'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_59F798D6892C', kind='text')
item.value['ENG'] = 'Nights in this run'
item.value['FR'] = 'Nuits de cette exécution'
item.value['ES'] = 'Noches de esta ejecución'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_71AC4F510C29', kind='text')
item.value['ENG'] = 'Checks in this run'
item.value['FR'] = 'Vérifications de cette exécution'
item.value['ES'] = 'Comprobaciones de esta ejecución'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_073B2A286DD3', kind='text')
item.value['ENG'] = 'Unresolved objects'
item.value['FR'] = 'Objets non résolus'
item.value['ES'] = 'Objetos no resueltos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_9884EE14D17C', kind='text')
item.value['ENG'] = (
    'Object names in raw files that the ASTROM check could not resolve '
    'in the astrometric database, for the instruments you have access '
    'to.'
)
item.value['FR'] = (
    "Noms d'objets des fichiers bruts que la vérification ASTROM n'a "
    'pas pu résoudre dans la base astrométrique, pour les instruments '
    'auxquels vous avez accès.'
)
item.value['ES'] = (
    'Nombres de objetos en archivos brutos que la comprobación ASTROM '
    'no pudo resolver en la base astrométrica, para los instrumentos a '
    'los que tiene acceso.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_7D1C2DC46D6D', kind='text')
item.value['ENG'] = (
    '{n} night(s) have an ASTROM failure recorded before object names '
    'were stored. Re-run the ASTROM check for those nights to list '
    'their objects here.'
)
item.value['FR'] = (
    '{n} nuit(s) ont un échec ASTROM enregistré avant que les noms '
    "d'objets ne soient stockés. Relancez la vérification ASTROM pour "
    "ces nuits afin d'afficher leurs objets ici."
)
item.value['ES'] = (
    '{n} noche(s) tienen un fallo ASTROM registrado antes de que se '
    'guardaran los nombres de objetos. Vuelva a ejecutar la '
    'comprobación ASTROM en esas noches para ver sus objetos aquí.'
)
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6C41B89427A7', kind='text')
item.value['ENG'] = 'Filter by name, instrument or night...'
item.value['FR'] = 'Filtrer par nom, instrument ou nuit...'
item.value['ES'] = 'Filtrar por nombre, instrumento o noche...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AC29BDF51258', kind='text')
item.value['ENG'] = '{n} unresolved object(s)'
item.value['FR'] = '{n} objet(s) non résolu(s)'
item.value['ES'] = '{n} objeto(s) no resuelto(s)'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_10300398B171', kind='text')
item.value['ENG'] = '{n} resolved since the check ran'
item.value['FR'] = '{n} résolu(s) depuis la vérification'
item.value['ES'] = '{n} resuelto(s) desde la comprobación'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_56E3BADC4E6C', kind='text')
item.value['ENG'] = 'Refresh'
item.value['FR'] = 'Actualiser'
item.value['ES'] = 'Actualizar'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6B8BC88A7188', kind='text')
item.value['ENG'] = 'Object name'
item.value['FR'] = "Nom de l'objet"
item.value['ES'] = 'Nombre del objeto'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A18EB7212129', kind='text')
item.value['ENG'] = 'Nights'
item.value['FR'] = 'Nuits'
item.value['ES'] = 'Noches'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_6CE6C512EA43', kind='text')
item.value['ENG'] = 'Files'
item.value['FR'] = 'Fichiers'
item.value['ES'] = 'Archivos'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_8BA58108719C', kind='text')
item.value['ENG'] = 'Resolver message'
item.value['FR'] = 'Message du résolveur'
item.value['ES'] = 'Mensaje del resolutor'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_97C89A4D6630', kind='text')
item.value['ENG'] = 'Action'
item.value['FR'] = 'Action'
item.value['ES'] = 'Acción'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_691F88DE18CA', kind='text')
item.value['ENG'] = '(+{n} more)'
item.value['FR'] = '(+{n} de plus)'
item.value['ES'] = '(+{n} más)'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_AC7F958CC028', kind='text')
item.value['ENG'] = 'Resolve'
item.value['FR'] = 'Résoudre'
item.value['ES'] = 'Resolver'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_A1C72A599C2D', kind='text')
item.value['ENG'] = 'No unresolved objects for your instruments.'
item.value['FR'] = 'Aucun objet non résolu pour vos instruments.'
item.value['ES'] = 'No hay objetos sin resolver para sus instrumentos.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_2701C6EC6587', kind='text')
item.value['ENG'] = 'Loading unresolved objects...'
item.value['FR'] = 'Chargement des objets non résolus...'
item.value['ES'] = 'Cargando objetos no resueltos...'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

item = langlist.create('ARI_UI_1B4B6BF4F8A2', kind='text')
item.value['ENG'] = 'Could not load unresolved objects.'
item.value['FR'] = 'Impossible de charger les objets non résolus.'
item.value['ES'] = 'No se pudieron cargar los objetos no resueltos.'
item.arguments = 'None'
item.comment = 'ARI interface translation with an English alias'
langlist.add(item)
UI_KEYS[item.value['ENG']] = item.key

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================