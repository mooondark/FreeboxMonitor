"""Interface language: strings are written in English and translated to French here."""
language = "FR"

FR = {
    "Monitoring": "Surveillance", "Device List": "Liste des appareils", "Device Infos": "Infos appareil",
    "Expand": "Déplier", "Collapse": "Replier",
    "Key": "Clé", "T": "T", "Name": "Nom", "Freebox Name": "Nom Freebox", "MAC": "MAC", "IP": "IP",
    "Link": "Lien", "A": "A", "Wifi": "Wifi", "Rx": "Rx", "Tx": "Tx", "RxRate": "Débit Rx", "TxRate": "Débit Tx",
    "UNKNOWN": "INCONNU", "Unreachable": "Injoignable", "Repeater": "Répéteur",
    "Refresh": "Rafraîchir", "Assign Names...": "Assigner Noms...", "IPv6...": "IPv6...", "DNS...": "DNS...",
    "Assign Name...": "Assigner Nom...", "Assign Type...": "Assigner Type...", "Forget...": "Oublier...",
    "WakeOnLAN": "WakeOnLAN", "Block": "Bloquer", "Unblock": "Débloquer",
    "Attribute": "Attribut", "Value": "Valeur", "Local Name": "Nom local", "Type": "Type",
    "Manufacturer": "Fabricant", "Active": "Actif", "Reachable": "Joignable", "First connection": "Première connexion",
    "Last seen": "Vu pour la dernière fois", "Signal": "Signal", "Received": "Reçu", "Sent": "Envoyé",
    "IPv4 Address": "Adresse IPv4", "IPv6 Address": "Adresse IPv6", "DNS Name": "Nom DNS", "Known as": "Connu comme",
    "Blocked": "Bloqué", "Yes": "Oui", "No": "Non", "active": "active", "reachable": "joignable",
    "static lease": "bail statique",
    "Assign device name": "Assigner un nom", "Assign a device type": "Assigner un type",
    "IPv6 Devices": "Appareils IPv6", "Devices DNS": "DNS des appareils", "IPv6 disabled": "IPv6 désactivé",
    "Delegated prefixes": "Préfixes", "OK": "OK", "Cancel": "Annuler",
    "Options": "Options", "Export Header": "Exporter les titres", "Columns": "Colonnes",
    "Export Table": "Exporter la liste", "Save File": "Enregistrer", "Exporting data...": "Export des données...",
    "Export...": "Exporter...",
    "workstation": "Ordinateur", "laptop": "Portable", "smartphone": "Smartphone", "tablet": "Tablette",
    "printer": "Imprimante", "vg_console": "Console de jeux", "television": "Télévision", "nas": "NAS",
    "ip_camera": "Caméra IP", "ip_phone": "Téléphone IP", "freebox_player": "Freebox Player",
    "freebox_hd": "Freebox HD", "freebox_wifi": "Répéteur Freebox", "networking_device": "Équipement réseau",
    "multimedia_device": "Appareil multimédia", "thermostat": "Thermostat", "outlet": "Prise",
    "light": "Lumière", "appliances": "Électroménager", "other": "Autre",
    "Error": "Erreur",
    "Accept the request on the Freebox screen...": "Acceptez la demande sur l'écran de la Freebox...",
    "Loading...": "Chargement...",
    "Give the Freebox name as local name to all unknown devices?":
        "Donner le nom Freebox comme nom local à tous les appareils inconnus ?",
    "Forget device [{}]?": "Oublier l'appareil [{}] ?",
    "Block device [{}]?": "Bloquer l'appareil [{}] ?",
    "Unblock device [{}]?": "Débloquer l'appareil [{}] ?",
    "Wake on LAN signal sent to [{}].": "Signal Wake on LAN envoyé à [{}].",
    "Device [{}] is still blocked by its access schedule.":
        "L'appareil [{}] reste bloqué par sa planification d'accès.",
    "Grant 'Parental control' to the FbxStat application in Freebox OS.":
        "Accordez le droit « Contrôle parental » à l'application FbxStat dans Freebox OS.",
    "This device belongs to a parental control rule shared with other devices. Change it in Freebox OS.":
        "Cet appareil fait partie d'une règle de contrôle parental partagée avec d'autres appareils. "
        "Modifiez-la dans Freebox OS.",
    "Cannot create the file.": "Impossible de créer le fichier.",
}


def lx(string):
    return FR.get(string, string) if language == "FR" else string


def mx(string, key=None):
    return lx(string)
