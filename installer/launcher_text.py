# tbc launcher text in German, French, Spanish and Italian, keyed by the English (the code's own).
#
# Translated by AI (Claude) and not yet checked by native speakers: the launcher says so beside its
# language selector. The source is the "Launcher Text" sheet (installer text, all 281 strings of
# 0.3.0), plus the strings added since. A string missing here shows in English, so a new English
# string never breaks a translated launcher; add its four translations here when there's time.
#
# Placeholders in {braces} stay as they are: tr() fills them in after translating.

import ctypes
import re

LANGUAGE_CODES = ("en", "de", "fr", "es", "it")
NATIVE_NAMES = {"en": "English", "de": "Deutsch", "fr": "Français", "es": "Español", "it": "Italiano"}
# The game's language setting (the launcher's Audio tab) -> a launcher language.
GAME_LANGUAGE_CODE = {"English": "en", "German": "de", "French": "fr", "Spanish": "es", "Italian": "it"}
_COLUMN = {"de": 0, "fr": 1, "es": 2, "it": 3}
_language = "en"


def set_language(code):
    global _language
    _language = code if code in LANGUAGE_CODES else "en"


def language():
    return _language


def system_language():
    """Windows' display language, if the launcher has it; else English."""
    try:
        primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
    except (AttributeError, OSError):
        return "en"
    return {0x07: "de", 0x0C: "fr", 0x0A: "es", 0x10: "it"}.get(primary, "en")


def resolve(choice, game_language=None):
    """The launcher language for the setting: a code, or "same" (as the game; Windows' language
    when there's no game setting yet)."""
    if choice in LANGUAGE_CODES:
        return choice
    if game_language in GAME_LANGUAGE_CODE:
        return GAME_LANGUAGE_CODE[game_language]
    return system_language()


def tr(text, context=None, **values):
    """The text in the launcher's language, with {placeholders} filled in from values."""
    if _language != "en":
        row = CONTEXT.get((context, text)) or TEXT.get(text)
        if row:
            text = row[_COLUMN[_language]]
    return text.format(**values) if values else text


_PARTS = re.compile(r"^(.*?)( \([^()]*\))$")


def tr_label(label):
    """A setting's choice: the whole label if it's known, else its words in brackets at the end
    (render resolutions are built from numbers and such a part: "1680×720 (original height)")."""
    if _language == "en" or label in TEXT:
        return tr(label)
    m = _PARTS.match(label)
    if m and m.group(2) in TEXT:
        return m.group(1) + tr(m.group(2))
    return label


# The same English with another meaning: (context, English).
CONTEXT = {
    ("column", "Save"): ("Spielstand", "Sauvegarde", "Partida", "Salvataggio"),
}

