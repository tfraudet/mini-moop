// Textes français : mêmes clés que en.ts (vérifié à la construction du site).

import type { Dict } from './index';

const fr: Dict = {
  meta: {
    title: 'Mini Moop : un Minimoog Model D simulé composant par composant',
    description:
      'Mini Moop est un synthétiseur gratuit pour macOS et Windows (VST® 3, application autonome et AU sur macOS) qui simule le Minimoog Model D au niveau de ses composants électroniques.',
  },
  nav: {
    signal: 'Trajet du son',
    how: 'Fonctionnement',
    listen: 'Écouter',
    download: 'Télécharger',
    github: 'GitHub',
    otherLanguageLabel: 'Read this page in English',
  },
  blockDiagram: {
    title: 'Des oscillateurs à la sortie',
    intro: 'Voici le schéma du trajet du signal dans le Model D. L’audio circule de gauche à droite. Les tensions de commande pilotent les blocs, et chaque potentiomètre ou interrupteur est placé là où il agit.',
    scrollHint: 'Faites défiler horizontalement pour suivre le schéma',
    svgTitle: 'Schéma fonctionnel de Mini Moop',
    svgDescription: 'Les oscillateurs 1 à 3, le bruit et l’entrée externe alimentent le mélangeur, puis le filtre passe-bas commandé en tension, le VCA et l’étage de sortie. Tune, la molette de hauteur, le glide et le clavier règlent la hauteur des oscillateurs. Le mélange de modulation entre l’oscillateur 3 et le bruit, dosé par la molette de modulation, peut moduler les oscillateurs et le filtre. Le gate du clavier déclenche les contours du filtre et du volume.',
    to: 'vers',
    from: 'de',
    blocks: {
      glide: 'portamento',
      keyboard: '1 V/oct · gate',
      noise: 'blanc / rose',
      vcf: 'échelle 24 dB/oct',
      vca: 'amplificateur',
      a440: 'référence',
      mainLamp: 'voyant',
    },
    sheetSubtitle: 'Schéma fonctionnel · une voix',
    legend: {
      audio: 'Audio',
      cv: 'Tension de commande (CV)',
      gate: 'Gate / déclenchement',
      knob: 'Potentiomètre',
      switch: 'Interrupteur',
      sum: 'Somme de tensions',
      selector: 'Sélecteur rotatif',
      lamp: 'Voyant (LED)',
    },
    notes: [
      'OSC. 3 CONTROL désactivé : l’oscillateur 3 ne suit plus le clavier ni la modulation et oscille librement sur une large plage, jusqu’à des vitesses de modulation lentes.',
      'WHITE envoie un bruit blanc au mélangeur et un bruit rose à MOD. MIX. PINK envoie un bruit rose au mélangeur et un bruit rouge à MOD. MIX.',
      'L’interrupteur bleu DECAY agit sur les deux contours. Activé : après le relâchement de la touche, le son s’éteint selon le temps de DECAY. Désactivé : le son s’arrête presque aussitôt.',
      'MOD. AMOUNT (absent de l’original) fixe une position minimale de la molette de modulation.',
      'FEEDBACK (absent de l’original) renvoie la sortie principale vers l’entrée externe, comme le câble de patch classique sur le Model D.',
      'L’interrupteur orange GLIDE active ou coupe le glide. Activé : la hauteur glisse d’une note à l’autre, à la vitesse réglée par le potentiomètre GLIDE. Désactivé : la hauteur passe directement à la nouvelle note.',
      'L’interrupteur orange OSCILLATOR MODULATION envoie le mélange de modulation vers la hauteur des oscillateurs 1 et 2, et de l’oscillateur 3 quand OSC. 3 CONTROL est activé. Il sert au vibrato, aux trilles ou à la FM ; la molette MOD. règle la profondeur.',
    ],
    caption: 'Une seule voix est représentée. En mode polyphonique, Mini Moop la répète pour chaque voix.',
  },
  hero: {
    tagline: 'Un Minimoog Model D, simulé composant par composant',
    lead:
      'Un synthétiseur gratuit pour macOS et Windows, en plugin VST® 3 et en application autonome, ainsi qu’en Audio Unit sur macOS. Au lieu d’imiter le son, il calcule ce que fait chaque transistor, condensateur et résistance du circuit d’origine, des milliers de fois par seconde.',
    compatibility: 'Plateformes et formats',
    platforms: 'Systèmes',
    formats: 'Formats',
    standalone: 'Application autonome',
    download: 'Télécharger',
    source: 'Code source sur GitHub',
    themes: 'Thème du panneau',
    modern: 'Moderne',
    classic: 'Classique',
    panelAlt: 'Le panneau de Mini Moop : contrôleurs, oscillateurs, mixeur, modificateurs, sortie, et le clavier avec ses molettes',
  },
  how: {
    title: 'Comment fonctionne l’émulation',
    intro:
      'La plupart des synthétiseurs logiciels imitent le son d’un instrument avec des recettes réglées à l’oreille. Mini Moop imite le circuit : il reconstruit les schémas de l’original et laisse le son en sortir.',
    cards: [
      {
        title: 'Le circuit, pas une recette',
        text: 'Chaque section, des oscillateurs au mixeur en passant par le filtre en échelle, utilise les composants indiqués dans le manuel de service Moog.',
      },
      {
        title: 'De vrais composants, avec leurs défauts',
        text: 'Les transistors réagissent à la température et aux différences de fabrication. Ces variations façonnent le son : saturation chaleureuse du mixeur et sifflement du filtre à forte résonance.',
      },
      {
        title: 'Chaque voix est unique',
        text: 'Chaque voix a ses propres valeurs de composants et est réglée selon le manuel de service. Le réglage Unit permet de choisir un autre exemplaire de l’instrument.',
      },
      {
        title: 'La dérive naturelle des notes',
        text: 'Les circuits chauffent et refroidissent, ce qui fait légèrement varier la hauteur des notes, comme sur l’original. Drift va d’un son stable à une dérive typique d’un instrument chaud sur scène.',
      },
      {
        title: 'Vérifié avec le manuel',
        text: 'Les circuits sont comparés avec ngspice, puis chaque exemplaire est vérifié selon le manuel de service : accord, plages et niveaux.',
      },
      {
        title: 'Une version précise du Model D',
        text: 'Mini Moop simule la révision 2 de la carte d’oscillateurs du Model D : l’« ancienne carte », équipée d’un réseau de transistors CA3046 (n° de série 1237 à 10174).',
      },
    ],
    featuresTitle: 'En plus de l’original',
    features: [
      'Monophonique comme l’original, ou polyphonique de 2 à 8 voix',
      'Réglage de qualité : suréchantillonnage 2x, 4x ou 8x',
      'Une banque Factory de 101 presets, et vos propres banques de sons à créer, importer et exporter',
      'Deux thèmes de panneau, Moderne et Classique, sur un panneau vectoriel redimensionnable',
      'Amplitude du pitch bend réglable, profondeur de modulation mémorisée, boucle de la sortie vers l’entrée externe',
      'Binaires universels pour les Mac Apple Silicon et Intel, et binaires x64 pour Windows',
    ],
    compare: {
      text: 'À quel point est-il proche de l’original ? Mini Moop est mesuré face à des enregistrements d’un vrai Model D.',
      link: 'Voir la comparaison avec un vrai Minimoog',
    },
  },
  hardware: {
    metaTitle: 'Mini Moop comparé à un vrai Minimoog Model D',
    metaDescription:
      'Mesures harmonique par harmonique de Mini Moop face à des enregistrements d’un vrai Minimoog Model D : dent de scie, carré et triangle, filtre ouvert, ainsi que le filtre en auto-oscillation, le patch de feedback et des notes qui s’éteignent.',
    back: 'Comment fonctionne l’émulation',
    title: 'Comparé à un vrai Minimoog',
    intro:
      'Mini Moop est construit à partir des schémas, pas réglé à l’oreille. Pour vérifier le résultat, il est mesuré face à des enregistrements d’un vrai Model D réalisés par Starsky Carr. Cinq patchs sont détaillés : les trois formes d’onde d’un oscillateur, filtre grand ouvert, jouées chacune sur deux notes, puis le filtre en auto-oscillation et le patch de feedback. Mini Moop joue le même patch à la même hauteur sur son exemplaire nominal : chaque composant à sa valeur nominale et chaque réglage interne parfaitement ajusté.',
    methodTitle: 'Comment les résultats sont jugés',
    method: [
      'Seule la partie tenue de chaque note est mesurée. Le niveau de chaque harmonique jusqu’à 20 kHz est pris par rapport à la fondamentale.',
      'Les harmoniques H2 à H30 sont jugés quand ils dépassent −40 dB. Un écart de ±1 dB au plus est conforme, de ±3 dB au plus est proche ; au-delà de H10, ces limites sont de ±2 et ±6 dB. Les harmoniques plus faibles sont affichés mais pas jugés.',
      'L’énergie de chaque bande d’octave jusqu’à 20 kHz est comparée de la même façon : conforme à ±1 dB, proche à ±3 dB.',
    ],
    tutorial: {
      title: 'Comprendre les mesures',
      intro: 'Quelques notions suffisent pour lire les graphiques ci-dessous, et aucune ne demande de mathématiques.',
      cards: [
        {
          title: 'Une note est un empilement d’harmoniques',
          text: 'Une note jouée à 65 Hz n’est pas une fréquence unique. C’est la somme d’une fondamentale à 65 Hz et d’harmoniques à 2, 3, 4… fois cette fréquence : 130, 196, 261 Hz, etc. Chaque forme d’onde a sa recette. La dent de scie a tous les harmoniques, chacun un peu plus faible que le précédent ; le carré n’a presque que les impairs ; le triangle aussi, mais ils s’éteignent beaucoup plus vite. L’oreille entend cette recette comme le timbre.',
        },
        {
          title: 'Des niveaux en décibels',
          text: 'Chaque harmonique est mesuré en décibels (dB) par rapport à la fondamentale, qui est donc à 0 dB. Chaque baisse de 6 dB divise l’amplitude par deux, et une baisse de 20 dB la divise par dix. Sur un son tenu, 1 dB est à peu près le plus petit changement de niveau que l’oreille remarque ; quelques dixièmes de dB sont inaudibles.',
        },
        {
          title: 'Lire un graphique d’harmoniques',
          text: 'Chaque harmonique a un anneau bleu pour le Model D et un point orange pour Mini Moop. Quand le point est au centre de son anneau, les deux instruments concordent sur cet harmonique. Un point au-dessus de son anneau signifie que Mini Moop joue cet harmonique plus fort ; en dessous, moins fort.',
        },
        {
          title: 'Pourquoi les phases sont ignorées',
          text: 'Deux ondes peuvent contenir exactement les mêmes harmoniques aux mêmes niveaux et pourtant paraître différentes à l’oscilloscope, parce que leurs harmoniques sont décalés dans le temps les uns par rapport aux autres. Sur un son tenu comme ceux-ci, elles sonnent pareil. Micros, convertisseurs et câbles décalent ces phases d’eux-mêmes : seuls les niveaux sont donc comparés.',
        },
        {
          title: 'Les bandes d’octave',
          text: 'Les harmoniques sont aussi regroupés par octave : H2–H3, H4–H7, H8–H15, etc., jusqu’à 20 kHz, la limite de l’audition. La puissance de chaque bande est additionnée pour les deux instruments, puis comparée. Un écart de bande révèle une tendance, comme « un peu plus brillant dans l’aigu », même là où les harmoniques sont trop nombreux ou trop faibles pour être jugés un à un.',
        },
        {
          title: 'Pente et centroïde',
          text: 'Deux chiffres résument tout un spectre. La pente spectrale dit à quelle vitesse les harmoniques décroissent, en dB par octave : environ −6 dB/oct pour une dent de scie, davantage pour un triangle. Le centroïde spectral est le centre de gravité du spectre, en hertz : plus il est haut, plus le son est brillant.',
        },
      ],
      amplitude: 'Amplitude',
      match: 'concorde',
      stronger: 'plus fort',
      weaker: 'moins fort',
      inPhase: 'Harmoniques en phase',
      shifted: 'Mêmes harmoniques, phases décalées',
      bandsCaption: 'Harmoniques d’une dent de scie, regroupés par octave',
      slopeCaption: 'Dent de scie à 65 Hz, harmoniques sur une échelle d’octaves',
      slopeLabel: '−6 dB/oct',
      centroidLabel: 'centroïde',
    },
    summaryTitle: 'En un coup d’œil',
    columns: {
      waveform: 'Patch',
      note: 'Note',
      verdict: 'Résultat',
      harmonics: 'Harmoniques conformes',
      bands: 'Plus grand écart par bande d’octave',
    },
    verdicts: { OK: 'Conforme', watch: 'Proche', KO: 'Écart' },
    waves: {
      sawtooth: {
        name: 'Dent de scie',
        text: 'Chaque harmonique est à moins de 0,2 dB du Moog, et chaque bande d’octave à moins de 0,4 dB, jusqu’à 20 kHz.',
      },
      square: {
        name: 'Carré',
        text: 'Le carré de Mini Moop s’écarte un peu plus de 50 % que celui de ce Moog : environ 48,6 % contre 48,75 %, bien dans les tolérances des composants. Ses harmoniques pairs, faibles, sortent environ 1 dB plus forts, et ses harmoniques impairs autour de H25–H29 décroissent un peu plus tôt. L’énergie de chaque bande d’octave reste à environ 0,1 dB près.',
      },
      selfOsc: {
        name: 'Filtre en auto-oscillation',
        text: 'Emphasis à 10 et aucun oscillateur : le filtre siffle tout seul, une sinusoïde presque pure dont la hauteur se règle avec le bouton de cutoff, comme sur le Moog. Les seuls harmoniques assez forts pour être jugés, H2 et H3, sont environ 32 et 35 dB sous le son ; Mini Moop les a 2 à 3 dB plus faibles, d’où « Proche ». Son niveau est environ 0,6 dB sous celui du Moog, mesuré par rapport à la dent de scie de la même séance.',
      },
      feedback: {
        name: 'Patch de feedback',
        text: 'La sortie renvoyée dans l’entrée externe, le classique truc de saturation. La prise commence par une dent de scie propre, puis le niveau d’entrée est monté jusqu’à saturer le son ; ce niveau n’est pas connu, il est donc estimé à partir du son. La note propre concorde à 0,2 dB près. La note saturée reste à 1,5 dB près de H2 jusqu’à 20 kHz ; ses bandes d’octave au-dessus de 4 kHz sont 1 à 1,5 dB trop brillantes, d’où « Proche ». Il faut pour cela le passe-bas décrit plus bas : à l’oscilloscope, le front créé par la boucle est arrondi comme sur le Moog.',
      },
      triangle: {
        name: 'Triangle',
        text: 'Le triangle a peu d’harmoniques forts : seuls quatre sont assez forts pour être jugés un à un, si bien qu’un seul peut décider du résultat. Trois concordent. Le quatrième, H2 (l’octave au-dessus de la note), est 2,8 dB trop faible sur C2, juste sous la limite de 3 dB, d’où « Proche » ; sur C3, il est 3,4 dB trop faible, juste au-delà, d’où « Écart ». Tout le reste concorde : les bandes d’octave restent à environ 0,5 dB près jusqu’à 20 kHz. La cause tient au Moog enregistré plutôt qu’au modèle : l’un de ses réglages internes (l’équilibre du VCA, l’amplificateur) semble légèrement décalé, ce qui ajoute ce genre d’harmonique. Dans le plugin, chaque exemplaire a un tel petit décalage, mais l’exemplaire mesuré ici est parfaitement réglé. Avec le même décalage, les deux notes concordent. L’écart porte sur un harmonique environ 30 dB sous la note elle-même et s’entend à peine.',
      },
    },
    others: {
      title: 'Autres tests',
      intro: 'D’autres prises de Starsky Carr testent d’autres parties de l’instrument. Quand un enregistrement ne dit pas un réglage, il est estimé à partir du son lui-même.',
      columns: { test: 'Test', result: 'Résultat par note' },
      rows: {
        highSaw: {
          name: 'Dents de scie aiguës',
          text: 'Cinq notes courtes de 800 à 1600 Hz, à 0,1 dB près jusqu’à 8 kHz. Au-delà, le filtre enregistré n’est pas tout à fait ouvert et bouge d’une note à l’autre : le cutoff est donc estimé sur chaque note.',
        },
        decay: {
          name: 'Notes qui s’éteignent',
          text: 'Sustain à 0 : on suit le niveau au fil du temps plutôt que le spectre (temps de decay estimé). Sur C3, il concorde à 5 % près ; sur C2, la fin de la décroissance est environ 3 % trop lente.',
        },
      },
      labels: { clean: 'propre', overdriven: 'saturé' },
      correctionsTitle: 'Deux corrections tirées de ces enregistrements',
      corrections: [
        'Le patch de feedback saturé était trop brillant. Un léger passe-bas à 1 kHz sur le patch colle au Moog ; il est actif par défaut et se coupe dans l’écran Settings du menu (FEEDBACK LOW-PASS).',
        'Sans correction, les notes qui s’éteignent gardent leur plein niveau trop peu de temps. Le contour de volume attaque désormais l’amplificateur un peu plus fort, ce qui tient le début de la note aussi longtemps que sur le Moog.',
      ],
      correctionsNote: 'Rien dans les schémas n’explique ces deux écarts : ils sont ajustés sur ce plugin.',
    },
    listen: {
      miniMoop: 'Écouter Mini Moop :',
      play: 'Écouter Mini Moop, {note}',
      pause: 'Mettre en pause Mini Moop, {note}',
      error: 'Impossible de lire cet extrait.',
    },
    scopeTitle: 'Oscilloscope : {periods} périodes ({note}), prises dans la partie tenue',
    scopeNote: 'L’enregistrement brut face à Mini Moop au même niveau, recalé dans le temps. La chaîne d’enregistrement modifie les phases des harmoniques, donc un peu la forme : elle est montrée, pas jugée.',
    inverted: 'inversé',
    harmonicsTitle: 'Harmoniques, en dB par rapport à la fondamentale',
    harmonicsAxis: 'Rang de l’harmonique',
    gapsTitle: 'Écart par harmonique : Mini Moop moins Model D, en dB',
    gapsNote: 'Harmoniques jugés uniquement. Zones grisées : conforme et proche, ±1 et ±3 dB jusqu’à H10, ±2 et ±6 dB au-delà. ✕ écart, ≈ proche.',
    bandsTitle: 'Bandes d’octave : Mini Moop moins Model D, en dB',
    bandsAxis: 'Bande, Hz',
    legendRef: 'Model D',
    legendVst: 'Mini Moop',
    notJudged: 'non jugé',
    tolerance: 'Zones grisées : conforme (±1 dB) et proche (±3 dB)',
    slope: 'Pente spectrale',
    centroid: 'Centroïde spectral',
    perOctave: 'dB/oct',
    showValues: 'Afficher les valeurs',
    harmonic: 'Harmonique',
    band: 'Bande',
    gap: 'Écart',
    credit:
      'Enregistrements de référence de Starsky Carr, partagés dans le fil « Software Minimoog Shootout » de Gearspace. Ils servent ici uniquement à la mesure : le site en montre les chiffres et quelques périodes tracées en courbe, pas les enregistrements. Les extraits à écouter sont les rendus de Mini Moop sur les mêmes patchs.',
    creditLink: 'Le fil Gearspace',
    tool: 'Mesuré avec l’outil de comparaison du dépôt, sur le modèle au commit {commit} :',
    toolLink: 'tools/compare',
  },
  listen: {
    title: 'Écouter',
    intro: 'Les seuls effets ajoutés à certains échantillons sont la réverbération et le delay.',
    soon: 'Enregistrement bientôt disponible',
    play: 'Lire',
    pause: 'Mettre en pause',
    seek: 'Parcourir l’enregistrement',
    playError: 'Impossible de lire cet enregistrement.',
    waveformError: 'Impossible d’afficher la forme d’onde.',
    samples: {
      'sample-1': 'Une basse pulsée et très résonante, avec une boucle de feedback (banque Factory).',
      'sample-2': 'Une basse dense formée de trois dents de scie légèrement désaccordées, sculptée par une enveloppe de filtre marquée (inspiré par CA-72).',
      'sample-3': 'Une ligne de basse en dents de scie, épaulée par un triangle plus grave et un filtre résonant (inspiré par Arturia Mini V4).',
      'sample-4': 'Un son percussif et métallique mêlant rectangle aigu, triangle grave et bruit (banque Factory).',
      'sample-5': 'Un lead glissant qui mêle onde carrée aiguë et triangle grave dans un filtre résonant (banque Factory).',
      'sample-6': 'Une séquence de basse en dents de scie avec glide et un filtre au caractère résonant (inspiré par Arturia Mini V4).',
    },
  },
  download: {
    title: 'Télécharger',
    intro: 'Gratuit et open source. Choisissez votre plateforme : un ZIP contient l’application et les plugins.',
    version: 'Version {version}, publiée le {date}',
    noRelease: 'La première version arrive bientôt : les boutons ouvrent la page des versions sur GitHub.',
    downloadZip: 'Télécharger le ZIP',
    archivePending: 'Archive pas encore ajoutée — voir la version',
    platforms: {
      macos: {
        name: 'macOS',
        detail: 'Application autonome + VST3 + Audio Unit',
        requirements: 'macOS 11 ou plus récent · Apple Silicon et Intel',
        install: 'Décompressez le ZIP. Placez Mini Moop.app dans /Applications, Mini Moop.vst3 dans ~/Library/Audio/Plug-Ins/VST3 et Mini Moop.component dans ~/Library/Audio/Plug-Ins/Components. Créez ces dossiers de plugins si nécessaire, puis redémarrez votre logiciel de musique.',
      },
      windows: {
        name: 'Windows',
        detail: 'Application autonome + VST3',
        requirements: 'Windows 10 ou plus récent · x64',
        install: 'Décompressez le ZIP avant de lancer Mini Moop.exe. Copiez le dossier Mini Moop.vst3 entier dans C:\\Program Files\\Common Files\\VST3 (une autorisation administrateur peut être nécessaire), puis redémarrez votre logiciel de musique. Les Audio Units sont réservées à macOS.',
      },
    },
    installIntro: 'L’application autonome se joue avec un clavier MIDI, sans logiciel hôte. Utilisez le VST3 dans un logiciel de musique compatible, ou l’Audio Unit dans Logic Pro, GarageBand et MainStage.',
    quarantineTitle: 'macOS : avant le premier lancement',
    quarantineText:
      'Mini Moop n’est pas signé avec un certificat de développeur Apple, donc macOS le bloque après un téléchargement. Retirez une fois l’attribut de quarantaine, dans l’application Terminal, sur les éléments que vous avez installés :',
    copy: 'Copier',
    copied: 'Copié',
    allReleases: 'Toutes les versions et leurs notes',
  },
  footer: {
    license: 'Mini Moop est un logiciel libre et open source ; son code source est publié sous licence MIT.',
    trademark:
      'Minimoog et Model D sont des marques de Moog Music Inc. Mini Moop est un projet personnel indépendant, sans lien avec Moog Music ni approuvé par elle, et n’utilise aucun logo ni visuel d’origine.',
    builtWith: 'Réalisé avec JUCE.',
    vstTrademark: 'VST est une marque déposée de Steinberg Media Technologies GmbH.',
    auTrademark: 'Audio Units et le logo Audio Units sont des marques d’Apple Inc.',
    source: 'Code source',
  },
};

export default fr;
