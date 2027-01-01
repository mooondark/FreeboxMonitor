# FreeboxMonitor

Interface de bureau pour la Freebox, reprise de [LiveboxMonitor](https://github.com/p-dor/LiveboxMonitor)
(voir `LICENSE-LiveboxMonitor`). Disponible : liste des appareils, fiche appareil, DHCP, NAT/PAT actions (Wi-Fi, DMZ, DynDNS, ping, écran, redémarrage), tableau de bord, graphes, événements, infos Freebox, carte du réseau, répéteurs, journal des appels et contacts.

## Lancement

    python -m venv .venv
    .venv\Scripts\pip install -e .
    .venv\Scripts\freeboxmonitor          # ou : .venv\Scripts\python -m freeboxmonitor --lang en

L'application utilise le même jeton que FbxStat (`~/.fbxstat_token.json`). Dans Freebox OS, l'application
FbxStat doit avoir les droits « Modification des réglages » et « Contrôle parental » (pour Bloquer).

## Tests

    .venv\Scripts\pip install pytest
    .venv\Scripts\python -m pytest
