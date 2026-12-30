"""Adapter of `rstool.py play` for any engine with the Remaster Layer: it plays with the mouse alone, and asks the engine where
things are through the play driver (engines/remaster/playdriver.h).

What a game does in its own way (menu, codes, how an object is taken in hand) goes in a subclass, in its private repository:
  from remaster_tools.layerplayer import LayerPlayer
  class Game(LayerPlayer): ...            # TARGET, CELLS, OWN and a method do_<verb>(step) for each verb of its own
  create = Game
Options: scummvm, game, out, language, display, speed (shorter waits: the real proof is at 1), rooms=1 (a picture of every place)."""
import os
import re
import select
import subprocess
import time

from .playthrough import Failed, holds

ALONE = {"MOUSE:spento", "SCENA:finale"}        # the scene goes on without the player: the check alone ends the step


def missing(step, state):
    return [c for c in step.checks if not holds(c, state)]


class LayerPlayer:
    """How a person plays a point and click game. Points are those of the original screen.

    Verbs: apri|prendi|guarda|parla <zona>, clicca <zona> with an empty hand, vai <uscita>, entra <trappola>, rientra <uscita>
    <uscita> until the check holds, usa <oggetto> <zona>, combina <oggetto> <oggetto>, interrompi <verbo|oggetto> <zona> <uscita>
    (changes idea on the way: nothing must happen), attendi, salva <nome>. Answers: the place in the question from 1, counting
    the hidden ones; topic "-" is a question without a name, "*" any question.
    State: LOC CHAR PG INV GF (global flags) LF (flags of the place) ZONA (zones that are on) CNT MOUSE:acceso|spento SCENA:finale"""
    COMMON = {"apri": 1, "prendi": 1, "guarda": 1, "parla": 1, "clicca": 1, "vai": 1, "entra": 1, "rientra": 2, "usa": 2,
              "combina": 2, "interrompi": 3, "attendi": 0, "salva": 1}
    SCREEN = (320, 200)
    ON_ZONE = {"apri": "box", "prendi": "get", "guarda": "examine", "parla": "speak"}
    CELLS = {}                      # verbs that are cells of the inventory: {"box": "#0"}
    CENTRE, ADVANCE = (160, 100), (160, 195)        # a click for a comment, one for a dialogue
    CORNERS = ((4, 4), (316, 4), (4, 196), (316, 196))
    COMMENT_WITHOUT_MOUSE = False   # comments shown while the mouse is off wait for a click too
    OWN = {}                        # {"nuova-partita": 0}: verbs of this game, with do_nuova_partita(self, step)
    PATIENCE = 130                  # looks, three polls apart, before saying that nothing more happens (about 12 seconds of game)
    TARGET = ""                     # engine:game for ScummVM
    CONFIG = ("autosave_period=0", "enable_unsupported_game_warning=false", "gfx_mode=surfacesdl", "aspect_ratio=false", "confirm_exit=false")

    def __init__(self, options):
        o = {"scummvm": "scummvm", "language": "", "display": "", "speed": 1, "rooms": "", **options}
        if "game" not in o:
            raise ValueError("manca --option game=<cartella del gioco>")
        scummvm, game, language, display = o["scummvm"], o["game"], o["language"], o["display"]
        self.verbs = {**self.COMMON, **self.OWN}
        self.out, self.speed, self.language, self.rooms = os.path.abspath(o["out"]), max(1, int(o["speed"])), language, bool(o["rooms"])
        self.saves = os.path.join(self.out, "saves")
        os.makedirs(self.saves, exist_ok=True)
        orders, cfg = os.path.join(self.out, "commands.txt"), os.path.join(self.out, "scummvm.ini")
        open(orders, "w").close()
        with open(cfg, "w") as f:
            f.write("[scummvm]\n" + "\n".join(self.CONFIG) + "\n")
        env = {"SDL_AUDIODRIVER": "dummy", **os.environ, "REMASTER_PLAY": orders, "REMASTER_PLAY_SPEED": str(self.speed)}
        env.update({"DISPLAY": display} if display else {"SDL_VIDEODRIVER": "dummy"})
        self.log = open(os.path.join(self.out, "engine.log"), "w", encoding="utf-8")
        self.p = subprocess.Popen([os.path.abspath(scummvm) if os.path.exists(scummvm) else scummvm, f"--config={cfg}", f"--savepath={self.saves}", f"--path={os.path.abspath(game)}",
                                   *([f"--language={language}"] if language else []), "--debuglevel=1", self.TARGET],
                                  env=env, cwd=self.out, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.orders, self.rest, self.warnings, self.now, self.optional = open(orders, "a", buffering=1), b"", [], None, []
        self.seen = {}

    # --- the driver ----------------------------------------------------------------------------------------------------
    def send(self, *lines):
        self.orders.write("".join(x + "\n" for x in lines))

    def read(self, prefix, timeout=60):
        """the next line of the log that begins with prefix; the others go to the register"""
        end = time.time() + timeout
        while True:
            while b"\n" in self.rest:
                raw, self.rest = self.rest.split(b"\n", 1)
                line = raw.decode("utf-8", "replace").rstrip()
                if line.startswith(prefix):
                    return line[len(prefix):].strip()
                if line.startswith("PLAY "):
                    continue
                self.log.write(f"{time.strftime('%H:%M:%S')} {line}\n")
                if line.startswith(("WARNING", "ERROR")):
                    self.warnings.append(line)
            left = end - time.time()
            if left <= 0 or not select.select([self.p.stdout], [], [], left)[0]:
                raise Failed(f"il gioco non risponde da {timeout} s")
            more = os.read(self.p.stdout.fileno(), 65536)
            if not more:
                raise Failed(f"il gioco si è chiuso (uscita {self.p.wait()})")
            self.rest += more

    def look(self):
        self.send("snap")
        f = dict(x.split("=", 1) for x in self.read("PLAY SNAP |").split("|") if "=" in x)
        for k in ("flag", "local", "inv", "zone"):
            f[k] = [x.lower() for x in f.get(k, "").split(",") if x]
        f["count"] = {k.lower(): int(v) for k, v in (c.split("=") for c in f.get("count", "").split(",") if c)}
        for k in ("foot", "scroll"):
            f[k] = tuple(map(int, f.get(k, "0,0").split(",")))
        for k in ("loc", "char", "hand", "part", "talk"):
            f[k] = f.get(k, "").lower()
        f["idle"] = f.get("idle") == "1"
        self.now = f
        if f["loc"] not in ("", "?"):
            self.seen.setdefault(f["loc"], None)
        return f

    def ask(self, *words):
        """(x, y) or None; the whole answer stays in self.said"""
        self.send(" ".join(map(str, words)))
        self.said = self.read("PLAY ANSWER ")
        m = re.match(r"at (-?\d+),(-?\d+)", self.said)
        return (int(m[1]), int(m[2])) if m else None

    def click(self, x, y):
        self.send(f"click {x} {y}")

    def screenshot(self, file):
        self.send(f"shot {os.path.abspath(file)}", "snap")
        self.read("PLAY SNAP |", 20)

    over = False

    def public(self, f):
        """the state with the names of the walkthrough"""
        return {"LOC": f["loc"], "CHAR": f["char"], "PG": f["part"], "INV": set(f["inv"]), "GF": set(f["flag"]), "LF": set(f["local"]), "ZONA": set(f["zone"]),
                "CNT": f["count"], "MOUSE": "spento" if f["mouse"] == "off" else "acceso", "SCENA": "finale"}

    def state(self):
        return self.public(self.now if self.over else self.look())

    def summary(self):
        return " ".join(f"{k}={v}" for k, v in (self.now or {}).items())

    # --- waiting -------------------------------------------------------------------------------------------------------
    def settle(self, step=None, limit=90, answers=None):
        """comments and dialogues go on until the player can move and the check holds; returns the terms still false"""
        answers = answers if answers is not None else []
        # patience is counted in polls of the game, not in seconds: a busy computer only makes it slower
        end, still, quiet, away, off = time.time() + limit + 60, 0, 0, 0, 0
        while True:
            s = self.look()
            lacks = missing(step, self.public(s)) if step else []
            away = away + 1 if s["loc"] == "?" else 0
            off = off + 1 if self.COMMENT_WITHOUT_MOUSE and s["mode"] == "game" and s["mouse"] == "off" else 0
            if s["mode"] == "comment" or away >= 3 or off >= 3:
                self.click(*self.CENTRE)
                still = quiet = 0
            elif s["mode"] == "dialogue":
                self.dialogue(s, answers)
                still = quiet = 0
            elif step and not lacks and ALONE & set(step.checks):
                return []
            elif s["idle"]:
                still += 1
                quiet += 1
                if still >= 4 and not lacks:
                    if answers:
                        raise Failed(f"risposte non usate: {answers}")
                    return []
                if quiet > self.PATIENCE:                       # what the action started may still be moving
                    return lacks
                self.send("wait 3")
            elif s["mode"] == "menu" and s["mouse"] == "on" and not lacks:
                return []
            else:
                still = quiet = 0
                self.send("wait 3")
            if time.time() > end:
                if lacks:
                    return lacks
                raise Failed(f"il giocatore non riprende il controllo: {self.summary()}")

    def dialogue(self, s, answers):
        zone, question, phase, *shown = (s["talk"].split(" ") + ["-"] * 3)[:4]
        if phase != "answering" or not shown or "," not in shown[0]:        # one answer only: nothing to choose
            self.click(*self.ADVANCE)
            return
        shown = [int(v) for v in shown[0].split(",")]
        pick = next((a for a in answers + self.optional if a[0] in (question, "*")), None)
        if not pick:
            raise Failed(f"dialogo {zone}: manca la risposta alla domanda {question}, visibili {shown}")
        if pick[1] not in shown:
            raise Failed(f"dialogo {zone}: la risposta {pick[1]} di {question} non c'è, visibili {shown}")
        if pick in answers:
            answers.remove(pick)
        at = self.ask("findanswer", shown.index(pick[1]) + 1)
        if not at:
            raise Failed(f"dialogo {zone}: risposta {pick[1]} non trovata sullo schermo")
        self.send("move {} {}".format(*at), "wait 3")
        self.click(*at)

    # --- moves ---------------------------------------------------------------------------------------------------------
    def in_view(self, zone, thing):
        return self.ask("find", zone, thing)

    def in_hand(self, thing, on_character=False):
        """Inventory opened by holding the right button; with an object already in hand, over the character, they combine."""
        for _ in range(4):
            if on_character:
                self.send("move {} {}".format(*(self.ask("findchar") or self.CENTRE)), "wait 2")
            self.send("rdown")
            if self.look()["mode"] == "inventory":
                at = self.ask("findinv", self.CELLS.get(thing, thing))
                if not at:
                    self.send("rup")
                    raise Failed(f"{thing} non è nell'inventario")
                self.send("move {} {}".format(*at), "wait 4", "rup", "wait 3")
                return
            self.send("rup", "wait 6")
            if self.look()["mode"] in ("comment", "dialogue"):
                self.settle()
        raise Failed("l'inventario non si apre")

    def empty_hand(self):
        for x, y in self.CORNERS:
            if self.look()["hand"] == "-":
                return
            self.send(f"rdown {x} {y}", "wait 2", f"rup {x} {y}", "wait 3")
        if self.look()["hand"] != "-":
            raise Failed("non si riesce a posare l'oggetto in mano")

    def aim(self, zone, thing):
        """a target that passes by: it is waited for with the object already in hand"""
        for _ in range(400):
            at = self.in_view(zone, thing)
            if at:
                return at
            self.send("wait 1")
        return None

    def walk_to(self, exit_):
        """by stretches, with clicks that do not end in another exit; True when the last click leads into it"""
        for _ in range(12):
            at = self.ask("route", exit_)
            m = re.search(r"at (\d+),(\d+) ends (\d+),(\d+)", self.said)
            self.log.write(f"verso {exit_}: {self.said}; piedi={self.now['foot']}\n")
            if not at:
                return False
            self.click(*at)
            self.send("wait 3")
            if m and m.group(1, 2) == m.group(3, 4):
                return True
            self.settle()
        return False

    def act(self, zone, thing, step):
        """object, verb or nothing ("-") on the zone, again if a comment has eaten the click"""
        self.empty_hand()
        if thing in ("door", "trap") and self.walk_to(zone):
            return
        tries, start = 200, self.look()["loc"]
        at = self.in_view(zone, thing)
        while not at and tries:                                 # who we look for may still have to arrive
            tries -= 1
            if thing == "door":                                 # getting closer, the door has been crossed already
                now = self.look()
                if now["loc"] not in (start, "?") or not missing(step, self.public(now)):
                    return
            self.send("wait 10")
            at = self.in_view(zone, thing)
        if not at:
            raise Failed(f"la zona {zone} non risponde a {thing if thing != '-' else 'un clic'} in {self.now['loc']}: {self.said}")
        for _ in range(3):
            if thing not in ("-", "door", "trap"):
                self.in_hand(thing)
                if self.look()["hand"] == "-":
                    raise Failed(f"{thing} non è in mano")
                at = self.aim(zone, thing) or at
            self.send("move {} {}".format(*at), "wait 2")
            self.click(*at)
            self.send("wait 3")
            if self.look()["hand"] == "-":
                return
            self.settle()
            self.empty_hand()

    def interrupt(self, thing, zone, exit_):
        self.empty_hand()
        thing = self.ON_ZONE.get(thing, thing)
        away, at = self.in_view(exit_, "door"), self.in_view(zone, thing)
        if not away or not at:
            raise Failed(f"interrompi: {zone if away else exit_} non si raggiunge in {self.look()['loc']}")
        self.in_hand(thing)
        before = self.look()
        self.send("move {} {}".format(*at), "wait 2")
        self.click(*at)
        self.send("wait 3")
        now = self.look()
        if now["foot"] == before["foot"] or now["idle"]:
            raise Failed(f"interrompi: il personaggio non cammina verso {zone}, la prova non vale")
        self.click(*away)

    def save(self, slot, name=None):
        name = re.sub(r"[^a-zA-Z0-9-]+", "-", name or f"capitolo-{slot}")
        self.send(f"save {slot} {name}")
        if self.read("PLAY ANSWER ") != "done":
            raise Failed(f"salvataggio {slot} non riuscito")

    def resume(self, slot):
        self.send(f"load {slot}", "wait 20")
        self.settle()

    def do(self, step):
        a, arg, start = step.verb, [x.lower() for x in step.args], (self.now or {}).get("loc")
        said = [(q.lower(), n, maybe) for q, n, maybe in step.answers]
        self.optional, answers = [x for x in said if x[2]], [x for x in said if not x[2]]
        own = getattr(self, "do_" + a.replace("-", "_"), None)
        if own:
            if own(step) == "over":                 # the game has closed by itself, as it should
                self.over = True
                return
        elif a in self.ON_ZONE:
            self.act(arg[0], self.ON_ZONE[a], step)
        elif a == "clicca":
            self.act(arg[0], "-", step)
        elif a in ("vai", "entra"):
            self.act(arg[0], "door" if a == "vai" else "trap", step)
        elif a == "rientra":
            for _ in range(8):
                if not missing(step, self.state()):
                    break
                for x in arg:
                    self.act(x, "door", step)
                    self.settle()
        elif a == "usa":
            self.act(arg[1], arg[0], step)
        elif a == "combina":
            self.in_hand(arg[0])
            self.send("wait 2")
            self.in_hand(arg[1], on_character=True)
        elif a == "interrompi":
            self.interrupt(*arg)
        elif a == "salva":
            self.save(90, arg[0])
        lacks = self.settle(step, 240, answers)
        if lacks and a in ("vai", "entra") and self.now["loc"] == start:
            self.act(arg[0], "door" if a == "vai" else "trap", step)
            lacks = self.settle(step)
        if lacks:
            raise Failed(f"verifica falsa: {' '.join(lacks)}; {self.summary()}")
        if self.rooms and self.now["loc"] not in ("", "?") and not self.seen.get(self.now["loc"]):
            self.seen[self.now["loc"]] = name = f"{len([v for v in self.seen.values() if v]) + 1:03}-{self.now['loc']}.png"
            self.screenshot(os.path.join(self.out, name))

    def close(self):
        if self.p.poll() is None:
            try:
                self.send("quit")
                self.p.communicate(timeout=10)
            except (subprocess.TimeoutExpired, ValueError, OSError):
                self.p.kill()
        self.log.close()
