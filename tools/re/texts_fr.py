# Mini Moop - circuit-simulation synthesizer
# Copyright (c) 2026 Thierry Fraudet
#
# SPDX-License-Identifier: MIT
# See the LICENSE file at the root of this repository.

"""French texts of the Rack Extension (re/Resources/French/texts.lua).

Reason requires a language other than English to be complete: generate.py
refuses a missing or unknown key. Short names are at most 8 characters,
shortest names 4, without accents (Remote displays).
"""

_RANGES = ["LO", "32'", "16'", "8'", "4'", "2'"]
_WAVES = ["Triangle", "Dent de requin", "Dent de scie", "Carré", "Rectangle large", "Rectangle étroit"]
_WAVES3 = ["Triangle", "Dent de scie inversée", "Dent de scie", "Carré", "Rectangle large", "Rectangle étroit"]

# key: (name, short, shortest); short and shortest are None for the
# instrument settings, which have no Remote item.
_PROPS = {
    "tune": ("Accord", "Accord", "Acc"),
    "glide": ("Glide", "Glide", "Gld"),
    "modMix": ("Mixage de modulation", "Mix Mod", "MMix"),
    "oscMod": ("Modulation des oscillateurs", "Mod Osc", "MOsc"),
    "filterMod": ("Modulation du filtre", "Mod Filt", "MFil"),
    "osc3Control": ("Contrôle de l'oscillateur 3", "Ctl Osc3", "O3Ct"),
    "osc1Range": ("Osc 1 Registre", "O1 Reg", "O1Rg"),
    "osc1Wave": ("Osc 1 Forme d'onde", "O1 Onde", "O1Fo"),
    "osc1Vol": ("Osc 1 Volume", "O1 Vol", "O1Vl"),
    "osc1On": ("Osc 1 Actif", "O1 Actif", "O1On"),
    "osc2Range": ("Osc 2 Registre", "O2 Reg", "O2Rg"),
    "osc2Wave": ("Osc 2 Forme d'onde", "O2 Onde", "O2Fo"),
    "osc2Freq": ("Osc 2 Fréquence", "O2 Freq", "O2Fq"),
    "osc2Vol": ("Osc 2 Volume", "O2 Vol", "O2Vl"),
    "osc2On": ("Osc 2 Actif", "O2 Actif", "O2On"),
    "osc3Range": ("Osc 3 Registre", "O3 Reg", "O3Rg"),
    "osc3Wave": ("Osc 3 Forme d'onde", "O3 Onde", "O3Fo"),
    "osc3Freq": ("Osc 3 Fréquence", "O3 Freq", "O3Fq"),
    "osc3Vol": ("Osc 3 Volume", "O3 Vol", "O3Vl"),
    "osc3On": ("Osc 3 Actif", "O3 Actif", "O3On"),
    "extVol": ("Volume de l'entrée externe", "Vol Ext", "VExt"),
    "extOn": ("Entrée externe active", "Ext Act", "ExtA"),
    "noiseVol": ("Volume du bruit", "Vol Brt", "VBrt"),
    "noiseOn": ("Bruit actif", "Brt Act", "BrtA"),
    "noiseColor": ("Couleur du bruit", "Coul Brt", "CBrt"),
    "cutoff": ("Fréquence de coupure", "Coupure", "Coup"),
    "emphasis": ("Emphase", "Emphase", "Emph"),
    "contourAmt": ("Quantité de contour", "Contour", "QCnt"),
    "kbd1": ("Suivi du clavier 1", "Clavier1", "Clv1"),
    "kbd2": ("Suivi du clavier 2", "Clavier2", "Clv2"),
    "fAttack": ("Attaque du filtre", "F Attaq", "FAtq"),
    "fDecay": ("Déclin du filtre", "F Declin", "FDcl"),
    "fSustain": ("Maintien du filtre", "F Maint", "FMnt"),
    "lAttack": ("Attaque du volume", "V Attaq", "VAtq"),
    "lDecay": ("Déclin du volume", "V Declin", "VDcl"),
    "lSustain": ("Maintien du volume", "V Maint", "VMnt"),
    "volume": ("Volume", "Volume", "Vol"),
    "mainOn": ("Sortie principale active", "Sortie", "Sort"),
    "a440": ("La 440", "La 440", "L440"),
    "glideOn": ("Glide actif", "Glide On", "GlOn"),
    "decayOn": ("Déclin", "Declin", "Dcl"),
    "feedback": ("Boucle de rétroaction", "Retroact", "Retr"),
    "fbLowPass": ("Passe-bas de la rétroaction", None, None),
    "voiceMode": ("Mode de jeu", "Mode", "Mode"),
    "voices": ("Voix en polyphonie", "Voix", "Voix"),
    "quality": ("Qualité", None, None),
    "drift": ("Dérive analogique", None, None),
    "unitSeed": ("Exemplaire", None, None),
    "bendRange": ("Amplitude du pitch bend", None, None),
    "modAmount": ("Quantité de modulation", "Qte Mod", "QMod"),
}

_OPTIONS = {
    "osc1Range": _RANGES, "osc2Range": _RANGES, "osc3Range": _RANGES,
    "osc1Wave": _WAVES, "osc2Wave": _WAVES, "osc3Wave": _WAVES3,
    "noiseColor": ["Blanc", "Rose"],
    "voiceMode": ["Mono", "Poly"],
    "quality": ["Éco 2x", "Haute 4x", "Ultra 8x"],
}

TEXTS = {
    "option Off": "Arrêt",
    "option On": "Marche",
    "unit st": "^0 dt",
    "tooltip name value": "^0 : ^1",
    "name noteOn": "Note jouée",
    "name overload": "Surcharge",
    "socket left": "Sortie audio gauche",
    "socket right": "Sortie audio droite",
    "socket ext": "Entrée externe",
    "cv in gate": "CV de gate",
    "cv in note": "CV de note",
    "cv in pitch": "CV de pitch bend",
    "cv in mod": "CV de modulation",
    "cv in cutoff": "CV de coupure",
    "cv in volume": "CV de volume",
    "cv out gate": "Sortie gate",
    "cv out note": "Sortie note",
    "group controllers": "Contrôleurs",
    "group osc1": "Oscillateur 1",
    "group osc2": "Oscillateur 2",
    "group osc3": "Oscillateur 3",
    "group mixer": "Mélangeur",
    "group filter": "Filtre",
    "group loudness": "Contour de volume",
    "group output": "Sortie",
    "group voices": "Voix",
}

for _name, (_label, _short, _shortest) in _PROPS.items():
    TEXTS["name " + _name] = _label
    if _short is not None:
        TEXTS["short " + _name] = _short
        TEXTS["shortest " + _name] = _shortest
for _name, _options in _OPTIONS.items():
    for _i, _o in enumerate(_options):
        TEXTS["option %s %d" % (_name, _i)] = _o
