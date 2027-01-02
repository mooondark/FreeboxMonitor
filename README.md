# FreeboxMonitor

Application de bureau pour surveiller et régler une Freebox depuis le réseau local, à travers
l'[API Freebox OS](https://dev.freebox.fr/sdk/os/). Son interface reprend celle de
[LiveboxMonitor](https://github.com/p-dor/LiveboxMonitor), en français ou en anglais.

<img width="1374" height="832" alt="image" src="https://github.com/user-attachments/assets/3b570f04-732b-401b-bfbc-f67dd5e16089" />

## Fonctions

| Onglet | Contenu |
|---|---|
| Tableau de bord | Internet, fibre, débit de la dernière heure, appareils actifs et nouveaux, appels manqués, firmwares |
| Liste des appareils, Infos appareil | Débits, adresses, liaison ; nom, type, WakeOnLAN, blocage, oubli |
| Graphes | Débit Internet, températures, ports du switch, de 1 heure à 30 jours (export CSV) |
| Événements | Connexions, déconnexions et nouveaux appareils, tant que l'application est ouverte |
| Infos Freebox | Modèle, firmware, capteurs, ligne, fibre, réseau local |
| Carte, Répéteurs | Carte graphique des appareils actifs (ports, bandes Wi-Fi, switchs déduits) ; état des répéteurs |
| Téléphone | Journal des appels, contacts (import et export CSV), sonnerie |
| DHCP | Serveur, DNS IPv4 et IPv6, baux statiques |
| NAT/PAT | Redirections de ports (import et export CSV) |
| Actions | Wi-Fi (nom, clé, accès invités avec QR code, planification), DMZ, DynDNS, ping, écran, redémarrage |

Thème clair ou sombre au choix (boutons soleil et lune en bas de la barre latérale).

## Prérequis

- Python 3.12 ou plus récent.
- Un ordinateur sur le réseau local de la Freebox (`mafreebox.freebox.fr`).

Développée sous Windows et essayée sur une Freebox v9.

## Installation et lancement

    python -m venv .venv
    .venv\Scripts\pip install -e .
    .venv\Scripts\freeboxmonitor

La langue suit celle du système ; `--lang fr` ou `--lang en` la force.

## Autorisation

L'application partage l'identité et le jeton de FbxStat (`~/.fbxstat_token.json`). Sans jeton, elle en
demande un : validez la demande sur l'écran de la Freebox.

Dans Freebox OS, accordez à l'application « FbxStat » les droits « Modification des réglages » et
« Contrôle parental » (blocage des appareils), ainsi que l'accès aux appels et aux contacts.

Le jeton donne accès à la box : ne le partagez pas.

En cas de problème, le journal est dans `%APPDATA%\FreeboxMonitor\log.txt`.

## Précautions

- Les modifications passent par une confirmation ou un formulaire validé.
- Changer le Wi-Fi ou le DHCP, ou redémarrer, peut couper la connexion : préférez un poste filaire.
- Supprimer des appels ou des contacts est définitif. L'export CSV des contacts ne garde que le nom,
  la société et un numéro fixe, mobile et travail.
- Plusieurs écritures n'ont pas encore été essayées sur une vraie box, notamment celles des onglets
  Actions et Téléphone.
- L'accès invités, l'écriture de la planification Wi-Fi et la sonnerie reposent sur des appels absents,
  en tout ou partie, de la documentation publique : une mise à jour de la Freebox peut les casser.

## Développement

    .venv\Scripts\pip install pytest
    .venv\Scripts\python -m pytest

Les tests n'appellent jamais la box.

| Dossier | Rôle |
|---|---|
| `src/freeboxmonitor/api` | Appels à la Freebox et validation des saisies |
| `src/freeboxmonitor/tabs`, `dlg` | Onglets et fenêtres |
| `src/freeboxmonitor/app` | Thème, traductions et composants |

## Licence

FreeboxMonitor est distribué sous licence MIT (voir [`LICENSE`](LICENSE)).

## Crédits

Le code d'interface de `app` et `dlg` est adapté de LiveboxMonitor, de Pierre Dor, sous licence MIT
(voir [`LICENSE-LiveboxMonitor`](LICENSE-LiveboxMonitor)).