TEXT = {
    'Achievement pop-ups': (
        'Erfolgs-Pop-ups',
        'Notifications de succès',
        'Avisos de logros',
        'Popup degli obiettivi'),
    'Auto': (
        'Automatisch',
        'Auto',
        'Automático',
        'Automatico'),
    'Credits': (
        'Mitwirkende',
        'Crédits',
        'Créditos',
        'Riconoscimenti'),
    'Detailed': (
        'Detailliert',
        'Détaillé',
        'Detallado',
        'Dettagliato'),
    'Disabled': (
        'Deaktiviert',
        'Désactivé',
        'Desactivado',
        'Disattivato'),
    'Enabled': (
        'Aktiviert',
        'Activé',
        'Activado',
        'Attivato'),
    'FXAA strong': (
        'FXAA stark',
        'FXAA fort',
        'FXAA fuerte',
        'FXAA forte'),
    'If the game crashes or misbehaves: the logs show what happened, and a crash report gathers them into one file to send with a bug report.': (
        'Wenn das Spiel abstürzt oder Fehler macht: Die Protokolle zeigen, was passiert ist, und ein Absturzbericht fasst sie in einer Datei zusammen, die du einer Fehlermeldung beilegen kannst.',
        "Si le jeu plante ou se comporte mal : les journaux montrent ce qui s'est passé, et un rapport de plantage les rassemble dans un seul fichier à joindre à un signalement de bug.",
        'Si el juego se cuelga o falla: los registros muestran qué pasó, y un informe de fallo los reúne en un solo archivo para enviar con un informe de error.',
        'Se il gioco si blocca o non funziona bene: i log mostrano cosa è successo, e un rapporto di crash li riunisce in un unico file da allegare a una segnalazione di bug.'),
    'Original': (
        'Original',
        'Original',
        'Original',
        'Originale'),
    'Save settings': (
        'Einstellungen speichern',
        'Enregistrer les réglages',
        'Guardar ajustes',
        'Salva impostazioni'),
    "The Xbox 360 emulator the SDK's runtime comes from.": (
        'Der Xbox-360-Emulator, aus dem die Laufzeitumgebung des SDK stammt.',
        "L'émulateur Xbox 360 dont provient l'environnement d'exécution du SDK.",
        'El emulador de Xbox 360 del que procede el entorno de ejecución del SDK.',
        "L'emulatore Xbox 360 da cui deriva l'ambiente di esecuzione dell'SDK."),
    'The recompiler and runtime that turn the Xbox 360 game into a PC program, built from the Xenia emulator.': (
        'Der Recompiler und die Laufzeitumgebung, die das Xbox-360-Spiel zu einem PC-Programm machen, entstanden aus dem Xenia-Emulator.',
        "Le recompilateur et l'environnement d'exécution qui font du jeu Xbox 360 un programme PC, issus de l'émulateur Xenia.",
        'El recompilador y el entorno de ejecución que convierten el juego de Xbox 360 en un programa de PC, derivados del emulador Xenia.',
        "Il ricompilatore e il runtime che trasformano il gioco Xbox 360 in un programma per PC, derivati dall'emulatore Xenia."),
    'Website': (
        'Website',
        'Site web',
        'Sitio web',
        'Sito web'),
    'B (circle) on the main menu quits the game': (
        'B (Kreis) im Hauptmenü beendet das Spiel',
        'B (rond) dans le menu principal quitte le jeu',
        'B (círculo) en el menú principal cierra el juego',
        'B (cerchio) nel menu principale chiude il gioco'),
    'Black and white stay as they are.': (
        'Schwarz und Weiß bleiben, wie sie sind.',
        'Le noir et le blanc restent tels quels.',
        'El negro y el blanco no cambian.',
        'Il nero e il bianco restano invariati.'),
    'Button prompts': (
        'Tastenhinweise',
        'Indications des boutons',
        'Avisos de botones',
        'Suggerimenti dei tasti'),
    'Extra stick dead zone (%)': (
        'Zusätzliche Stick-Totzone (%)',
        'Zone morte supplémentaire des sticks (%)',
        'Zona muerta adicional de los sticks (%)',
        'Zona morta aggiuntiva degli stick (%)'),
    "Keeps floors and walls sharp at an angle. The HUD and text keep the game's own filtering.": (
        'Hält Böden und Wände auch schräg betrachtet scharf. HUD und Text behalten die Filterung des Spiels.',
        'Garde les sols et les murs nets vus de biais. Le HUD et le texte gardent le filtrage du jeu.',
        'Mantiene nítidos suelos y paredes en ángulo. El HUD y el texto conservan el filtrado del juego.',
        'Mantiene nitidi pavimenti e muri visti di sbieco. HUD e testo mantengono il filtraggio del gioco.'),
    "On top of the game's own; raise it if the camera or Matt drifts on his own. 0: the game's alone.": (
        'Zusätzlich zu der des Spiels; erhöhe sie, wenn die Kamera oder Matt von allein driftet. 0: nur die des Spiels.',
        'En plus de celle du jeu ; augmentez-la si la caméra ou Matt dérive tout seul. 0 : celle du jeu seule.',
        'Además de la del juego; súbela si la cámara o Matt se mueven solos. 0: solo la del juego.',
        'In aggiunta a quella del gioco; alzala se la telecamera o Matt si muovono da soli. 0: solo quella del gioco.'),
    'Settings are saved with Save settings, or when you press Play.': (
        'Einstellungen werden mit „Einstellungen speichern“ gespeichert, oder wenn du auf Spielen drückst.',
        'Les réglages sont enregistrés avec Enregistrer les réglages, ou quand vous appuyez sur Jouer.',
        'Los ajustes se guardan con Guardar ajustes, o al pulsar Jugar.',
        'Le impostazioni vengono salvate con Salva impostazioni, o quando premi Gioca.'),
    "The game's voices, subtitles and text. The achievement names follow it too.": (
        'Stimmen, Untertitel und Texte des Spiels. Die Erfolgsnamen richten sich auch danach.',
        'Les voix, sous-titres et textes du jeu. Les noms des succès suivent aussi.',
        'Las voces, subtítulos y textos del juego. Los nombres de los logros también lo siguen.',
        'Voci, sottotitoli e testi del gioco. Anche i nomi degli obiettivi lo seguono.'),
    "Xbox-style and PlayStation controllers, with the game's own button layout. Auto shows PlayStation buttons while a DualShock or DualSense is connected, Xbox buttons otherwise.": (
        'Xbox-artige und PlayStation-Controller, mit der Tastenbelegung des Spiels. Automatisch zeigt PlayStation-Tasten, solange ein DualShock oder DualSense verbunden ist, sonst Xbox-Tasten.',
        'Manettes de type Xbox et PlayStation, avec la disposition des boutons du jeu. Auto affiche les boutons PlayStation quand une DualShock ou DualSense est connectée, sinon les boutons Xbox.',
        'Mandos tipo Xbox y de PlayStation, con la distribución de botones del juego. Automático muestra los botones de PlayStation mientras hay un DualShock o DualSense conectado, si no los de Xbox.',
        'Controller in stile Xbox e PlayStation, con la disposizione dei tasti del gioco. Automatico mostra i tasti PlayStation quando è collegato un DualShock o DualSense, altrimenti quelli Xbox.'),
    "60 uses the game's own 60 FPS mode, so it runs at normal speed.": (
        '60 nutzt den 60-FPS-Modus des Spiels, es läuft also in normaler Geschwindigkeit.',
        '60 utilise le mode 60 FPS du jeu, qui tourne donc à vitesse normale.',
        '60 usa el modo de 60 FPS del propio juego, así que va a velocidad normal.',
        '60 usa la modalità 60 FPS del gioco, quindi gira a velocità normale.'),
    'By nlwstein: the native Vulkan renderer, SDK patches, crash reporting and the leak scanner. BSD 3-Clause licence.': (
        'Von nlwstein: der native Vulkan-Renderer, SDK-Patches, Absturzberichte und der Leak-Scanner. BSD-3-Clause-Lizenz.',
        "Par nlwstein : le rendu Vulkan natif, des correctifs du SDK, les rapports de plantage et l'analyseur de fuites. Licence BSD 3-Clause.",
        'De nlwstein: el renderizador Vulkan nativo, parches del SDK, informes de fallos y el escáner de filtraciones. Licencia BSD 3-Clause.',
        "Di nlwstein: il renderer Vulkan nativo, patch dell'SDK, rapporti di crash e lo scanner di fughe. Licenza BSD 3-Clause."),
    'Eat Lead: The Return of Matt Hazard is a trademark of its owners. This project is not affiliated with or endorsed by its publisher, its developer or Microsoft.': (
        'Eat Lead: The Return of Matt Hazard ist eine Marke ihrer Inhaber. Dieses Projekt steht in keiner Verbindung zu Publisher, Entwickler oder Microsoft und wird von ihnen nicht unterstützt.',
        "Eat Lead: The Return of Matt Hazard est une marque de ses propriétaires. Ce projet n'est ni affilié ni approuvé par son éditeur, son développeur ou Microsoft.",
        'Eat Lead: The Return of Matt Hazard es una marca de sus propietarios. Este proyecto no está afiliado ni respaldado por su editor, su desarrollador ni Microsoft.',
        'Eat Lead: The Return of Matt Hazard è un marchio dei rispettivi proprietari. Questo progetto non è affiliato né approvato dal suo editore, dal suo sviluppatore o da Microsoft.'),
    'Shared tooling, and the launcher this one is adapted from.': (
        'Gemeinsame Werkzeuge und der Launcher, aus dem dieser entstanden ist.',
        'Des outils partagés, et le lanceur dont celui-ci est adapté.',
        'Herramientas compartidas, y el lanzador del que se adaptó este.',
        'Strumenti condivisi, e il launcher da cui deriva questo.'),
    'The game draws at 1280×720; this is the resolution the native renderer draws it at. Higher is sharper and slower.': (
        'Das Spiel zeichnet in 1280×720; dies ist die Auflösung, in der der native Renderer es zeichnet. Höher ist schärfer und langsamer.',
        "Le jeu dessine en 1280×720 ; c'est la résolution à laquelle le rendu natif le dessine. Plus haut = plus net et plus lent.",
        'El juego dibuja a 1280×720; esta es la resolución a la que lo dibuja el renderizador nativo. Más alta es más nítida y más lenta.',
        'Il gioco disegna a 1280×720; questa è la risoluzione a cui lo disegna il renderer nativo. Più alta è più nitida e più lenta.'),
    'The size of the picture on your screen.': (
        'Die Größe des Bildes auf deinem Bildschirm.',
        "La taille de l'image sur votre écran.",
        'El tamaño de la imagen en tu pantalla.',
        "La dimensione dell'immagine sul tuo schermo."),
    'The Bourne Conspiracy': (
        'The Bourne Conspiracy',
        'The Bourne Conspiracy',
        'The Bourne Conspiracy',
        'The Bourne Conspiracy'),
    'THE BOURNE CONSPIRACY': (
        'THE BOURNE CONSPIRACY',
        'THE BOURNE CONSPIRACY',
        'THE BOURNE CONSPIRACY',
        'THE BOURNE CONSPIRACY'),
    'Launcher {version}': (
        'Launcher {version}',
        'Lanceur {version}',
        'Lanzador {version}',
        'Launcher {version}'),
    "Your game was built with {built}; this launcher is {version}. Reinstall to rebuild the game with this version's changes.": (
        'Dein Spiel wurde mit {built} erstellt, dieser Launcher ist {version}. Installiere neu, um das Spiel mit den Änderungen dieser Version neu zu erstellen.',
        'Votre jeu a été compilé avec la version {built} ; ce lanceur est la version {version}. Réinstallez pour recompiler le jeu avec les changements de cette version.',
        'Tu juego se compiló con la versión {built}; este lanzador es la {version}. Reinstala para recompilar el juego con los cambios de esta versión.',
        'Il gioco è stato compilato con la versione {built}; questo launcher è la {version}. Reinstalla per ricompilare il gioco con le modifiche di questa versione.'),
    'Reinstall now': (
        'Jetzt neu installieren',
        'Réinstaller maintenant',
        'Reinstalar ahora',
        'Reinstalla ora'),
    'Update available: {version} (you have {current}).': (
        'Update verfügbar: {version} (du hast {current}).',
        'Mise à jour disponible : {version} (vous avez la {current}).',
        'Actualización disponible: {version} (tienes la {current}).',
        'Aggiornamento disponibile: {version} (hai la {current}).'),
    'Download and update': (
        'Herunterladen und aktualisieren',
        'Télécharger et mettre à jour',
        'Descargar y actualizar',
        'Scarica e aggiorna'),
    "What's new": (
        'Was ist neu',
        'Nouveautés',
        'Novedades',
        'Novità'),
    'Game files': (
        'Spieldateien',
        'Fichiers du jeu',
        'Archivos del juego',
        'File di gioco'),
    'Display': (
        'Anzeige',
        'Affichage',
        'Pantalla',
        'Schermo'),
    'Graphics': (
        'Grafik',
        'Graphismes',
        'Gráficos',
        'Grafica'),
    'Camera': (
        'Kamera',
        'Caméra',
        'Cámara',
        'Telecamera'),
    'Controls': (
        'Steuerung',
        'Commandes',
        'Controles',
        'Comandi'),
    'Saves': (
        'Spielstände',
        'Sauvegardes',
        'Partidas guardadas',
        'Salvataggi'),
    'Achievements': (
        'Erfolge',
        'Succès',
        'Logros',
        'Obiettivi'),
    'Installed in {folder}': (
        'Installiert in {folder}',
        'Installé dans {folder}',
        'Instalado en {folder}',
        'Installato in {folder}'),
    'Reinstall from a disc image...': (
        'Von einem Disc-Abbild neu installieren...',
        'Réinstaller depuis une image disque...',
        'Reinstalar desde una imagen de disco...',
        "Reinstalla da un'immagine disco..."),
    'Use a different install...': (
        'Andere Installation verwenden...',
        'Utiliser une autre installation...',
        'Usar otra instalación...',
        "Usa un'altra installazione..."),
    'Help': (
        'Hilfe',
        'Aide',
        'Ayuda',
        'Aiuto'),
    'Open logs': (
        'Logs öffnen',
        'Ouvrir les journaux',
        'Abrir registros',
        'Apri i log'),
    'Save crash report': (
        'Absturzbericht speichern',
        'Enregistrer un rapport de plantage',
        'Guardar informe de error',
        'Salva rapporto di arresto anomalo'),
    'Check for updates': (
        'Nach Updates suchen',
        'Rechercher des mises à jour',
        'Buscar actualizaciones',
        'Cerca aggiornamenti'),
    'Game': (
        'Spiel',
        'Jeu',
        'Juego',
        'Gioco'),
    'Language': (
        'Sprache',
        'Langue',
        'Idioma',
        'Lingua'),
    'English': (
        'Englisch',
        'Anglais',
        'Inglés',
        'Inglese'),
    'German': (
        'Deutsch',
        'Allemand',
        'Alemán',
        'Tedesco'),
    'French': (
        'Französisch',
        'Français',
        'Francés',
        'Francese'),
    'Spanish': (
        'Spanisch',
        'Espagnol',
        'Español',
        'Spagnolo'),
    'Italian': (
        'Italienisch',
        'Italien',
        'Italiano',
        'Italiano'),
    "The game's voices, subtitles and text, all in this language (each language has only its own voices and subtitles). The achievement names follow it too.": (
        'Stimmen, Untertitel und Texte des Spiels, alle in dieser Sprache (jede Sprache hat nur ihre eigenen Stimmen und Untertitel). Auch die Namen der Erfolge folgen ihr.',
        "Les voix, sous-titres et textes du jeu, tous dans cette langue (chaque langue n'a que ses propres voix et sous-titres). Les noms des succès la suivent aussi.",
        'Las voces, subtítulos y textos del juego, todo en este idioma (cada idioma solo tiene sus propias voces y subtítulos). Los nombres de los logros también lo siguen.',
        'Voci, sottotitoli e testi del gioco, tutti in questa lingua (ogni lingua ha solo le proprie voci e i propri sottotitoli). Anche i nomi degli obiettivi la seguono.'),
    'Renderer': (
        'Renderer',
        'Moteur de rendu',
        'Renderizador',
        'Renderer'),
    'Native (Vulkan, recommended)': (
        'Nativ (Vulkan, empfohlen)',
        'Natif (Vulkan, recommandé)',
        'Nativo (Vulkan, recomendado)',
        'Nativo (Vulkan, consigliato)'),
    'Xenos (Direct3D 12)': (
        'Xenos (Direct3D 12)',
        'Xenos (Direct3D 12)',
        'Xenos (Direct3D 12)',
        'Xenos (Direct3D 12)'),
    'Fullscreen': (
        'Vollbild',
        'Plein écran',
        'Pantalla completa',
        'Schermo intero'),
    'Output resolution': (
        'Ausgabeauflösung',
        'Résolution de sortie',
        'Resolución de salida',
        'Risoluzione di uscita'),
    'Original (720p)': (
        'Original (720p)',
        'Originale (720p)',
        'Original (720p)',
        'Originale (720p)'),
    '1080p': (
        '1080p',
        '1080p',
        '1080p',
        '1080p'),
    '1440p': (
        '1440p',
        '1440p',
        '1440p',
        '1440p'),
    '4K': (
        '4K',
        '4K',
        '4K',
        '4K'),
    '2560×1080 ultrawide (experimental)': (
        '2560×1080 Ultrawide (experimentell)',
        '2560×1080 ultra-large (expérimental)',
        '2560×1080 ultrapanorámico (experimental)',
        '2560×1080 ultrawide (sperimentale)'),
    '3440×1440 ultrawide (experimental)': (
        '3440×1440 Ultrawide (experimentell)',
        '3440×1440 ultra-large (expérimental)',
        '3440×1440 ultrapanorámico (experimental)',
        '3440×1440 ultrawide (sperimentale)'),
    '3840×1600 ultrawide (experimental)': (
        '3840×1600 Ultrawide (experimentell)',
        '3840×1600 ultra-large (expérimental)',
        '3840×1600 ultrapanorámico (experimental)',
        '3840×1600 ultrawide (sperimentale)'),
    'Ultrawide outputs are experimental and need the native renderer.': (
        'Ultrawide-Ausgaben sind experimentell und benötigen den nativen Renderer.',
        'Les sorties ultra-larges sont expérimentales et nécessitent le moteur de rendu natif.',
        'Las salidas ultrapanorámicas son experimentales y necesitan el renderizador nativo.',
        'Le uscite ultrawide sono sperimentali e richiedono il renderer nativo.'),
    'Render resolution (sharper, slower)': (
        'Renderauflösung (schärfer, langsamer)',
        'Résolution de rendu (plus nette, plus lente)',
        'Resolución de renderizado (más nítida, más lenta)',
        'Risoluzione di rendering (più nitida, più lenta)'),
    '1280×720 (original)': (
        '1280×720 (original)',
        '1280×720 (originale)',
        '1280×720 (original)',
        '1280×720 (originale)'),
    '1920×1080 (Xenos: 1440p)': (
        '1920×1080 (Xenos: 1440p)',
        '1920×1080 (Xenos : 1440p)',
        '1920×1080 (Xenos: 1440p)',
        '1920×1080 (Xenos: 1440p)'),
    '2560×1440 (demanding)': (
        '2560×1440 (anspruchsvoll)',
        '2560×1440 (exigeant)',
        '2560×1440 (exigente)',
        '2560×1440 (impegnativo)'),
    '3840×2160 (very demanding)': (
        '3840×2160 (sehr anspruchsvoll)',
        '3840×2160 (très exigeant)',
        '3840×2160 (muy exigente)',
        '3840×2160 (molto impegnativo)'),
    ' (original height)': (
        ' (Originalhöhe)',
        " (hauteur d'origine)",
        ' (altura original)',
        ' (altezza originale)'),
    ' (your screen)': (
        ' (dein Bildschirm)',
        ' (votre écran)',
        ' (tu pantalla)',
        ' (il tuo schermo)'),
    ' (very demanding)': (
        ' (sehr anspruchsvoll)',
        ' (très exigeant)',
        ' (muy exigente)',
        ' (molto impegnativo)'),
    'Graphics path': (
        'Grafikpfad',
        'Chemin graphique',
        'Ruta gráfica',
        'Percorso grafico'),
    'Auto (ROV above 720p)': (
        'Automatisch (ROV über 720p)',
        'Auto (ROV au-dessus de 720p)',
        'Automático (ROV por encima de 720p)',
        'Automatico (ROV sopra 720p)'),
    'Render targets (RTV)': (
        'Render-Targets (RTV)',
        'Cibles de rendu (RTV)',
        'Destinos de renderizado (RTV)',
        'Render target (RTV)'),
    'Shader EDRAM (ROV)': (
        'Shader-EDRAM (ROV)',
        'EDRAM par shader (ROV)',
        'EDRAM por shader (ROV)',
        'EDRAM via shader (ROV)'),
    'Upscaling filter': (
        'Skalierungsfilter',
        "Filtre de mise à l'échelle",
        'Filtro de escalado',
        'Filtro di upscaling'),
    'Bilinear (original)': (
        'Bilinear (original)',
        "Bilinéaire (d'origine)",
        'Bilineal (original)',
        'Bilineare (originale)'),
    'FSR (sharper 3D, softer text)': (
        'FSR (schärferes 3D, weicherer Text)',
        'FSR (3D plus net, texte plus doux)',
        'FSR (3D más nítido, texto más suave)',
        'FSR (3D più nitido, testo più morbido)'),
    'CAS (sharpen only)': (
        'CAS (nur Schärfen)',
        'CAS (netteté uniquement)',
        'CAS (solo nitidez)',
        'CAS (solo nitidezza)'),
    'Anti-aliasing': (
        'Kantenglättung',
        'Anticrénelage',
        'Antialiasing',
        'Antialiasing'),
    'Off': (
        'Aus',
        'Désactivé',
        'Desactivado',
        'Disattivato'),
    'FXAA': (
        'FXAA',
        'FXAA',
        'FXAA',
        'FXAA'),
    'FXAA (strong)': (
        'FXAA (stark)',
        'FXAA (fort)',
        'FXAA (fuerte)',
        'FXAA (forte)'),
    'Frame rate': (
        'Bildrate',
        "Fréquence d'images",
        'Velocidad de fotogramas',
        'Frequenza fotogrammi'),
    '30 (original)': (
        '30 (original)',
        "30 (d'origine)",
        '30 (original)',
        '30 (originale)'),
    '120 (experimental)': (
        '120 (experimentell)',
        '120 (expérimental)',
        '120 (experimental)',
        '120 (sperimentale)'),
    '144 (experimental)': (
        '144 (experimentell)',
        '144 (expérimental)',
        '144 (experimental)',
        '144 (sperimentale)'),
    'Unlimited (experimental)': (
        'Unbegrenzt (experimentell)',
        'Illimitée (expérimental)',
        'Ilimitada (experimental)',
        'Illimitata (sperimentale)'),
    'FPS counter': (
        'FPS-Anzeige',
        "Compteur d'IPS",
        'Contador de FPS',
        'Contatore FPS'),
    'FPS': (
        'FPS',
        'IPS',
        'FPS',
        'FPS'),
    'Detailed (GPU, CPU, memory)': (
        'Detailliert (GPU, CPU, Speicher)',
        'Détaillé (GPU, CPU, mémoire)',
        'Detallado (GPU, CPU, memoria)',
        'Dettagliato (GPU, CPU, memoria)'),
    'VSync (off: may tear, can be faster)': (
        'VSync (aus: kann reißen, kann schneller sein)',
        'VSync (désactivée : déchirures possibles, peut être plus rapide)',
        'VSync (desactivada: puede haber tearing, puede ir más rápido)',
        'VSync (disattivata: possibile tearing, può essere più veloce)'),
    'Original Xbox 360 frame pacing (slower)': (
        'Original-Xbox-360-Bildtakt (langsamer)',
        "Cadence d'images de la Xbox 360 d'origine (plus lente)",
        'Ritmo de fotogramas original de Xbox 360 (más lento)',
        'Cadenza fotogrammi originale Xbox 360 (più lenta)'),
    'Hide achievement pop-ups': (
        'Erfolgs-Pop-ups ausblenden',
        'Masquer les notifications de succès',
        'Ocultar avisos de logros',
        'Nascondi i popup degli obiettivi'),
    'Native renderer by the Skullburglar project (github.com/nlwstein/skullburglar, BSD 3-Clause).': (
        'Nativer Renderer vom Skullburglar-Projekt (github.com/nlwstein/skullburglar, BSD 3-Clause).',
        'Moteur de rendu natif par le projet Skullburglar (github.com/nlwstein/skullburglar, BSD 3-Clause).',
        'Renderizador nativo del proyecto Skullburglar (github.com/nlwstein/skullburglar, BSD 3-Clause).',
        'Renderer nativo del progetto Skullburglar (github.com/nlwstein/skullburglar, BSD 3-Clause).'),
    'Motion blur': (
        'Bewegungsunschärfe',
        'Flou de mouvement',
        'Desenfoque de movimiento',
        'Sfocatura di movimento'),
    'Depth of field': (
        'Tiefenschärfe',
        'Profondeur de champ',
        'Profundidad de campo',
        'Profondità di campo'),
    'Bloom': (
        'Bloom',
        'Bloom',
        'Bloom',
        'Bloom'),
    'Lens flares': (
        'Linsenreflexe',
        "Reflets d'objectif",
        'Destellos de lente',
        'Riflessi lente'),
    'Heat haze / distortion': (
        'Hitzeflimmern / Verzerrung',
        'Brume de chaleur / distorsion',
        'Calima / distorsión',
        'Foschia di calore / distorsione'),
    'Brightness (%)': (
        'Helligkeit (%)',
        'Luminosité (%)',
        'Brillo (%)',
        'Luminosità (%)'),
    'Brightness is for the native renderer (Xenos ignores it); black and white stay as they are.': (
        'Helligkeit gilt für den nativen Renderer (Xenos ignoriert sie); Schwarz und Weiß bleiben unverändert.',
        "La luminosité s'applique au moteur de rendu natif (Xenos l'ignore) ; le noir et le blanc restent inchangés.",
        'El brillo es para el renderizador nativo (Xenos lo ignora); el negro y el blanco no cambian.',
        'La luminosità vale per il renderer nativo (Xenos la ignora); nero e bianco restano invariati.'),
    'Field of view (%)': (
        'Sichtfeld (%)',
        'Champ de vision (%)',
        'Campo de visión (%)',
        'Campo visivo (%)'),
    'Look further up and down': (
        'Weiter nach oben und unten schauen',
        'Regarder plus loin en haut et en bas',
        'Mirar más arriba y abajo',
        'Guarda più in alto e in basso'),
    'No camera auto-recentre': (
        'Keine automatische Kamera-Zentrierung',
        'Pas de recentrage automatique de la caméra',
        'Sin recentrado automático de la cámara',
        'Nessun ricentramento automatico della telecamera'),
    'Linear stick turning (no turn acceleration, controller)': (
        'Lineares Stick-Drehen (keine Dreh-Beschleunigung, Controller)',
        'Rotation linéaire au stick (sans accélération, manette)',
        'Giro lineal con el stick (sin aceleración de giro, mando)',
        'Rotazione lineare con lo stick (senza accelerazione, controller)'),
    'Keyboard and mouse': (
        'Tastatur und Maus',
        'Clavier et souris',
        'Teclado y ratón',
        'Tastiera e mouse'),
    'Key binds': (
        'Tastenbelegung',
        'Touches',
        'Asignación de teclas',
        'Tasti'),
    'Stick dead zone (%)': (
        'Stick-Totzone (%)',
        'Zone morte du stick (%)',
        'Zona muerta del stick (%)',
        'Zona morta dello stick (%)'),
    'Stick turn speed (%)': (
        'Stick-Drehgeschwindigkeit (%)',
        'Vitesse de rotation du stick (%)',
        'Velocidad de giro del stick (%)',
        'Velocità di rotazione dello stick (%)'),
    'Controller vibration (%, 0 = off)': (
        'Controller-Vibration (%, 0 = aus)',
        'Vibrations de la manette (%, 0 = désactivées)',
        'Vibración del mando (%, 0 = desactivada)',
        'Vibrazione del controller (%, 0 = disattivata)'),
    'Mouse': (
        'Maus',
        'Souris',
        'Ratón',
        'Mouse'),
    'Mouse turns the camera directly (mouse look)': (
        'Maus dreht die Kamera direkt (Maussteuerung)',
        'La souris tourne directement la caméra (visée souris)',
        'El ratón gira la cámara directamente (vista con ratón)',
        'Il mouse ruota direttamente la telecamera (mouse look)'),
    'Direct (1:1)': (
        'Direkt (1:1)',
        'Direct (1:1)',
        'Directo (1:1)',
        'Diretto (1:1)'),
    'Mouse sensitivity (%)': (
        'Mausempfindlichkeit (%)',
        'Sensibilité de la souris (%)',
        'Sensibilidad del ratón (%)',
        'Sensibilità del mouse (%)'),
    'Aiming sensitivity (% of mouse)': (
        'Zielempfindlichkeit (% der Maus)',
        'Sensibilité de visée (% de la souris)',
        'Sensibilidad al apuntar (% del ratón)',
        'Sensibilità di mira (% del mouse)'),
    'Mouse camera smoothing (%)': (
        'Kameraglättung der Maus (%)',
        'Lissage de la caméra à la souris (%)',
        'Suavizado de cámara con ratón (%)',
        'Smussamento della telecamera col mouse (%)'),
    "Smoothing: how much of the game's camera easing stays with mouse look (lower is more responsive). Aiming sensitivity applies over the shoulder and when shooting from cover.": (
        'Glättung: wie viel der Kameraverzögerung des Spiels bei Maussteuerung bleibt (weniger reagiert direkter). Die Zielempfindlichkeit gilt beim Zielen über die Schulter und beim Schießen aus der Deckung.',
        "Lissage : la part de l'amortissement de caméra du jeu conservée avec la souris (moins = plus réactif). La sensibilité de visée s'applique en visée par-dessus l'épaule et en tirant depuis un abri.",
        'Suavizado: cuánto del suavizado de cámara del juego se mantiene con el ratón (menos es más directo). La sensibilidad al apuntar se aplica al apuntar sobre el hombro y al disparar desde cobertura.',
        "Smussamento: quanta parte dell'ammorbidimento della telecamera del gioco resta con il mouse (meno è più reattivo). La sensibilità di mira vale mirando sopra la spalla e sparando dalla copertura."),
    'Open saves folder': (
        'Spielstand-Ordner öffnen',
        'Ouvrir le dossier des sauvegardes',
        'Abrir carpeta de partidas',
        'Apri la cartella dei salvataggi'),
    'Back up saves': (
        'Spielstände sichern',
        'Sauvegarder les parties',
        'Copia de seguridad de partidas',
        'Esegui backup dei salvataggi'),
    'Refresh': (
        'Aktualisieren',
        'Actualiser',
        'Actualizar',
        'Aggiorna'),
    'Save': (
        'Speichern',
        'Enregistrer',
        'Guardar',
        'Salva'),
    'Last saved': (
        'Zuletzt gespeichert',
        'Dernier enregistrement',
        'Guardada por última vez',
        'Ultimo salvataggio'),
    'Size': (
        'Größe',
        'Taille',
        'Tamaño',
        'Dimensione'),
    'Folder': (
        'Ordner',
        'Dossier',
        'Carpeta',
        'Cartella'),
    '{n} KB': (
        '{n} KB',
        '{n} Ko',
        '{n} KB',
        '{n} KB'),
    '{n} saved game. ': (
        '{n} Spielstand. ',
        '{n} sauvegarde. ',
        '{n} partida guardada. ',
        '{n} salvataggio. '),
    '{n} saved games. ': (
        '{n} Spielstände. ',
        '{n} sauvegardes. ',
        '{n} partidas guardadas. ',
        '{n} salvataggi. '),
    'No saved games yet. ': (
        'Noch keine Spielstände. ',
        "Aucune sauvegarde pour l'instant. ",
        'Aún no hay partidas guardadas. ',
        'Ancora nessun salvataggio. '),
    'Saves folder: {folder}': (
        'Spielstand-Ordner: {folder}',
        'Dossier des sauvegardes : {folder}',
        'Carpeta de partidas: {folder}',
        'Cartella dei salvataggi: {folder}'),
    'Double-click a save to open its folder.': (
        'Doppelklicke auf einen Spielstand, um seinen Ordner zu öffnen.',
        'Double-cliquez sur une sauvegarde pour ouvrir son dossier.',
        'Haz doble clic en una partida para abrir su carpeta.',
        'Fai doppio clic su un salvataggio per aprirne la cartella.'),
    '{got} of {total} unlocked    {score} of {max} G': (
        '{got} von {total} freigeschaltet    {score} von {max} G',
        '{got} sur {total} débloqués    {score} sur {max} G',
        '{got} de {total} desbloqueados    {score} de {max} G',
        '{got} di {total} sbloccati    {score} di {max} G'),
    'Unlocked {date}': (
        'Freigeschaltet am {date}',
        'Débloqué le {date}',
        'Desbloqueado el {date}',
        'Sbloccato il {date}'),
    'Locked': (
        'Gesperrt',
        'Verrouillé',
        'Bloqueado',
        'Bloccato'),
    'Start the game once (to the title screen) and its achievements appear here.': (
        'Starte das Spiel einmal (bis zum Titelbildschirm), dann erscheinen hier seine Erfolge.',
        "Lancez le jeu une fois (jusqu'à l'écran titre) et ses succès apparaîtront ici.",
        'Inicia el juego una vez (hasta la pantalla de título) y sus logros aparecerán aquí.',
        'Avvia il gioco una volta (fino alla schermata del titolo) e i suoi obiettivi appariranno qui.'),
    'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec': (
        'Jan. Feb. März Apr. Mai Juni Juli Aug. Sep. Okt. Nov. Dez.',
        'janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.',
        'ene. feb. mar. abr. may. jun. jul. ago. sept. oct. nov. dic.',
        'gen feb mar apr mag giu lug ago set ott nov dic'),
    '{n} G': (
        '{n} G',
        '{n} G',
        '{n} G',
        '{n} G'),
    "Couldn't read the achievements: {error}": (
        'Die Erfolge konnten nicht gelesen werden: {error}',
        'Impossible de lire les succès : {error}',
        'No se pudieron leer los logros: {error}',
        'Impossibile leggere gli obiettivi: {error}'),
    'Play': (
        'Spielen',
        'Jouer',
        'Jugar',
        'Gioca'),
    'Quit': (
        'Beenden',
        'Quitter',
        'Salir',
        'Esci'),
    'Defaults': (
        'Standard',
        'Par défaut',
        'Predeterminado',
        'Predefiniti'),
    'Close launcher when the game starts': (
        'Launcher beim Spielstart schließen',
        'Fermer le lanceur au lancement du jeu',
        'Cerrar el lanzador al iniciar el juego',
        "Chiudi il launcher all'avvio del gioco"),
    'Experimental options may cause glitches. Set them back to default to restore the original game.': (
        'Experimentelle Optionen können Fehler verursachen. Setze sie auf Standard zurück, um das Originalspiel wiederherzustellen.',
        "Les options expérimentales peuvent causer des problèmes. Remettez-les par défaut pour retrouver le jeu d'origine.",
        'Las opciones experimentales pueden causar fallos. Devuélvelas a sus valores predeterminados para recuperar el juego original.',
        'Le opzioni sperimentali possono causare problemi. Riportale ai valori predefiniti per ripristinare il gioco originale.'),
    'Settings saved.': (
        'Einstellungen gespeichert.',
        'Paramètres enregistrés.',
        'Ajustes guardados.',
        'Impostazioni salvate.'),
    'Started with {summary}.': (
        'Gestartet mit {summary}.',
        'Lancé avec {summary}.',
        'Iniciado con {summary}.',
        'Avviato con {summary}.'),
    'original game config': (
        'Original-Spielkonfiguration',
        "configuration d'origine du jeu",
        'configuración original del juego',
        'configurazione originale del gioco'),
    '{n} config change(s)': (
        '{n} Konfigurationsänderung(en)',
        '{n} modification(s) de configuration',
        '{n} cambio(s) de configuración',
        '{n} modifica/e alla configurazione'),
    'Checking for updates...': (
        'Suche nach Updates...',
        'Recherche de mises à jour...',
        'Buscando actualizaciones...',
        'Ricerca aggiornamenti...'),
    "Couldn't reach GitHub to check for updates.": (
        'GitHub war nicht erreichbar, um nach Updates zu suchen.',
        'Impossible de joindre GitHub pour rechercher des mises à jour.',
        'No se pudo conectar con GitHub para buscar actualizaciones.',
        'Impossibile raggiungere GitHub per cercare aggiornamenti.'),
    'Version {version} is out: "Download and update" above.': (
        'Version {version} ist erschienen: oben "Herunterladen und aktualisieren".',
        'La version {version} est disponible : « Télécharger et mettre à jour » ci-dessus.',
        'Ya está la versión {version}: "Descargar y actualizar" arriba.',
        'È uscita la versione {version}: "Scarica e aggiorna" qui sopra.'),
    'You have the latest version ({version}).': (
        'Du hast die neueste Version ({version}).',
        'Vous avez la dernière version ({version}).',
        'Tienes la versión más reciente ({version}).',
        "Hai l'ultima versione ({version})."),
    'Downloading {version}...': (
        'Lade {version} herunter...',
        'Téléchargement de la {version}...',
        'Descargando {version}...',
        'Download di {version}...'),
    'Download failed ({error}). Use "What\'s new" to download it yourself.': (
        'Download fehlgeschlagen ({error}). Lade es über "Was ist neu" selbst herunter.',
        'Échec du téléchargement ({error}). Utilisez « Nouveautés » pour le télécharger vous-même.',
        'La descarga falló ({error}). Usa "Novedades" para descargarlo tú mismo.',
        'Download non riuscito ({error}). Usa "Novità" per scaricarlo tu.'),
    'Downloaded {version} to {folder}.': (
        '{version} nach {folder} heruntergeladen.',
        '{version} téléchargée dans {folder}.',
        '{version} descargada en {folder}.',
        '{version} scaricata in {folder}.'),
    'On foot': (
        'Zu Fuß',
        'À pied',
        'A pie',
        'A piedi'),
    'Move': (
        'Bewegen',
        'Se déplacer',
        'Moverse',
        'Muoversi'),
    'Look around': (
        'Umsehen',
        'Regarder autour',
        'Mirar alrededor',
        'Guardarsi intorno'),
    'Left mouse': (
        'Linke Maustaste',
        'Clic gauche',
        'Botón izquierdo',
        'Tasto sinistro'),
    'Fire': (
        'Schießen',
        'Tirer',
        'Disparar',
        'Spara'),
    'Right mouse': (
        'Rechte Maustaste',
        'Clic droit',
        'Botón derecho',
        'Tasto destro'),
    'Aim; in cover with a gun, pop out': (
        'Zielen; in Deckung mit Waffe: hervorkommen',
        'Viser ; à couvert avec une arme, sortir',
        'Apuntar; a cubierto con un arma, asomarse',
        "Mira; in copertura con un'arma, sporgiti"),
    'Shift': (
        'Umschalt',
        'Maj',
        'Mayús',
        'Maiusc'),
    'Sprint': (
        'Sprinten',
        'Sprinter',
        'Esprintar',
        'Scatto'),
    'Ctrl': (
        'Strg',
        'Ctrl',
        'Ctrl',
        'Ctrl'),
    'Crouch': (
        'Ducken',
        "S'accroupir",
        'Agacharse',
        'Accovacciarsi'),
    'Space or Enter': (
        'Leertaste oder Eingabe',
        'Espace ou Entrée',
        'Espacio o Intro',
        'Spazio o Invio'),
    'Action: doors, climb, vault, cover; block': (
        'Aktion: Türen, klettern, springen, Deckung; blocken',
        'Action : portes, escalader, sauter, se mettre à couvert ; bloquer',
        'Acción: puertas, trepar, saltar, cobertura; bloquear',
        'Azione: porte, arrampicarsi, scavalcare, copertura; parata'),
    'F or Backspace': (
        'F oder Rücktaste',
        'F ou Retour arrière',
        'F o Retroceso',
        'F o Backspace'),
    'Takedown; skip cutscenes': (
        'Takedown; Zwischensequenzen überspringen',
        'Neutralisation ; passer les cinématiques',
        'Derribo; saltar escenas',
        'Atterramento; salta i filmati'),
    'E or R': (
        'E oder R',
        'E ou R',
        'E o R',
        'E o R'),
    'Reload': (
        'Nachladen',
        'Recharger',
        'Recargar',
        'Ricarica'),
    'Bourne Instinct': (
        'Bourne-Instinkt',
        'Instinct de Bourne',
        'Instinto Bourne',
        'Istinto di Bourne'),
    'Draw / holster the gun': (
        'Waffe ziehen / wegstecken',
        "Dégainer / ranger l'arme",
        'Sacar / guardar el arma',
        "Estrai / riponi l'arma"),
    'Middle mouse': (
        'Mittlere Maustaste',
        'Clic du milieu',
        'Botón central',
        'Tasto centrale'),
    'Recentre the camera; switch shoulder when aiming': (
        'Kamera zentrieren; beim Zielen Schulter wechseln',
        "Recentrer la caméra ; changer d'épaule en visant",
        'Recentrar la cámara; cambiar de hombro al apuntar',
        'Ricentra la telecamera; cambia spalla mirando'),
    'D-pad up / down / left / right': (
        'Steuerkreuz hoch / runter / links / rechts',
        'Croix directionnelle haut / bas / gauche / droite',
        'Cruceta arriba / abajo / izquierda / derecha',
        'Croce direzionale su / giù / sinistra / destra'),
    'Esc': (
        'Esc',
        'Échap',
        'Esc',
        'Esc'),
    'Pause': (
        'Pause',
        'Pause',
        'Pausa',
        'Pausa'),
    'Tab': (
        'Tab',
        'Tab',
        'Tab',
        'Tab'),
    'Back': (
        'Zurück',
        'Retour',
        'Atrás',
        'Indietro'),
    'Fights': (
        'Kämpfe',
        'Combats',
        'Peleas',
        'Combattimenti'),
    'Light attack': (
        'Leichter Angriff',
        'Attaque légère',
        'Ataque ligero',
        'Attacco leggero'),
    'Heavy attack': (
        'Schwerer Angriff',
        'Attaque lourde',
        'Ataque fuerte',
        'Attacco pesante'),
    'Space': (
        'Leertaste',
        'Espace',
        'Espacio',
        'Spazio'),
    'Block': (
        'Blocken',
        'Bloquer',
        'Bloquear',
        'Parata'),
    'Takedown, once a tier of the adrenaline meter is full': (
        'Takedown, sobald eine Stufe der Adrenalinanzeige voll ist',
        "Neutralisation, dès qu'un niveau de la jauge d'adrénaline est plein",
        'Derribo, cuando un nivel del medidor de adrenalina está lleno',
        "Atterramento, quando un livello dell'indicatore di adrenalina è pieno"),
    "Quick-time events: the button's place on the diamond": (
        'Quick-Time-Events: Position der Taste auf der Raute',
        'Actions contextuelles : position du bouton sur le losange',
        'Eventos rápidos: posición del botón en el rombo',
        'Quick time event: posizione del tasto sul rombo'),
    'Top (Y)': (
        'Oben (Y)',
        'Haut (Y)',
        'Arriba (Y)',
        'Sopra (Y)'),
    'Left (X)': (
        'Links (X)',
        'Gauche (X)',
        'Izquierda (X)',
        'Sinistra (X)'),
    'Bottom (A)': (
        'Unten (A)',
        'Bas (A)',
        'Abajo (A)',
        'Sotto (A)'),
    'Right (B)': (
        'Rechts (B)',
        'Droite (B)',
        'Derecha (B)',
        'Destra (B)'),
    'Menus': (
        'Menüs',
        'Menus',
        'Menús',
        'Menu'),
    'Enter or Space': (
        'Eingabe oder Leertaste',
        'Entrée ou Espace',
        'Intro o Espacio',
        'Invio o Spazio'),
    'Accept; start on the title screen': (
        'Bestätigen; auf dem Titelbildschirm starten',
        "Valider ; démarrer sur l'écran titre",
        'Aceptar; empezar en la pantalla de título',
        'Conferma; avvia nella schermata del titolo'),
    'Backspace or F': (
        'Rücktaste oder F',
        'Retour arrière ou F',
        'Retroceso o F',
        'Backspace o F'),
    'W / S or arrow keys': (
        'W / S oder Pfeiltasten',
        'W / S ou flèches',
        'W / S o flechas',
        'W / S o frecce'),
    'Move up and down': (
        'Hoch und runter bewegen',
        'Monter et descendre',
        'Mover arriba y abajo',
        'Muovi su e giù'),
    'The layout is fixed: the prompts and the key images in the game are drawn for it.': (
        'Die Belegung ist fest: Die Hinweise und Tastenbilder im Spiel sind dafür gezeichnet.',
        'La disposition est fixe : les indications et les images de touches du jeu sont dessinées pour elle.',
        'La distribución es fija: los avisos y las imágenes de teclas del juego están hechos para ella.',
        'La disposizione è fissa: i suggerimenti e le immagini dei tasti nel gioco sono disegnati per essa.'),
    'Close': (
        'Schließen',
        'Fermer',
        'Cerrar',
        'Chiudi'),
    'Full page with notes': (
        'Ganze Seite mit Hinweisen',
        'Page complète avec notes',
        'Página completa con notas',
        'Pagina completa con note'),
    'Update': (
        'Update',
        'Mise à jour',
        'Actualización',
        'Aggiornamento'),
    'Crash report': (
        'Absturzbericht',
        'Rapport de plantage',
        'Informe de error',
        'Rapporto di arresto anomalo'),
    'Locate': (
        'Suchen',
        'Localiser',
        'Localizar',
        'Individua'),
    'Install running': (
        'Installation läuft',
        'Installation en cours',
        'Instalación en curso',
        'Installazione in corso'),
    '{version} is downloaded.\n\nStart it now? This launcher closes, and the new one asks you to reinstall the game (pick your disc image) so the game is rebuilt with the update.': (
        '{version} ist heruntergeladen.\n\nJetzt starten? Dieser Launcher wird geschlossen, und der neue bittet dich, das Spiel neu zu installieren (wähle dein Disc-Abbild), damit es mit dem Update neu erstellt wird.',
        'La {version} est téléchargée.\n\nLa lancer maintenant ? Ce lanceur se ferme, et le nouveau vous demande de réinstaller le jeu (choisissez votre image disque) pour le recompiler avec la mise à jour.',
        'La {version} está descargada.\n\n¿Iniciarla ahora? Este lanzador se cierra y el nuevo te pedirá reinstalar el juego (elige tu imagen de disco) para recompilarlo con la actualización.',
        "La {version} è stata scaricata.\n\nAvviarla ora? Questo launcher si chiude e il nuovo ti chiederà di reinstallare il gioco (scegli la tua immagine disco) per ricompilarlo con l'aggiornamento."),
    "Couldn't start {file}: {error}": (
        '{file} konnte nicht gestartet werden: {error}',
        'Impossible de lancer {file} : {error}',
        'No se pudo iniciar {file}: {error}',
        'Impossibile avviare {file}: {error}'),
    "Couldn't open {folder}: {error}": (
        '{folder} konnte nicht geöffnet werden: {error}',
        "Impossible d'ouvrir {folder} : {error}",
        'No se pudo abrir {folder}: {error}',
        'Impossibile aprire {folder}: {error}'),
    "Couldn't back up the saves: {error}": (
        'Die Spielstände konnten nicht gesichert werden: {error}',
        'Impossible de sauvegarder les parties : {error}',
        'No se pudo hacer la copia de seguridad de las partidas: {error}',
        'Impossibile eseguire il backup dei salvataggi: {error}'),
    'Saved {file} to {folder}.\n\nTo restore it, close the game and unzip it into {saves folder}, replacing the files there.': (
        '{file} wurde in {folder} gespeichert.\n\nZum Wiederherstellen schließe das Spiel und entpacke die Datei nach {saves folder}, wobei die vorhandenen Dateien ersetzt werden.',
        '{file} enregistré dans {folder}.\n\nPour le restaurer, fermez le jeu et décompressez-le dans {saves folder} en remplaçant les fichiers existants.',
        '{file} guardado en {folder}.\n\nPara restaurarlo, cierra el juego y descomprímelo en {saves folder}, reemplazando los archivos que haya.',
        '{file} salvato in {folder}.\n\nPer ripristinarlo, chiudi il gioco ed estrailo in {saves folder}, sostituendo i file presenti.'),
    "Couldn't open the folder: {error}": (
        'Der Ordner konnte nicht geöffnet werden: {error}',
        "Impossible d'ouvrir le dossier : {error}",
        'No se pudo abrir la carpeta: {error}',
        'Impossibile aprire la cartella: {error}'),
    "Couldn't save the report: {error}": (
        'Der Bericht konnte nicht gespeichert werden: {error}',
        "Impossible d'enregistrer le rapport : {error}",
        'No se pudo guardar el informe: {error}',
        'Impossibile salvare il rapporto: {error}'),
    'Saved {file} to {folder}.\n\nAttach it when you report a problem. It contains the game log, your launcher settings and any crash dump (no game files).': (
        '{file} wurde in {folder} gespeichert.\n\nHänge die Datei an, wenn du ein Problem meldest. Sie enthält das Spiel-Log, deine Launcher-Einstellungen und ggf. einen Absturz-Dump (keine Spieldateien).',
        '{file} enregistré dans {folder}.\n\nJoignez-le quand vous signalez un problème. Il contient le journal du jeu, vos paramètres du lanceur et un éventuel vidage de plantage (aucun fichier du jeu).',
        '{file} guardado en {folder}.\n\nAdjúntalo cuando informes de un problema. Contiene el registro del juego, tus ajustes del lanzador y cualquier volcado de error (ningún archivo del juego).',
        '{file} salvato in {folder}.\n\nAllegalo quando segnali un problema. Contiene il log del gioco, le impostazioni del launcher ed eventuali dump di arresto anomalo (nessun file del gioco).'),
    'Save your changed settings before quitting?': (
        'Geänderte Einstellungen vor dem Beenden speichern?',
        'Enregistrer les paramètres modifiés avant de quitter ?',
        '¿Guardar los ajustes cambiados antes de salir?',
        'Salvare le impostazioni modificate prima di uscire?'),
    "The game hasn't been rebuilt for {version} yet, so this version's changes aren't in it, and its new settings may not work.\n\nPlay anyway? (Reinstall now to rebuild it.)": (
        'Das Spiel wurde noch nicht für {version} neu erstellt, daher fehlen die Änderungen dieser Version und neue Einstellungen funktionieren eventuell nicht.\n\nTrotzdem spielen? (Installiere jetzt neu, um es neu zu erstellen.)',
        "Le jeu n'a pas encore été recompilé pour la {version} : les changements de cette version n'y sont pas, et ses nouveaux paramètres risquent de ne pas fonctionner.\n\nJouer quand même ? (Réinstallez maintenant pour le recompiler.)",
        'El juego aún no se ha recompilado para la {version}, así que los cambios de esta versión no están y sus nuevos ajustes pueden no funcionar.\n\n¿Jugar de todos modos? (Reinstala ahora para recompilarlo.)',
        'Il gioco non è ancora stato ricompilato per la {version}, quindi le modifiche di questa versione mancano e le nuove impostazioni potrebbero non funzionare.\n\nGiocare comunque? (Reinstalla ora per ricompilarlo.)'),
    "Couldn't update the game's config files. Is the game already running?": (
        'Die Konfigurationsdateien des Spiels konnten nicht aktualisiert werden. Läuft das Spiel bereits?',
        'Impossible de mettre à jour les fichiers de configuration du jeu. Le jeu est-il déjà lancé ?',
        'No se pudieron actualizar los archivos de configuración del juego. ¿Ya está abierto el juego?',
        'Impossibile aggiornare i file di configurazione del gioco. Il gioco è già in esecuzione?'),
    "Couldn't apply the config settings ({error}).\n\nStart the game with its original config instead?": (
        'Die Konfigurationseinstellungen konnten nicht angewendet werden ({error}).\n\nDas Spiel stattdessen mit seiner Originalkonfiguration starten?',
        "Impossible d'appliquer les paramètres de configuration ({error}).\n\nLancer le jeu avec sa configuration d'origine à la place ?",
        'No se pudieron aplicar los ajustes de configuración ({error}).\n\n¿Iniciar el juego con su configuración original?',
        'Impossibile applicare le impostazioni di configurazione ({error}).\n\nAvviare il gioco con la configurazione originale?'),
    "Couldn't change the intro movies ({error}). Starting anyway.": (
        'Die Intro-Videos konnten nicht geändert werden ({error}). Starte trotzdem.',
        "Impossible de modifier les vidéos d'introduction ({error}). Lancement quand même.",
        'No se pudieron cambiar los vídeos de introducción ({error}). Se inicia de todos modos.',
        'Impossibile modificare i video introduttivi ({error}). Avvio comunque.'),
    "The native renderer isn't installed (this build's SDK wasn't made with it). Starting with Xenos instead.": (
        'Der native Renderer ist nicht installiert (das SDK dieses Builds enthält ihn nicht). Starte stattdessen mit Xenos.',
        "Le moteur de rendu natif n'est pas installé (le SDK de cette version ne l'inclut pas). Lancement avec Xenos à la place.",
        'El renderizador nativo no está instalado (el SDK de esta compilación no lo incluye). Se inicia con Xenos.',
        "Il renderer nativo non è installato (l'SDK di questa build non lo include). Avvio con Xenos."),
    "Couldn't start the game: {error}": (
        'Das Spiel konnte nicht gestartet werden: {error}',
        'Impossible de lancer le jeu : {error}',
        'No se pudo iniciar el juego: {error}',
        'Impossibile avviare il gioco: {error}'),
    "That folder doesn't contain default.xex.": (
        'Dieser Ordner enthält keine default.xex.',
        'Ce dossier ne contient pas default.xex.',
        'Esa carpeta no contiene default.xex.',
        'Quella cartella non contiene default.xex.'),
    'An install is still running. Quit anyway?\nRunning the launcher again will pick up where it left off.': (
        'Eine Installation läuft noch. Trotzdem beenden?\nWenn du den Launcher erneut startest, macht er dort weiter, wo er aufgehört hat.',
        "Une installation est encore en cours. Quitter quand même ?\nRelancer le lanceur reprendra là où il s'est arrêté.",
        'Todavía hay una instalación en curso. ¿Salir de todos modos?\nAl volver a abrir el lanzador, continuará donde se quedó.',
        "C'è ancora un'installazione in corso. Uscire comunque?\nRiaprendo il launcher, riprenderà da dove si era fermato."),
    'Already installed? Locate tbc.exe...': (
        'Bereits installiert? tbc.exe suchen...',
        'Déjà installé ? Localiser tbc.exe...',
        '¿Ya instalado? Localizar tbc.exe...',
        'Già installato? Individua tbc.exe...'),
    'Locate tbc.exe': (
        'tbc.exe suchen',
        'Localiser tbc.exe',
        'Localizar tbc.exe',
        'Individua tbc.exe'),
    'Programs': (
        'Programme',
        'Programmes',
        'Programas',
        'Programmi'),
    'Choose the extracted game folder (the one with default.xex)': (
        'Wähle den entpackten Spielordner (den mit default.xex)',
        'Choisissez le dossier du jeu extrait (celui avec default.xex)',
        'Elige la carpeta del juego extraída (la que tiene default.xex)',
        'Scegli la cartella del gioco estratta (quella con default.xex)'),
    'The Bourne Conspiracy - Install & Play': (
        'The Bourne Conspiracy - Installieren & Spielen',
        'The Bourne Conspiracy - Installer et jouer',
        'The Bourne Conspiracy - Instalar y jugar',
        'The Bourne Conspiracy - Installa e gioca'),
    'Your disc. One installer. Ready to play.': (
        'Deine Disc. Ein Installer. Bereit zum Spielen.',
        'Votre disque. Un installateur. Prêt à jouer.',
        'Tu disco. Un instalador. Listo para jugar.',
        'Il tuo disco. Un installer. Pronto per giocare.'),
    '1  Choose your game disc image': (
        '1  Wähle dein Disc-Abbild des Spiels',
        "1  Choisissez l'image disque du jeu",
        '1  Elige la imagen de disco del juego',
        "1  Scegli l'immagine disco del gioco"),
    'Choose ISO...': (
        'ISO wählen...',
        "Choisir l'ISO...",
        'Elegir ISO...',
        'Scegli ISO...'),
    '2  Install location': (
        '2  Installationsort',
        "2  Emplacement d'installation",
        '2  Ubicación de instalación',
        '2  Percorso di installazione'),
    'Change...': (
        'Ändern...',
        'Modifier...',
        'Cambiar...',
        'Cambia...'),
    'The installer reads your ISO and builds the game on this PC. First setup may download several GB and take a while. Windows may ask for administrator permission.': (
        'Der Installer liest deine ISO und erstellt das Spiel auf diesem PC. Die erste Einrichtung lädt eventuell mehrere GB herunter und dauert eine Weile. Windows fragt eventuell nach Administratorrechten.',
        "L'installateur lit votre ISO et compile le jeu sur ce PC. La première installation peut télécharger plusieurs Go et prendre un moment. Windows peut demander l'autorisation d'administrateur.",
        'El instalador lee tu ISO y compila el juego en este PC. La primera instalación puede descargar varios GB y tardar un rato. Windows puede pedir permiso de administrador.',
        "L'installer legge la tua ISO e compila il gioco su questo PC. La prima installazione può scaricare diversi GB e richiedere un po' di tempo. Windows potrebbe chiedere l'autorizzazione di amministratore."),
    'Allow required components to be downloaded and installed (Visual Studio Build Tools, ReXGlue SDK)': (
        'Herunterladen und Installieren benötigter Komponenten erlauben (Visual Studio Build Tools, ReXGlue SDK)',
        "Autoriser le téléchargement et l'installation des composants nécessaires (Visual Studio Build Tools, ReXGlue SDK)",
        'Permitir descargar e instalar los componentes necesarios (Visual Studio Build Tools, ReXGlue SDK)',
        "Consenti il download e l'installazione dei componenti necessari (Visual Studio Build Tools, ReXGlue SDK)"),
    'Choose your ISO, then click Install.': (
        'Wähle deine ISO und klicke dann auf Installieren.',
        'Choisissez votre ISO, puis cliquez sur Installer.',
        'Elige tu ISO y luego haz clic en Instalar.',
        'Scegli la tua ISO, poi fai clic su Installa.'),
    '+ Installation details': (
        '+ Installationsdetails',
        "+ Détails de l'installation",
        '+ Detalles de la instalación',
        "+ Dettagli dell'installazione"),
    '- Installation details': (
        '- Installationsdetails',
        "- Détails de l'installation",
        '- Detalles de la instalación',
        "- Dettagli dell'installazione"),
    'Install': (
        'Installieren',
        'Installer',
        'Instalar',
        'Installa'),
    'Installing...': (
        'Installiere...',
        'Installation...',
        'Instalando...',
        'Installazione...'),
    'Continue': (
        'Weiter',
        'Continuer',
        'Continuar',
        'Continua'),
    'Open log': (
        'Log öffnen',
        'Ouvrir le journal',
        'Abrir registro',
        'Apri il log'),
    'Choose your game disc image': (
        'Wähle dein Disc-Abbild des Spiels',
        "Choisissez l'image disque du jeu",
        'Elige la imagen de disco del juego',
        "Scegli l'immagine disco del gioco"),
    'Disc images': (
        'Disc-Abbilder',
        'Images disque',
        'Imágenes de disco',
        'Immagini disco'),
    'All files': (
        'Alle Dateien',
        'Tous les fichiers',
        'Todos los archivos',
        'Tutti i file'),
    'Choose install location': (
        'Installationsort wählen',
        "Choisir l'emplacement d'installation",
        'Elegir ubicación de instalación',
        'Scegli il percorso di installazione'),
    'Log': (
        'Log',
        'Journal',
        'Registro',
        'Log'),
    "There's no install log yet.": (
        'Es gibt noch kein Installations-Log.',
        "Il n'y a pas encore de journal d'installation.",
        'Todavía no hay registro de instalación.',
        "Non c'è ancora un log di installazione."),
    'Choose ISO': (
        'ISO wählen',
        "Choisir l'ISO",
        'Elegir ISO',
        'Scegli ISO'),
    "Choose your game's .iso file first.": (
        'Wähle zuerst die .iso-Datei deines Spiels.',
        "Choisissez d'abord le fichier .iso de votre jeu.",
        'Elige primero el archivo .iso de tu juego.',
        'Scegli prima il file .iso del gioco.'),
    'Install location': (
        'Installationsort',
        "Emplacement d'installation",
        'Ubicación de instalación',
        'Percorso di installazione'),
    'Please choose an install location without these characters: {characters}\n\nThe build tools treat them as special characters and the build fails.\nFor example: {folder}': (
        'Bitte wähle einen Installationsort ohne diese Zeichen: {characters}\n\nDie Build-Tools behandeln sie als Sonderzeichen und der Build schlägt fehl.\nZum Beispiel: {folder}',
        "Choisissez un emplacement d'installation sans ces caractères : {characters}\n\nLes outils de compilation les traitent comme des caractères spéciaux et la compilation échoue.\nPar exemple : {folder}",
        'Elige una ubicación de instalación sin estos caracteres: {characters}\n\nLas herramientas de compilación los tratan como caracteres especiales y la compilación falla.\nPor ejemplo: {folder}',
        'Scegli un percorso di installazione senza questi caratteri: {characters}\n\nGli strumenti di compilazione li trattano come caratteri speciali e la compilazione non riesce.\nAd esempio: {folder}'),
    'non-English letters': (
        'nicht-englische Buchstaben',
        'lettres non anglaises',
        'letras que no son del inglés',
        'lettere non inglesi'),
    'Installed! A desktop shortcut was created.': (
        'Installiert! Eine Desktop-Verknüpfung wurde erstellt.',
        'Installé ! Un raccourci a été créé sur le bureau.',
        '¡Instalado! Se ha creado un acceso directo en el escritorio.',
        'Installato! È stato creato un collegamento sul desktop.'),
    'Install stopped. See the message, or click "Open log".': (
        'Installation abgebrochen. Siehe die Meldung oder klicke auf "Log öffnen".',
        'Installation arrêtée. Lisez le message ou cliquez sur « Ouvrir le journal ».',
        'Instalación detenida. Lee el mensaje o haz clic en "Abrir registro".',
        'Installazione interrotta. Leggi il messaggio o fai clic su "Apri il log".'),
    'Install stopped': (
        'Installation abgebrochen',
        'Installation arrêtée',
        'Instalación detenida',
        'Installazione interrotta'),
    'Checking game files...': (
        'Prüfe Spieldateien...',
        'Vérification des fichiers du jeu...',
        'Comprobando los archivos del juego...',
        'Verifica dei file di gioco...'),
    'Reading your disc image...': (
        'Lese dein Disc-Abbild...',
        'Lecture de votre image disque...',
        'Leyendo tu imagen de disco...',
        "Lettura dell'immagine disco..."),
    'Extracting game files...': (
        'Entpacke Spieldateien...',
        'Extraction des fichiers du jeu...',
        'Extrayendo los archivos del juego...',
        'Estrazione dei file di gioco...'),
    'Extracting game files... {percent}%': (
        'Entpacke Spieldateien... {percent} %',
        'Extraction des fichiers du jeu... {percent} %',
        'Extrayendo los archivos del juego... {percent} %',
        'Estrazione dei file di gioco... {percent}%'),
    'Looking for C++ build tools...': (
        'Suche C++-Build-Tools...',
        'Recherche des outils de compilation C++...',
        'Buscando las herramientas de compilación de C++...',
        'Ricerca degli strumenti di compilazione C++...'),
    'Downloading Visual Studio Build Tools installer...': (
        'Lade den Installer der Visual Studio Build Tools herunter...',
        "Téléchargement du programme d'installation de Visual Studio Build Tools...",
        'Descargando el instalador de Visual Studio Build Tools...',
        'Download del programma di installazione di Visual Studio Build Tools...'),
    'Installing Visual Studio Build Tools (several GB, this can take 10-30 minutes)...': (
        'Installiere Visual Studio Build Tools (mehrere GB, kann 10-30 Minuten dauern)...',
        'Installation de Visual Studio Build Tools (plusieurs Go, cela peut prendre 10 à 30 minutes)...',
        'Instalando Visual Studio Build Tools (varios GB, puede tardar de 10 a 30 minutos)...',
        'Installazione di Visual Studio Build Tools (diversi GB, può richiedere 10-30 minuti)...'),
    'Unpacking the ReXGlue SDK...': (
        'Entpacke das ReXGlue SDK...',
        'Décompression du SDK ReXGlue...',
        'Descomprimiendo el SDK de ReXGlue...',
        "Estrazione dell'SDK ReXGlue..."),
    'Downloading ReXGlue SDK {version}...': (
        'Lade ReXGlue SDK {version} herunter...',
        'Téléchargement du SDK ReXGlue {version}...',
        'Descargando el SDK de ReXGlue {version}...',
        "Download dell'SDK ReXGlue {version}..."),
    'Preparing project files...': (
        'Bereite Projektdateien vor...',
        'Préparation des fichiers du projet...',
        'Preparando los archivos del proyecto...',
        'Preparazione dei file del progetto...'),
    "Recompiling the game code (a few minutes, the bar won't move much)...": (
        'Kompiliere den Spielcode neu (einige Minuten, der Balken bewegt sich kaum)...',
        'Recompilation du code du jeu (quelques minutes, la barre bougera peu)...',
        'Recompilando el código del juego (unos minutos, la barra apenas se moverá)...',
        'Ricompilazione del codice del gioco (qualche minuto, la barra si muoverà poco)...'),
    'Configuring the build...': (
        'Konfiguriere den Build...',
        'Configuration de la compilation...',
        'Configurando la compilación...',
        'Configurazione della compilazione...'),
    'Building the game (compiling: this takes a while)...': (
        'Erstelle das Spiel (Kompilieren, das dauert eine Weile)...',
        'Compilation du jeu (cela prend un moment)...',
        'Compilando el juego (esto tarda un rato)...',
        "Compilazione del gioco (richiede un po' di tempo)..."),
    'Building the game... {percent}%': (
        'Erstelle das Spiel... {percent} %',
        'Compilation du jeu... {percent} %',
        'Compilando el juego... {percent} %',
        'Compilazione del gioco... {percent}%'),
    "This doesn't look like an Xbox 360 disc image.\nChoose the .iso file you made from your game disc.": (
        'Das sieht nicht nach einem Xbox-360-Disc-Abbild aus.\nWähle die .iso-Datei, die du von deiner Spiel-Disc erstellt hast.',
        'Cela ne ressemble pas à une image disque Xbox 360.\nChoisissez le fichier .iso créé à partir de votre disque de jeu.',
        'Esto no parece una imagen de disco de Xbox 360.\nElige el archivo .iso que creaste a partir del disco del juego.',
        "Questa non sembra un'immagine disco Xbox 360.\nScegli il file .iso creato dal disco del gioco."),
    'The disc image ends early while reading {file}.\nIt may be incomplete or damaged.': (
        'Das Disc-Abbild endet vorzeitig beim Lesen von {file}.\nEs ist eventuell unvollständig oder beschädigt.',
        "L'image disque se termine prématurément lors de la lecture de {file}.\nElle est peut-être incomplète ou endommagée.",
        'La imagen de disco termina antes de tiempo al leer {file}.\nPuede estar incompleta o dañada.',
        "L'immagine disco termina prima del previsto durante la lettura di {file}.\nPotrebbe essere incompleta o danneggiata."),
    "default.xex on this disc isn't a valid Xbox 360 executable.": (
        'default.xex auf dieser Disc ist keine gültige Xbox-360-Programmdatei.',
        "default.xex sur ce disque n'est pas un exécutable Xbox 360 valide.",
        'default.xex en este disco no es un ejecutable de Xbox 360 válido.',
        'default.xex su questo disco non è un eseguibile Xbox 360 valido.'),
    "Couldn't read the title ID from default.xex.": (
        'Die Titel-ID konnte nicht aus default.xex gelesen werden.',
        "Impossible de lire l'ID du titre dans default.xex.",
        'No se pudo leer el ID del título de default.xex.',
        "Impossibile leggere l'ID del titolo da default.xex."),
    "Couldn't find the ReXGlue SDK {version} for Windows on GitHub.": (
        'ReXGlue SDK {version} für Windows wurde auf GitHub nicht gefunden.',
        'Impossible de trouver le SDK ReXGlue {version} pour Windows sur GitHub.',
        'No se encontró el SDK de ReXGlue {version} para Windows en GitHub.',
        "Impossibile trovare l'SDK ReXGlue {version} per Windows su GitHub."),
    'A build step failed. Click "Open log" for details.\n\nLast output:\n{output}': (
        'Ein Build-Schritt ist fehlgeschlagen. Klicke auf "Log öffnen" für Details.\n\nLetzte Ausgabe:\n{output}',
        'Une étape de compilation a échoué. Cliquez sur « Ouvrir le journal » pour les détails.\n\nDernière sortie :\n{output}',
        'Falló un paso de la compilación. Haz clic en "Abrir registro" para ver los detalles.\n\nÚltima salida:\n{output}',
        'Un passaggio della compilazione non è riuscito. Fai clic su "Apri il log" per i dettagli.\n\nUltimo output:\n{output}'),
    'Not enough free space. The install needs about {needed} GB, and the chosen drive has {free} GB free.': (
        'Nicht genug freier Speicher. Die Installation braucht etwa {needed} GB, auf dem gewählten Laufwerk sind {free} GB frei.',
        "Espace libre insuffisant. L'installation nécessite environ {needed} Go, et le lecteur choisi a {free} Go libres.",
        'No hay suficiente espacio libre. La instalación necesita unos {needed} GB y la unidad elegida tiene {free} GB libres.',
        "Spazio libero insufficiente. L'installazione richiede circa {needed} GB e l'unità scelta ha {free} GB liberi."),
    "Some game files couldn't be extracted from the disc image:\n{files}\nThe image may be incomplete or damaged.": (
        'Einige Spieldateien konnten nicht aus dem Disc-Abbild entpackt werden:\n{files}\nDas Abbild ist eventuell unvollständig oder beschädigt.',
        "Certains fichiers du jeu n'ont pas pu être extraits de l'image disque :\n{files}\nL'image est peut-être incomplète ou endommagée.",
        'No se pudieron extraer algunos archivos del juego de la imagen de disco:\n{files}\nLa imagen puede estar incompleta o dañada.',
        "Alcuni file di gioco non sono stati estratti dall'immagine disco:\n{files}\nL'immagine potrebbe essere incompleta o danneggiata."),
    'This disc image has no default.xex. Is it an Xbox 360 game disc?': (
        'Dieses Disc-Abbild enthält keine default.xex. Ist es eine Xbox-360-Spiel-Disc?',
        "Cette image disque ne contient pas default.xex. S'agit-il d'un disque de jeu Xbox 360 ?",
        'Esta imagen de disco no tiene default.xex. ¿Es un disco de juego de Xbox 360?',
        'Questa immagine disco non contiene default.xex. È un disco di gioco Xbox 360?'),
    'This disc image is a different game (title ID {id}).\nThis installer needs The Bourne Conspiracy (title ID 565507D4).': (
        'Dieses Disc-Abbild ist ein anderes Spiel (Titel-ID {id}).\nDieser Installer braucht The Bourne Conspiracy (Titel-ID 565507D4).',
        'Cette image disque est un autre jeu (ID du titre {id}).\nCet installateur nécessite The Bourne Conspiracy (ID du titre 565507D4).',
        'Esta imagen de disco es de otro juego (ID del título {id}).\nEste instalador necesita The Bourne Conspiracy (ID del título 565507D4).',
        'Questa immagine disco è di un altro gioco (ID titolo {id}).\nQuesto installer richiede The Bourne Conspiracy (ID titolo 565507D4).'),
    'The C++ build tools (Visual Studio Build Tools with Clang) aren\'t installed.\nTick "Allow required components to be downloaded and installed" and try again.': (
        'Die C++-Build-Tools (Visual Studio Build Tools mit Clang) sind nicht installiert.\nSetze den Haken bei "Herunterladen und Installieren benötigter Komponenten erlauben" und versuche es erneut.',
        "Les outils de compilation C++ (Visual Studio Build Tools avec Clang) ne sont pas installés.\nCochez « Autoriser le téléchargement et l'installation des composants nécessaires » et réessayez.",
        'Las herramientas de compilación de C++ (Visual Studio Build Tools con Clang) no están instaladas.\nMarca "Permitir descargar e instalar los componentes necesarios" y vuelve a intentarlo.',
        'Gli strumenti di compilazione C++ (Visual Studio Build Tools con Clang) non sono installati.\nSeleziona "Consenti il download e l\'installazione dei componenti necessari" e riprova.'),
    'Installing Visual Studio Build Tools failed or was cancelled (code {code}).': (
        'Die Installation der Visual Studio Build Tools ist fehlgeschlagen oder wurde abgebrochen (Code {code}).',
        "L'installation de Visual Studio Build Tools a échoué ou a été annulée (code {code}).",
        'La instalación de Visual Studio Build Tools falló o se canceló (código {code}).',
        "L'installazione di Visual Studio Build Tools non è riuscita o è stata annullata (codice {code})."),
    "Build Tools finished installing but couldn't be found. Restart your PC and run the installer again.": (
        'Die Build Tools wurden installiert, aber nicht gefunden. Starte deinen PC neu und führe den Installer erneut aus.',
        "Build Tools s'est installé mais reste introuvable. Redémarrez votre PC et relancez l'installateur.",
        'Build Tools se instaló pero no se encuentra. Reinicia el PC y vuelve a ejecutar el instalador.',
        "Build Tools è stato installato ma non viene trovato. Riavvia il PC ed esegui di nuovo l'installer."),
    "The bundled ReXGlue SDK doesn't have the expected layout.": (
        'Das mitgelieferte ReXGlue SDK hat nicht den erwarteten Aufbau.',
        "Le SDK ReXGlue fourni n'a pas la structure attendue.",
        'El SDK de ReXGlue incluido no tiene la estructura esperada.',
        "L'SDK ReXGlue incluso non ha la struttura prevista."),
    'The ReXGlue SDK needs to be downloaded.\nTick "Allow required components to be downloaded and installed" and try again.': (
        'Das ReXGlue SDK muss heruntergeladen werden.\nSetze den Haken bei "Herunterladen und Installieren benötigter Komponenten erlauben" und versuche es erneut.',
        "Le SDK ReXGlue doit être téléchargé.\nCochez « Autoriser le téléchargement et l'installation des composants nécessaires » et réessayez.",
        'Hay que descargar el SDK de ReXGlue.\nMarca "Permitir descargar e instalar los componentes necesarios" y vuelve a intentarlo.',
        'L\'SDK ReXGlue deve essere scaricato.\nSeleziona "Consenti il download e l\'installazione dei componenti necessari" e riprova.'),
    "The downloaded ReXGlue SDK doesn't have the expected layout.": (
        'Das heruntergeladene ReXGlue SDK hat nicht den erwarteten Aufbau.',
        "Le SDK ReXGlue téléchargé n'a pas la structure attendue.",
        'El SDK de ReXGlue descargado no tiene la estructura esperada.',
        "L'SDK ReXGlue scaricato non ha la struttura prevista."),
    'Installer is missing its project files (payload). Re-download the installer.': (
        'Dem Installer fehlen seine Projektdateien (Payload). Lade den Installer erneut herunter.',
        "Il manque à l'installateur ses fichiers de projet (payload). Retéléchargez l'installateur.",
        'Al instalador le faltan sus archivos de proyecto (payload). Vuelve a descargar el instalador.',
        "Mancano i file di progetto dell'installer (payload). Scarica di nuovo l'installer."),
    'The ReXGlue SDK is missing bin\\rexglue.exe.': (
        'Dem ReXGlue SDK fehlt bin\\rexglue.exe.',
        'Le SDK ReXGlue ne contient pas bin\\rexglue.exe.',
        'Al SDK de ReXGlue le falta bin\\rexglue.exe.',
        "Nell'SDK ReXGlue manca bin\\rexglue.exe."),
    'Code generation finished but produced no sources. Click "Open log" for details.': (
        'Die Codegenerierung ist fertig, hat aber keine Quellen erzeugt. Klicke auf "Log öffnen" für Details.',
        "La génération de code est terminée mais n'a produit aucune source. Cliquez sur « Ouvrir le journal » pour les détails.",
        'La generación de código terminó pero no produjo fuentes. Haz clic en "Abrir registro" para ver los detalles.',
        'La generazione del codice è terminata ma non ha prodotto sorgenti. Fai clic su "Apri il log" per i dettagli.'),
    'The build finished but tbc.exe wasn\'t produced. Click "Open log" for details.': (
        'Der Build ist fertig, aber tbc.exe wurde nicht erzeugt. Klicke auf "Log öffnen" für Details.',
        "La compilation est terminée mais tbc.exe n'a pas été produit. Cliquez sur « Ouvrir le journal » pour les détails.",
        'La compilación terminó pero no se generó tbc.exe. Haz clic en "Abrir registro" para ver los detalles.',
        'La compilazione è terminata ma tbc.exe non è stato prodotto. Fai clic su "Apri il log" per i dettagli.'),
    'Something unexpected went wrong: {error}\nClick "Open log" for details.': (
        'Etwas Unerwartetes ist schiefgelaufen: {error}\nKlicke auf "Log öffnen" für Details.',
        "Une erreur inattendue s'est produite : {error}\nCliquez sur « Ouvrir le journal » pour les détails.",
        'Algo inesperado salió mal: {error}\nHaz clic en "Abrir registro" para ver los detalles.',
        'Si è verificato un errore imprevisto: {error}\nFai clic su "Apri il log" per i dettagli.'),
    'Launcher language': (
        'Launcher-Sprache',
        'Langue du lanceur',
        'Idioma del lanzador',
        'Lingua del launcher'),
    'Same as game': (
        'Wie das Spiel',
        'Comme le jeu',
        'Igual que el juego',
        'Come il gioco'),
    'Translated by AI, not yet checked by native speakers.': (
        'Von KI übersetzt, noch nicht von Muttersprachlern geprüft.',
        'Traduit par IA, pas encore vérifié par des locuteurs natifs.',
        'Traducido por IA, aún no revisado por hablantes nativos.',
        "Tradotto dall'IA, non ancora verificato da madrelingua."),
    'Game language': (
        'Spielsprache',
        'Langue du jeu',
        'Idioma del juego',
        'Lingua del gioco'),
    'Aim assist': (
        'Zielhilfe',
        'Aide à la visée',
        'Asistencia de apuntado',
        'Mira assistita'),
    "Smoothing: how much of the game's camera easing stays with mouse look (lower is more responsive). Aiming sensitivity applies over the shoulder and when shooting from cover. Aim assist: the game's sticky aim, made for a controller; off by default with keyboard and mouse (for a controller used alongside too).": (
        'Glättung: wie viel der Kameraverzögerung des Spiels bei Maussteuerung bleibt (weniger reagiert direkter). Die Zielempfindlichkeit gilt beim Zielen über die Schulter und beim Schießen aus der Deckung. Zielhilfe: das klebrige Zielen des Spiels, für Controller gemacht; mit Tastatur und Maus standardmäßig aus (auch für einen zusätzlich genutzten Controller).',
        "Lissage : la part de l'amortissement de caméra du jeu conservée avec la souris (moins = plus réactif). La sensibilité de visée s'applique en visée par-dessus l'épaule et en tirant depuis un abri. Aide à la visée : la visée collante du jeu, conçue pour une manette ; désactivée par défaut avec clavier et souris (y compris pour une manette utilisée en même temps).",
        'Suavizado: cuánto del suavizado de cámara del juego se mantiene con el ratón (menos es más directo). La sensibilidad al apuntar se aplica al apuntar sobre el hombro y al disparar desde cobertura. Asistencia de apuntado: el apuntado pegajoso del juego, pensado para mando; desactivada por defecto con teclado y ratón (también para un mando usado a la vez).',
        "Smussamento: quanta parte dell'ammorbidimento della telecamera del gioco resta con il mouse (meno è più reattivo). La sensibilità di mira vale mirando sopra la spalla e sparando dalla copertura. Mira assistita: la mira 'appiccicosa' del gioco, pensata per il controller; disattivata di default con tastiera e mouse (anche per un controller usato insieme)."),
    "Above 60 is experimental: some scripted scenes can stall. For smoother motion, keep 60 and turn on your graphics driver's frame generation (NVIDIA Smooth Motion, AMD Fluid Motion Frames); see the README.": (
        'Über 60 ist experimentell: Manche geskripteten Szenen können hängen bleiben. Für flüssigere Bewegung bleib bei 60 und schalte die Frame-Generierung deines Grafiktreibers ein (NVIDIA Smooth Motion, AMD Fluid Motion Frames); siehe README.',
        "Au-delà de 60, c'est expérimental : certaines scènes scriptées peuvent se bloquer. Pour un mouvement plus fluide, restez à 60 et activez la génération d'images de votre pilote graphique (NVIDIA Smooth Motion, AMD Fluid Motion Frames) ; voir le README.",
        'Por encima de 60 es experimental: algunas escenas programadas pueden atascarse. Para un movimiento más fluido, deja 60 y activa la generación de fotogramas de tu controlador gráfico (NVIDIA Smooth Motion, AMD Fluid Motion Frames); consulta el README.',
        'Oltre 60 è sperimentale: alcune scene scriptate possono bloccarsi. Per un movimento più fluido, resta a 60 e attiva la generazione di fotogrammi del driver grafico (NVIDIA Smooth Motion, AMD Fluid Motion Frames); vedi il README.'),
    'config unchanged': (
        'Konfiguration unverändert',
        'configuration inchangée',
        'configuración sin cambios',
        'configurazione invariata'),
    'Takedown (when the adrenaline meter has a tier filled)': (
        'Takedown (wenn eine Stufe der Adrenalinanzeige gefüllt ist)',
        "Neutralisation (quand un niveau de la jauge d'adrénaline est rempli)",
        'Derribo (cuando un nivel del medidor de adrenalina está lleno)',
        "Atterramento (quando un livello dell'indicatore di adrenalina è pieno)"),
    "The installer reads your ISO and builds the game on this PC. If this PC doesn't have Microsoft's C++ build tools yet, it downloads and installs them first (Visual Studio Build Tools, several GB; Windows asks for administrator permission), so the first install can take a while.": (
        "Der Installer liest deine ISO und erstellt das Spiel auf diesem PC. Fehlen auf diesem PC noch Microsofts C++-Build-Tools, lädt er sie zuerst herunter und installiert sie (Visual Studio Build Tools, mehrere GB; Windows fragt nach Administratorrechten), daher kann die erste Installation eine Weile dauern.",
        "L'installateur lit votre ISO et compile le jeu sur ce PC. Si ce PC n'a pas encore les outils de compilation C++ de Microsoft, il les télécharge et les installe d'abord (Visual Studio Build Tools, plusieurs Go ; Windows demande l'autorisation d'administrateur), la première installation peut donc prendre un moment.",
        "El instalador lee tu ISO y compila el juego en este PC. Si este PC aún no tiene las herramientas de compilación de C++ de Microsoft, primero las descarga e instala (Visual Studio Build Tools, varios GB; Windows pide permiso de administrador), así que la primera instalación puede tardar un rato.",
        "L'installer legge la tua ISO e compila il gioco su questo PC. Se questo PC non ha ancora gli strumenti di compilazione C++ di Microsoft, prima li scarica e li installa (Visual Studio Build Tools, diversi GB; Windows chiede l'autorizzazione di amministratore), quindi la prima installazione può richiedere un po' di tempo."),
    'CMake wasn\'t found. Open the Visual Studio Installer, click Modify on your Visual Studio, tick "C++ CMake tools for Windows" and install, then try again.': (
        'CMake wurde nicht gefunden. Öffne den Visual Studio Installer, klicke bei deinem Visual Studio auf "Ändern", setze den Haken bei "C++-CMake-Tools für Windows", installiere und versuche es dann erneut.',
        'CMake est introuvable. Ouvrez Visual Studio Installer, cliquez sur Modifier pour votre Visual Studio, cochez « Outils CMake C++ pour Windows », installez, puis réessayez.',
        'No se encontró CMake. Abre el Instalador de Visual Studio, haz clic en Modificar en tu Visual Studio, marca "Herramientas de CMake de C++ para Windows", instala y vuelve a intentarlo.',
        'CMake non è stato trovato. Apri il Visual Studio Installer, fai clic su Modifica per il tuo Visual Studio, seleziona "Strumenti CMake C++ per Windows", installa e riprova.'),
    'Texture filtering': (
        'Texturfilterung',
        'Filtrage des textures',
        'Filtrado de texturas',
        'Filtro texture'),
    "Game's own": (
        'Wie im Spiel',
        'Celui du jeu',
        'El del juego',
        'Quello del gioco'),
    'Anisotropic 4x': (
        'Anisotrop 4x',
        'Anisotrope 4x',
        'Anisotrópico 4x',
        'Anisotropico 4x'),
    'Anisotropic 8x': (
        'Anisotrop 8x',
        'Anisotrope 8x',
        'Anisotrópico 8x',
        'Anisotropico 8x'),
    'Anisotropic 16x': (
        'Anisotrop 16x',
        'Anisotrope 16x',
        'Anisotrópico 16x',
        'Anisotropico 16x'),
    "Texture filtering is for the native renderer: it keeps floors, roads and walls sharp at an angle. The HUD and text keep the game's own filtering.": (
        'Die Texturfilterung gilt für den nativen Renderer: Sie hält Böden, Straßen und Wände auch im schrägen Blickwinkel scharf. HUD und Text behalten die Filterung des Spiels.',
        "Le filtrage des textures s'applique au moteur de rendu natif : il garde les sols, les routes et les murs nets vus de biais. Le HUD et le texte gardent le filtrage du jeu.",
        'El filtrado de texturas es para el renderizador nativo: mantiene nítidos los suelos, las carreteras y las paredes vistos en ángulo. El HUD y el texto conservan el filtrado del juego.',
        "Il filtro texture vale per il renderer nativo: mantiene nitidi pavimenti, strade e muri visti di sbieco. L'HUD e il testo mantengono il filtro del gioco."),
    'Adding the missing C++ parts to your Visual Studio (this can take 10-30 minutes)...': (
        'Die fehlenden C++-Teile werden zu deinem Visual Studio hinzugefügt (das kann 10–30 Minuten dauern)...',
        'Ajout des éléments C++ manquants à votre Visual Studio (cela peut prendre 10 à 30 minutes)...',
        'Añadiendo los componentes de C++ que faltan a tu Visual Studio (puede tardar entre 10 y 30 minutos)...',
        'Aggiunta delle parti C++ mancanti al tuo Visual Studio (può richiedere 10-30 minuti)...'),
    # Ported from the Bourne launcher (0.3.8): eatlead.toml settings, detailed logs, install from a game folder.
    'Detailed logs': (
        'Ausführliche Logs',
        'Journaux détaillés',
        'Registros detallados',
        'Log dettagliati'),
    "The renderer's status lines every 10 seconds instead of every minute. Turn on when a developer asks for logs. Each start begins a new log; the one before is kept as game.previous.log.": (
        'Die Statuszeilen des Renderers alle 10 Sekunden statt jede Minute. Einschalten, wenn ein Entwickler um Logs bittet. Jeder Start beginnt ein neues Log; das vorherige bleibt als game.previous.log erhalten.',
        "Les lignes d'état du moteur de rendu toutes les 10 secondes au lieu de chaque minute. À activer quand un développeur demande des journaux. Chaque lancement commence un nouveau journal ; le précédent est conservé sous game.previous.log.",
        'Las líneas de estado del renderizador cada 10 segundos en lugar de cada minuto. Actívalo cuando un desarrollador pida registros. Cada inicio empieza un registro nuevo; el anterior se guarda como game.previous.log.',
        'Le righe di stato del renderer ogni 10 secondi invece che ogni minuto. Attivalo quando uno sviluppatore chiede i log. Ogni avvio inizia un nuovo log; quello precedente resta come game.previous.log.'),
    "Couldn't copy {file} from the game folder.": (
        '{file} konnte nicht aus dem Spielordner kopiert werden.',
        'Impossible de copier {file} depuis le dossier du jeu.',
        'No se pudo copiar {file} desde la carpeta del juego.',
        'Impossibile copiare {file} dalla cartella del gioco.'),
    "The chosen game folder is the install's own game folder, and it's incomplete. Choose your disc image or another copy of the game.": (
        'Der gewählte Spielordner ist der Spielordner dieser Installation, und er ist unvollständig. Wähle dein Disc-Abbild oder eine andere Kopie des Spiels.',
        'Le dossier choisi est le dossier du jeu de cette installation, et il est incomplet. Choisissez votre image disque ou une autre copie du jeu.',
        'La carpeta elegida es la carpeta del juego de esta instalación y está incompleta. Elige tu imagen de disco u otra copia del juego.',
        "La cartella scelta è la cartella di gioco di questa installazione ed è incompleta. Scegli l'immagine disco o un'altra copia del gioco."),
    'Copying game files...': (
        'Kopiere Spieldateien...',
        'Copie des fichiers du jeu...',
        'Copiando los archivos del juego...',
        'Copia dei file di gioco...'),
    'Copying game files... {percent}%': (
        'Kopiere Spieldateien... {percent} %',
        'Copie des fichiers du jeu... {percent} %',
        'Copiando los archivos del juego... {percent} %',
        'Copia dei file di gioco... {percent}%'),
    '1  Choose your game disc image (or an extracted game folder)': (
        '1  Wähle dein Disc-Abbild des Spiels (oder einen entpackten Spielordner)',
        "1  Choisissez l'image disque du jeu (ou un dossier du jeu déjà extrait)",
        '1  Elige la imagen de disco del juego (o una carpeta del juego ya extraída)',
        "1  Scegli l'immagine disco del gioco (o una cartella del gioco già estratta)"),
    'Folder...': (
        'Ordner...',
        'Dossier...',
        'Carpeta...',
        'Cartella...'),
    'Choose your ISO (or game folder), then click Install.': (
        'Wähle deine ISO (oder deinen Spielordner) und klicke dann auf Installieren.',
        'Choisissez votre ISO (ou le dossier du jeu), puis cliquez sur Installer.',
        'Elige tu ISO (o la carpeta del juego) y luego haz clic en Instalar.',
        'Scegli la tua ISO (o la cartella del gioco), poi fai clic su Installa.'),
    'Choose the folder you extracted the game into (it has default.xex)': (
        'Wähle den Ordner, in den du das Spiel entpackt hast (er enthält default.xex)',
        'Choisissez le dossier dans lequel vous avez extrait le jeu (il contient default.xex)',
        'Elige la carpeta en la que extrajiste el juego (contiene default.xex)',
        'Scegli la cartella in cui hai estratto il gioco (contiene default.xex)'),
    "Choose your game's .iso file (or extracted game folder) first.": (
        'Wähle zuerst die .iso-Datei deines Spiels (oder den entpackten Spielordner).',
        "Choisissez d'abord le fichier .iso de votre jeu (ou le dossier du jeu extrait).",
        'Elige primero el archivo .iso de tu juego (o la carpeta del juego extraída).',
        'Scegli prima il file .iso del gioco (o la cartella del gioco estratta).'),
    "Couldn't write the game's settings file, eatlead.toml ({error}). Is the game already running?": (
        'Die Einstellungsdatei des Spiels, eatlead.toml, konnte nicht geschrieben werden ({error}). Läuft das Spiel bereits?',
        "Impossible d'écrire le fichier de réglages du jeu, eatlead.toml ({error}). Le jeu est-il déjà lancé ?",
        'No se pudo escribir el archivo de ajustes del juego, eatlead.toml ({error}). ¿Ya está abierto el juego?',
        'Impossibile scrivere il file delle impostazioni del gioco, eatlead.toml ({error}). Il gioco è già in esecuzione?'),
    'From eatlead.toml: {names}': (
        'Aus eatlead.toml: {names}',
        'Depuis eatlead.toml : {names}',
        'De eatlead.toml: {names}',
        'Da eatlead.toml: {names}'),
    "eatlead.exe isn't the game this install built: it's {found}, the install is {expected}. It may have been copied from another install. Reinstall to rebuild it.": (
        'eatlead.exe ist nicht das Spiel, das diese Installation erstellt hat: Es ist {found}, die Installation ist {expected}. Es wurde vielleicht aus einer anderen Installation kopiert. Installiere neu, um es neu zu erstellen.',
        "eatlead.exe n'est pas le jeu compilé par cette installation : c'est {found}, l'installation est {expected}. Il a peut-être été copié depuis une autre installation. Réinstallez pour le recompiler.",
        'eatlead.exe no es el juego que compiló esta instalación: es {found} y la instalación es {expected}. Puede que se haya copiado de otra instalación. Reinstala para volver a compilarlo.',
        "eatlead.exe non è il gioco compilato da questa installazione: è {found}, l'installazione è {expected}. Potrebbe essere stato copiato da un'altra installazione. Reinstalla per ricompilarlo."),
    'an older build': (
        'ein älterer Build',
        'une version plus ancienne',
        'una versión anterior',
        'una versione precedente'),
    "Use the launcher's settings": (
        'Einstellungen des Launchers verwenden',
        'Utiliser les réglages du lanceur',
        'Usar los ajustes del lanzador',
        'Usa le impostazioni del launcher'),
    "Set in eatlead.toml, which the game uses: {values}. Click this setting to use the launcher's value again.": (
        'In eatlead.toml gesetzt, das Spiel verwendet: {values}. Klicke auf diese Einstellung, um wieder den Wert des Launchers zu verwenden.',
        'Défini dans eatlead.toml, que le jeu utilise : {values}. Cliquez sur ce réglage pour utiliser à nouveau la valeur du lanceur.',
        'Definido en eatlead.toml, que es lo que usa el juego: {values}. Haz clic en este ajuste para volver a usar el valor del lanzador.',
        'Impostato in eatlead.toml, che il gioco usa: {values}. Fai clic su questa impostazione per usare di nuovo il valore del launcher.'),
    "eatlead.exe isn't the game this install built, so settings and fixes may not match.\n\nPlay anyway? (Reinstall now to rebuild it.)": (
        'eatlead.exe ist nicht das Spiel, das diese Installation erstellt hat, daher passen Einstellungen und Korrekturen eventuell nicht.\n\nTrotzdem spielen? (Jetzt neu installieren, um es neu zu erstellen.)',
        "eatlead.exe n'est pas le jeu compilé par cette installation, les réglages et correctifs peuvent donc ne pas correspondre.\n\nJouer quand même ? (Réinstallez maintenant pour le recompiler.)",
        'eatlead.exe no es el juego que compiló esta instalación, así que los ajustes y correcciones pueden no coincidir.\n\n¿Jugar de todos modos? (Reinstala ahora para volver a compilarlo.)',
        'eatlead.exe non è il gioco compilato da questa installazione, quindi impostazioni e correzioni potrebbero non corrispondere.\n\nGiocare comunque? (Reinstalla ora per ricompilarlo.)'),
    'This location is inside another install or build folder:\n{outer}\n\nThe game would be built in a folder deep inside it, easy to mix up with the one already there. Install into a new, empty folder instead, for example {folder}.\n\nInstall here anyway?': (
        'Dieser Ort liegt in einem anderen Installations- oder Build-Ordner:\n{outer}\n\nDas Spiel würde in einem Ordner tief darin erstellt und leicht mit dem schon vorhandenen verwechselt. Installiere stattdessen in einen neuen, leeren Ordner, zum Beispiel {folder}.\n\nTrotzdem hier installieren?',
        "Cet emplacement se trouve dans un autre dossier d'installation ou de compilation :\n{outer}\n\nLe jeu serait compilé dans un dossier très profond à l'intérieur, facile à confondre avec celui déjà présent. Installez plutôt dans un nouveau dossier vide, par exemple {folder}.\n\nInstaller ici quand même ?",
        'Esta ubicación está dentro de otra carpeta de instalación o de compilación:\n{outer}\n\nEl juego se compilaría en una carpeta muy dentro de ella, fácil de confundir con la que ya hay. Instala en una carpeta nueva y vacía, por ejemplo {folder}.\n\n¿Instalar aquí de todos modos?',
        "Questa posizione è dentro un'altra cartella di installazione o di compilazione:\n{outer}\n\nIl gioco verrebbe compilato in una cartella molto annidata al suo interno, facile da confondere con quella già presente. Installa invece in una cartella nuova e vuota, ad esempio {folder}.\n\nInstallare qui comunque?"),
    "This location's path is long ({length} characters). The build makes folders deep inside it, and paths that long can make it fail. A shorter location is safer, for example {folder}.\n\nInstall here anyway?": (
        'Der Pfad dieses Orts ist lang ({length} Zeichen). Der Build legt tief darin Ordner an, und so lange Pfade können ihn scheitern lassen. Ein kürzerer Ort ist sicherer, zum Beispiel {folder}.\n\nTrotzdem hier installieren?',
        "Le chemin de cet emplacement est long ({length} caractères). La compilation crée des dossiers très profonds à l'intérieur, et des chemins aussi longs peuvent la faire échouer. Un emplacement plus court est plus sûr, par exemple {folder}.\n\nInstaller ici quand même ?",
        'La ruta de esta ubicación es larga ({length} caracteres). La compilación crea carpetas muy dentro de ella, y rutas tan largas pueden hacer que falle. Una ubicación más corta es más segura, por ejemplo {folder}.\n\n¿Instalar aquí de todos modos?',
        'Il percorso di questa posizione è lungo ({length} caratteri). La compilazione crea cartelle molto annidate al suo interno e percorsi così lunghi possono farla fallire. Una posizione più corta è più sicura, ad esempio {folder}.\n\nInstallare qui comunque?'),
    'Game settings file (eatlead.toml)': (
        'Einstellungsdatei des Spiels (eatlead.toml)',
        'Fichier de réglages du jeu (eatlead.toml)',
        'Archivo de ajustes del juego (eatlead.toml)',
        'File delle impostazioni del gioco (eatlead.toml)'),
    "A setting changed in eatlead.toml or in the game's debug menu is kept until you change it here; the setting shows a note while it is. This puts all of the launcher's settings back into it at the next Play.": (
        'Eine in eatlead.toml oder im Debug-Menü des Spiels geänderte Einstellung bleibt erhalten, bis du sie hier änderst; solange zeigt die Einstellung einen Hinweis. Dies schreibt beim nächsten Spielen wieder alle Einstellungen des Launchers hinein.',
        "Un réglage modifié dans eatlead.toml ou dans le menu de débogage du jeu est conservé jusqu'à ce que vous le changiez ici ; le réglage affiche alors une note. Ceci y remet tous les réglages du lanceur au prochain lancement.",
        'Un ajuste cambiado en eatlead.toml o en el menú de depuración del juego se mantiene hasta que lo cambies aquí; mientras tanto, el ajuste muestra una nota. Esto vuelve a poner todos los ajustes del lanzador en él la próxima vez que juegues.',
        "Un'impostazione modificata in eatlead.toml o nel menu di debug del gioco resta finché non la cambi qui; nel frattempo l'impostazione mostra una nota. Questo vi rimette tutte le impostazioni del launcher alla prossima partita."),
    "At the next Play, all of the launcher's settings go into eatlead.toml, replacing settings changed there or in the game's debug menu.": (
        'Beim nächsten Spielen kommen alle Einstellungen des Launchers in eatlead.toml und ersetzen dort oder im Debug-Menü des Spiels geänderte Einstellungen.',
        'Au prochain lancement, tous les réglages du lanceur iront dans eatlead.toml, remplaçant ceux modifiés là ou dans le menu de débogage du jeu.',
        'La próxima vez que juegues, todos los ajustes del lanzador irán a eatlead.toml y sustituirán los cambiados allí o en el menú de depuración del juego.',
        'Alla prossima partita tutte le impostazioni del launcher andranno in eatlead.toml, sostituendo quelle modificate lì o nel menu di debug del gioco.'),
    "{count} at the game's defaults (left out of eatlead.toml).": (
        '{count} auf den Standardwerten des Spiels (nicht in eatlead.toml).',
        '{count} aux valeurs par défaut du jeu (absents de eatlead.toml).',
        '{count} con los valores predeterminados del juego (no están en eatlead.toml).',
        '{count} ai valori predefiniti del gioco (assenti da eatlead.toml).'),
    'This folder has no default.xex. Choose the folder you extracted the game disc into (it has default.xex and Games), or your .iso file.': (
        'Dieser Ordner enthält keine default.xex. Wähle den Ordner, in den du die Spiel-Disc entpackt hast (er enthält default.xex und Games), oder deine .iso-Datei.',
        'Ce dossier ne contient pas de default.xex. Choisissez le dossier dans lequel vous avez extrait le disque du jeu (il contient default.xex et Games), ou votre fichier .iso.',
        'Esta carpeta no tiene default.xex. Elige la carpeta en la que extrajiste el disco del juego (contiene default.xex y Games) o tu archivo .iso.',
        'Questa cartella non contiene default.xex. Scegli la cartella in cui hai estratto il disco del gioco (contiene default.xex e Games) o il tuo file .iso.'),
    # Render threads (from the 007 port, 30 Nov).
    'Audio': (
        'Audio',
        'Audio',
        'Audio',
        'Audio'),
    'Audio buffer': (
        'Audiopuffer',
        'Tampon audio',
        'Búfer de audio',
        'Buffer audio'),
    'Normal': (
        'Normal',
        'Normal',
        'Normal',
        'Normale'),
    'Large': (
        'Groß',
        'Grand',
        'Grande',
        'Grande'),
    'Largest': (
        'Sehr groß',
        'Très grand',
        'Muy grande',
        'Molto grande'),
    'Raise if the sound crackles or cuts out: the game gets more time to prepare its sound. Each step adds a little delay (Normal about 40 ms, Large 85 ms, Largest 170 ms).': (
        'Erhöhen, wenn der Ton knackt oder aussetzt: Das Spiel hat dann mehr Zeit, seinen Ton vorzubereiten. Jede Stufe verzögert den Ton etwas (Normal etwa 40 ms, Groß 85 ms, Sehr groß 170 ms).',
        "À augmenter si le son grésille ou se coupe : le jeu a plus de temps pour préparer son son. Chaque cran ajoute un léger retard (Normal environ 40 ms, Grand 85 ms, Très grand 170 ms).",
        'Súbelo si el sonido chisporrotea o se corta: el juego tiene más tiempo para preparar su sonido. Cada paso añade un pequeño retraso (Normal unos 40 ms, Grande 85 ms, Muy grande 170 ms).',
        "Aumentalo se l'audio gracchia o si interrompe: il gioco ha più tempo per preparare l'audio. Ogni livello aggiunge un leggero ritardo (Normale circa 40 ms, Grande 85 ms, Molto grande 170 ms)."),
    'Render threads': (
        'Render-Threads',
        'Threads de rendu',
        'Hilos de renderizado',
        'Thread di rendering'),
    '2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures on a third thread, for fewer hitches when areas load. Auto picks {n} on this PC. Go back to 1 if the picture flickers or objects go missing.': (
        '2 zeichnet die Befehle in einem zweiten Thread auf: schneller in vollen Szenen. 3 kopiert zusätzlich Texturen in einem dritten Thread, für weniger Ruckler beim Laden von Bereichen. Auto wählt auf diesem PC {n}. Zurück auf 1, wenn das Bild flackert oder Objekte fehlen.',
        "2 enregistre le rendu sur un deuxième thread : plus rapide dans les scènes chargées. 3 copie aussi les textures sur un troisième thread, pour moins d'à-coups au chargement des zones. Auto choisit {n} sur ce PC. Revenez à 1 si l'image scintille ou si des objets disparaissent.",
        '2 graba el dibujado en un segundo hilo: más rápido en escenas cargadas. 3 también copia las texturas en un tercer hilo, para menos tirones al cargar zonas. Automático elige {n} en este PC. Vuelve a 1 si la imagen parpadea o faltan objetos.',
        "2 registra il disegno su un secondo thread: più veloce nelle scene affollate. 3 copia anche le texture su un terzo thread, per meno scatti quando si caricano le zone. Automatico sceglie {n} su questo PC. Torna a 1 se l'immagine sfarfalla o mancano oggetti."),
    # Linux installer (1 Dec, 0.2.0): from the Bourne port's translations.
    'Looking for Podman or Docker (the build runs in a container)...': (
        'Suche nach Podman oder Docker (der Build läuft in einem Container)...',
        'Recherche de Podman ou Docker (la compilation se fait dans un conteneur)...',
        'Buscando Podman o Docker (la compilación se hace en un contenedor)...',
        'Ricerca di Podman o Docker (la compilazione avviene in un container)...'),
    'Downloading the build container (about 2 GB, first install only)...': (
        'Build-Container wird heruntergeladen (etwa 2 GB, nur bei der ersten Installation)...',
        'Téléchargement du conteneur de compilation (environ 2 Go, première installation seulement)...',
        'Descargando el contenedor de compilación (unos 2 GB, solo la primera instalación)...',
        'Download del container di compilazione (circa 2 GB, solo alla prima installazione)...'),
    'Podman wasn\'t found. SteamOS 3.5 and newer include it: update SteamOS (Settings, System), then run the installer again.': (
        'Podman wurde nicht gefunden. SteamOS 3.5 und neuer enthalten es: Aktualisiere SteamOS (Einstellungen, System) und starte den Installer dann erneut.',
        'Podman est introuvable. SteamOS 3.5 et plus récent l\'incluent : mettez SteamOS à jour (Paramètres, Système), puis relancez l\'installateur.',
        'No se encontró Podman. SteamOS 3.5 y posteriores lo incluyen: actualiza SteamOS (Ajustes, Sistema) y vuelve a ejecutar el instalador.',
        'Podman non trovato. SteamOS 3.5 e successivi lo includono: aggiorna SteamOS (Impostazioni, Sistema), poi riavvia il programma di installazione.'),
    'The game is built in a container, and neither Podman nor Docker was found.\nInstall Podman with your package manager{command}, then run the installer again.': (
        'Das Spiel wird in einem Container gebaut, aber weder Podman noch Docker wurde gefunden.\nInstalliere Podman mit deinem Paketmanager{command} und starte den Installer dann erneut.',
        'Le jeu est compilé dans un conteneur, et ni Podman ni Docker n\'a été trouvé.\nInstallez Podman avec votre gestionnaire de paquets{command}, puis relancez l\'installateur.',
        'El juego se compila en un contenedor y no se encontró ni Podman ni Docker.\nInstala Podman con tu gestor de paquetes{command} y vuelve a ejecutar el instalador.',
        'Il gioco viene compilato in un container, ma non sono stati trovati né Podman né Docker.\nInstalla Podman con il tuo gestore di pacchetti{command}, poi riavvia il programma di installazione.'),
    'The installer reads your ISO and builds the game on this PC, inside a container (Podman or Docker), so nothing else needs installing. The first install downloads the build container (about 2 GB) and can take a while. The Linux version is an experimental beta.': (
        'Der Installer liest deine ISO und baut das Spiel auf diesem PC in einem Container (Podman oder Docker), sodass sonst nichts installiert werden muss. Die erste Installation lädt den Build-Container herunter (etwa 2 GB) und kann eine Weile dauern. Die Linux-Version ist eine experimentelle Beta.',
        'L\'installateur lit votre ISO et compile le jeu sur ce PC, dans un conteneur (Podman ou Docker) : rien d\'autre à installer. La première installation télécharge le conteneur de compilation (environ 2 Go) et peut prendre un moment. La version Linux est une bêta expérimentale.',
        'El instalador lee tu ISO y compila el juego en este PC, dentro de un contenedor (Podman o Docker), así que no hace falta instalar nada más. La primera instalación descarga el contenedor de compilación (unos 2 GB) y puede tardar un rato. La versión para Linux es una beta experimental.',
        'Il programma di installazione legge la tua ISO e compila il gioco su questo PC, dentro un container (Podman o Docker), quindi non serve installare altro. La prima installazione scarica il container di compilazione (circa 2 GB) e può richiedere un po\' di tempo. La versione Linux è una beta sperimentale.'),
    'Field of view': (
        'Sichtfeld',
        'Champ de vision',
        'Campo de visión',
        'Campo visivo'),
    'How much of the world the camera shows around Matt. Aiming still zooms in by the same amount.': (
        'Wie viel von der Welt die Kamera um Matt herum zeigt. Beim Zielen wird weiterhin gleich stark herangezoomt.',
        'La part du monde que la caméra montre autour de Matt. La visée zoome toujours d\'autant.',
        'Cuánto del mundo muestra la cámara alrededor de Matt. Al apuntar se sigue acercando lo mismo.',
        'Quanto del mondo la telecamera mostra intorno a Matt. Mirando si ingrandisce ancora della stessa misura.'),
    'Aiming zoom': (
        'Zoom beim Zielen',
        'Zoom en visant',
        'Zoom al apuntar',
        'Zoom in mira'),
    'Half': (
        'Halb',
        'Moitié',
        'Mitad',
        'Metà'),
    'Stronger': (
        'Stärker',
        'Plus fort',
        'Más fuerte',
        'Più forte'),
    'How far the view zooms in when you aim. Off: no zoom. Zooms the game makes in cutscenes may follow it too.': (
        'Wie weit die Ansicht beim Zielen heranzoomt. Aus: kein Zoom. Zooms des Spiels in Zwischensequenzen können sich ebenfalls danach richten.',
        'À quel point la vue zoome quand vous visez. Désactivé : pas de zoom. Les zooms du jeu dans les cinématiques peuvent aussi en tenir compte.',
        'Cuánto se acerca la vista al apuntar. Desactivado: sin zoom. Los zooms del juego en las cinemáticas también pueden seguirlo.',
        'Quanto la visuale si avvicina quando prendi la mira. Disattivato: nessuno zoom. Anche gli zoom del gioco nelle scene d\'intermezzo possono seguirlo.'),
    # The WWOF launcher's layout (12 Dec): its translations of the group headings and header texts.
    'Controller': (
        'Controller',
        'Manette',
        'Mando',
        'Controller'),
    'Game started.': (
        'Spiel gestartet.',
        'Jeu lancé.',
        'Juego iniciado.',
        'Gioco avviato.'),
    'Input': (
        'Eingabe',
        'Entrée',
        'Entrada',
        'Input'),
    'Output': (
        'Ausgabe',
        'Sortie',
        'Salida',
        'Uscita'),
    'Overlays': (
        'Einblendungen',
        'Affichages',
        'Superposiciones',
        'Sovrimpressioni'),
    'Performance': (
        'Leistung',
        'Performances',
        'Rendimiento',
        'Prestazioni'),
    'Picture': (
        'Bild',
        'Image',
        'Imagen',
        'Immagine'),
    'Point to a setting to see what it does.': (
        'Zeige auf eine Einstellung, um zu sehen, was sie bewirkt.',
        "Pointez un réglage pour voir ce qu'il fait.",
        'Señala un ajuste para ver qué hace.',
        "Punta un'impostazione per vedere cosa fa."),
    'Update available': (
        'Update verfügbar',
        'Mise à jour disponible',
        'Actualización disponible',
        'Aggiornamento disponibile'),
    'Updates': (
        'Updates',
        'Mises à jour',
        'Actualizaciones',
        'Aggiornamenti'),
    'Version {version} is out: "Download and update" on the Game files tab.': (
        'Version {version} ist da: „Herunterladen und aktualisieren“ im Tab Spieldateien.',
        "La version {version} est sortie : « Télécharger et mettre à jour » dans l'onglet Fichiers du jeu.",
        'Ya está la versión {version}: «Descargar y actualizar» en la pestaña Archivos del juego.',
        'È uscita la versione {version}: «Scarica e aggiorna» nella scheda File di gioco.'),
    'Window': (
        'Fenster',
        'Fenêtre',
        'Ventana',
        'Finestra'),
    '{version} available (you have {current})': (
        '{version} verfügbar (du hast {current})',
        '{version} disponible (vous avez la {current})',
        '{version} disponible (tienes la {current})',
        '{version} disponibile (hai la {current})'),
    # From the WWOF launcher (12 Dec): Game setup, display mode, screen, upscaling, graphics card, audio options.
    'Game setup': (
        'Spiel-Setup',
        'Installation du jeu',
        'Configurar juego',
        'Configura gioco'),
    'Borderless': (
        'Randlos',
        'Sans bordure',
        'Sin bordes',
        'Senza bordi'),
    'Windowed': (
        'Fenster',
        'Fenêtré',
        'Ventana',
        'Finestra'),
    'Stereo': (
        'Stereo',
        'Stéréo',
        'Estéreo',
        'Stereo'),
    'Headphones': (
        'Kopfhörer',
        'Casque',
        'Auriculares',
        'Cuffie'),
    'Bilinear': (
        'Bilinear',
        'Bilinéaire',
        'Bilineal',
        'Bilineare'),
    'FSR 1 upscaling and CAS sharpening.': (
        'FSR-1-Hochskalierung und CAS-Schärfung.',
        "Mise à l'échelle FSR 1 et netteté CAS.",
        'Escalado FSR 1 y nitidez CAS.',
        'Upscaling FSR 1 e nitidezza CAS.'),
    "2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures on a third thread, for fewer hitches when areas load. 4 also copies the game's changing data on a fourth. Auto picks {n} on this PC. Go back to 1 if the picture flickers or objects go missing.": (
        '2 zeichnet die Befehle in einem zweiten Thread auf: schneller in vollen Szenen. 3 kopiert zusätzlich Texturen in einem dritten Thread, für weniger Ruckler beim Laden von Bereichen. 4 kopiert außerdem die sich ändernden Daten des Spiels in einem vierten. Auto wählt auf diesem PC {n}. Zurück auf 1, wenn das Bild flackert oder Objekte fehlen.',
        "2 enregistre le rendu sur un deuxième thread : plus rapide dans les scènes chargées. 3 copie aussi les textures sur un troisième thread, pour moins d'à-coups au chargement des zones. 4 copie en plus les données changeantes du jeu sur un quatrième. Auto choisit {n} sur ce PC. Revenez à 1 si l'image scintille ou si des objets disparaissent.",
        '2 graba el dibujado en un segundo hilo: más rápido en escenas cargadas. 3 también copia las texturas en un tercer hilo, para menos tirones al cargar zonas. 4 copia además los datos cambiantes del juego en un cuarto. Automático elige {n} en este PC. Vuelve a 1 si la imagen parpadea o faltan objetos.',
        "2 registra il disegno su un secondo thread: più veloce nelle scene affollate. 3 copia anche le texture su un terzo thread, per meno scatti quando si caricano le zone. 4 copia inoltre i dati che cambiano del gioco su un quarto. Automatico sceglie {n} su questo PC. Torna a 1 se l'immagine sfarfalla o mancano oggetti."),
    'Auto follows Windows: 5.1 when your sound device is set up for surround, otherwise stereo. Stereo always mixes down to two speakers. Headphones does the same with the sounds from behind you quieter.': (
        'Auto folgt Windows: 5.1, wenn dein Audiogerät für Surround eingerichtet ist, sonst Stereo. Stereo mischt immer auf zwei Lautsprecher herunter. Kopfhörer macht dasselbe, mit leiseren Geräuschen von hinten.',
        'Auto suit Windows : 5.1 si votre périphérique audio est configuré en surround, sinon stéréo. Stéréo mixe toujours sur deux haut-parleurs. Casque fait de même, avec les sons venant de derrière vous moins forts.',
        'Auto sigue a Windows: 5.1 si tu dispositivo de sonido está configurado para sonido envolvente; si no, estéreo. Estéreo siempre mezcla a dos altavoces. Auriculares hace lo mismo, con los sonidos de detrás más bajos.',
        'Auto segue Windows: 5.1 se il dispositivo audio è configurato per il surround, altrimenti stereo. Stereo mixa sempre su due altoparlanti. Cuffie fa lo stesso, con i suoni alle tue spalle più bassi.'),
    'Auto uses a dedicated graphics card before a built-in one. Pick one if the game starts on the wrong card (laptops with two).': (
        'Auto nimmt eine eigene Grafikkarte vor einer eingebauten. Wähle eine aus, wenn das Spiel auf der falschen Karte startet (Laptops mit zwei).',
        'Auto utilise une carte graphique dédiée avant une carte intégrée. Choisissez-en une si le jeu démarre sur la mauvaise carte (portables à deux cartes).',
        'Auto usa una tarjeta gráfica dedicada antes que una integrada. Elige una si el juego arranca en la tarjeta equivocada (portátiles con dos).',
        'Auto usa una scheda grafica dedicata prima di una integrata. Scegline una se il gioco parte sulla scheda sbagliata (portatili con due).'),
    'Dialogue boost': (
        'Dialoge hervorheben',
        'Dialogues renforcés',
        'Realce de diálogos',
        'Dialoghi in risalto'),
    'Display mode': (
        'Anzeigemodus',
        "Mode d'affichage",
        'Modo de pantalla',
        'Modalità di visualizzazione'),
    "Fullscreen switches your screen to the output resolution: the screen may go black for a moment at the start and on Alt+Tab. Borderless covers the screen and keeps your desktop's resolution: quick to Alt+Tab out of. Windowed plays in a window the size of the output resolution.": (
        'Vollbild stellt deinen Bildschirm auf die Ausgabeauflösung um: Beim Start und bei Alt+Tab kann er kurz schwarz werden. Randlos füllt den Bildschirm und behält die Auflösung deines Desktops: schnell per Alt+Tab verlassen. Fenster spielt in einem Fenster in der Größe der Ausgabeauflösung.',
        "Plein écran passe votre écran à la résolution de sortie : l'écran peut devenir noir un instant au démarrage et avec Alt+Tab. Sans bordure couvre l'écran et garde la résolution du bureau : on en sort vite avec Alt+Tab. Fenêtré joue dans une fenêtre de la taille de la résolution de sortie.",
        'Pantalla completa cambia tu pantalla a la resolución de salida: puede quedarse en negro un momento al empezar y con Alt+Tab. Sin bordes cubre la pantalla y mantiene la resolución del escritorio: se sale rápido con Alt+Tab. Ventana juega en una ventana del tamaño de la resolución de salida.',
        "Schermo intero porta lo schermo alla risoluzione di uscita: può diventare nero per un attimo all'avvio e con Alt+Tab. Senza bordi copre lo schermo e mantiene la risoluzione del desktop: si esce in fretta con Alt+Tab. Finestra gioca in una finestra grande quanto la risoluzione di uscita."),
    'Graphics card': (
        'Grafikkarte',
        'Carte graphique',
        'Tarjeta gráfica',
        'Scheda grafica'),
    'How the picture is scaled to your screen. FSR 1 upscales with sharper edges than bilinear: best with a render resolution below the output (e.g. 1440p on a 4K screen).': (
        'Wie das Bild auf deinen Bildschirm skaliert wird. FSR 1 skaliert mit schärferen Kanten als bilinear: am besten mit einer Renderauflösung unter der Ausgabe (z. B. 1440p auf einem 4K-Bildschirm).',
        "Comment l'image est mise à l'échelle de votre écran. FSR 1 agrandit avec des contours plus nets que le bilinéaire : idéal avec une résolution de rendu inférieure à la sortie (par ex. 1440p sur un écran 4K).",
        'Cómo se escala la imagen a tu pantalla. FSR 1 escala con bordes más nítidos que el bilineal: mejor con una resolución de renderizado inferior a la de salida (p. ej., 1440p en una pantalla 4K).',
        "Come l'immagine viene adattata allo schermo. FSR 1 ingrandisce con bordi più nitidi del bilineare: ideale con una risoluzione di rendering inferiore a quella di uscita (es. 1440p su uno schermo 4K)."),
    'Main': (
        'Hauptbildschirm',
        'Principal',
        'Principal',
        'Principale'),
    'Mix': (
        'Mischung',
        'Mixage',
        'Mezcla',
        'Mix'),
    'Mute in the background': (
        'Im Hintergrund stumm',
        'Muet en arrière-plan',
        'Silenciar en segundo plano',
        'Muto in background'),
    "No sound while you're in another window (Alt+Tab); it comes back when you return to the game.": (
        'Kein Ton, solange du in einem anderen Fenster bist (Alt+Tab); er kommt zurück, sobald du zum Spiel zurückkehrst.',
        'Pas de son quand vous êtes dans une autre fenêtre (Alt+Tab) ; il revient quand vous retournez au jeu.',
        'Sin sonido mientras estás en otra ventana (Alt+Tab); vuelve cuando regresas al juego.',
        "Nessun suono mentre sei in un'altra finestra (Alt+Tab); torna quando rientri nel gioco."),
    'Screen': (
        'Bildschirm',
        'Écran',
        'Pantalla',
        'Schermo'),
    'Screen {n}': (
        'Bildschirm {n}',
        'Écran {n}',
        'Pantalla {n}',
        'Schermo {n}'),
    'Speaker setup': (
        'Lautsprecher',
        'Configuration des haut-parleurs',
        'Configuración de altavoces',
        'Configurazione altoparlanti'),
    'Speech clearer over gunfire and music: voices stay as loud, everything else goes a little quieter.': (
        'Sprache klarer über Schüssen und Musik: Stimmen bleiben gleich laut, alles andere wird etwas leiser.',
        'Paroles plus claires par-dessus les tirs et la musique : les voix gardent leur volume, tout le reste baisse un peu.',
        'Voces más claras sobre los disparos y la música: las voces mantienen su volumen y todo lo demás baja un poco.',
        "Parlato più chiaro sopra spari e musica: le voci restano allo stesso volume, tutto il resto si abbassa un po'."),
    "The screen the game opens on, in Windows' order (Settings > System > Display numbers them).": (
        'Der Bildschirm, auf dem das Spiel startet, in der Reihenfolge von Windows (Einstellungen > System > Bildschirm nummeriert sie).',
        "L'écran sur lequel le jeu s'ouvre, dans l'ordre de Windows (Paramètres > Système > Écran les numérote).",
        'La pantalla en la que se abre el juego, en el orden de Windows (Configuración > Sistema > Pantalla las numera).',
        "Lo schermo su cui si apre il gioco, nell'ordine di Windows (Impostazioni > Sistema > Schermo li numera)."),
    'Upscaling': (
        'Hochskalierung',
        "Mise à l'échelle",
        'Escalado',
        'Upscaling'),
    'Version {version} is out: "Download and update" on the Game setup tab.': (
        'Version {version} ist da: „Herunterladen und aktualisieren“ im Tab Spiel-Setup.',
        "La version {version} est sortie : « Télécharger et mettre à jour » dans l'onglet Installation du jeu.",
        'Ya está la versión {version}: «Descargar y actualizar» en la pestaña Configurar juego.',
        'È uscita la versione {version}: «Scarica e aggiorna» nella scheda Configura gioco.'),
}
