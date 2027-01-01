# FreeboxMonitor

Interface de bureau pour la Freebox, reprise de [LiveboxMonitor](https://github.com/p-dor/LiveboxMonitor)
(voir `LICENSE-LiveboxMonitor`). Lot 1 : liste des appareils et fiche appareil.

## Lancement

    python -m venv .venv
    .venv\Scripts\pip install -e .
    .venv\Scripts\freeboxmonitor          # ou : .venv\Scripts\python -m freeboxmonitor --lang en

L'application utilise le même jeton que FbxStat (`~/.fbxstat_token.json`). Dans Freebox OS, l'application
FbxStat doit avoir les droits « Modification des réglages » et « Contrôle parental » (pour Bloquer).

Noms locaux : `%APPDATA%\FreeboxMonitor\MacAddrTable.txt`, même format que LiveboxMonitor.

## Tests

    .venv\Scripts\pip install pytest
    .venv\Scripts\python -m pytest
