"""Adattatore d'esempio per `rstool.py play`: copialo una volta per ambiente (adattatore_remaster.py,
adattatore_originale.py, adattatore_telefono.py) e completa le parti segnate con <...>.

Il percorso è lo stesso per tutti. Qui cambia solo come si avvia il gioco, come si clicca e come si legge lo stato."""
import os
import shutil
import subprocess
import tempfile

from remaster_tools.inputs import X11Input          # AdbInput per il telefono
from remaster_tools.playthrough import Failed

GAME_SIZE = (320, 200)              # <schermo del gioco, in pixel originali>
AREA = (0, 0, 640, 400)             # <x, y, larghezza, altezza dell'immagine del gioco nello schermo>
START = ["<emulatore o motore>", "<opzioni>"]

# verbo -> numero di argomenti; i nomi degli argomenti sono quelli degli script del gioco
VERBS = {"new-game": 0, "look": 1, "take": 1, "use": 2, "talk": 1, "go": 1, "wait": 0}


class Game:
    verbs = VERBS

    def __init__(self, options):
        self.options = options
        # copia temporanea: l'originale può scrivere nei propri file
        self.copy = tempfile.mkdtemp(prefix="play-")
        shutil.copytree(options["game"], self.copy, dirs_exist_ok=True)
        self.hands = X11Input(options.get("display", ":99"), GAME_SIZE, AREA)
        self.process = subprocess.Popen(START, cwd=self.copy,
                                        env={**os.environ, "DISPLAY": self.hands.display})

    def do(self, step):
        """Fa la mossa. Solleva Failed se non si può fare (zona spenta, oggetto che non c'è)."""
        if step.verb == "wait":
            return                  # aspetta solo la verifica
        if step.verb in ("take", "look", "talk", "go"):
            self.hands.click(*self.where(step.args[0]))
            # step.answers: [(argomento, numero della risposta, solo_se_chiesto)]
            return
        raise Failed(f"verbo da scrivere: {step.verb}")

    def where(self, zone):
        """Punto da cliccare per una zona del gioco."""
        raise Failed(f"zona non trovata: {zone}")   # <dal driver del motore, dagli script o da una tabella>

    def state(self):
        """Lo stato che il percorso può verificare. Stesse chiavi in tutti gli adattatori, così
        `rstool.py play compare` può confrontarli."""
        return {"ROOM": "<stanza>", "ITEM": set(), "FLAG": set(), "COUNT": {}}

    def screenshot(self, path):
        self.hands.screenshot(path)

    # facoltativi: save(capitolo) a ogni inizio capitolo e resume(capitolo) per riprendere mentre si scrive il percorso

    def close(self):
        self.process.terminate()
        self.process.wait(timeout=10)
        shutil.rmtree(self.copy)


def create(options):
    """options: le coppie --option CHIAVE=VALORE, più "out" (cartella dei risultati)."""
    return Game(options)
