"""Local device names (MAC -> name), same file format as LiveboxMonitor."""
import json
import os

CONFIG_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~/.config"), "FreeboxMonitor")
NAMES_FILE = os.path.join(CONFIG_DIR, "MacAddrTable.txt")


class NameTable:
    def __init__(self, path=NAMES_FILE):
        self.path = path
        self.error = ""
        self._names = {}
        try:
            with open(path, encoding="utf-8") as f:
                names = json.load(f)
            if not isinstance(names, dict):
                raise ValueError("not a JSON object")
            self._names = names
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            self.error = f"{path}: {e}"

    def __len__(self):
        return len(self._names)

    def get(self, mac):
        return self._names.get(mac)

    def set(self, mac, name):
        """Store a name, or remove it if empty. Never overwrites a file that could not be read."""
        if self.error:
            raise OSError(self.error)
        if name:
            self._names[mac] = name
        elif self._names.pop(mac, None) is None:
            return
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(self._names, f, indent=4, ensure_ascii=False)
        os.replace(self.path + ".tmp", self.path)
