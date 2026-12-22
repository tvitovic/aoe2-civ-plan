"""Builds data/civs.json and img/ from the open aoe2techtree dataset (SiegeEngineers, MIT).

Run after a game patch:  python tools/build_data.py
"""
import concurrent.futures as cf, json, pathlib, re, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = "https://raw.githubusercontent.com/SiegeEngineers/aoe2techtree/master/"

# Unit lines: key, label, group, tiers (each tier = accepted unit ids, first match wins), extra techs that matter.
INF = [67, 68, 75, 74, 76, 77, 602, 875, 215]
INF_NO_GAMB = [67, 68, 75, 74, 76, 77, 215]
CAV = [67, 68, 75, 81, 82, 80, 435, 39]
ARCH = [199, 200, 201, 211, 212, 219, 437, 93, 47]
SKIRM = [199, 200, 201, 211, 212, 219, 93, 47]
HORSE_ARCH = ARCH + [435, 39, 436]
SIEGE = [377]
SHIP = [373, 375]
LINES = [
    ("militia", "Militia line", "Barracks", [[74], [75], [77], [473, 1793], [567, 1793]], INF),
    ("spear", "Spearman line", "Barracks", [[93], [358], [359]], INF_NO_GAMB),
    ("eagle", "Eagle line", "Barracks", [[751], [753], [752]], INF_NO_GAMB),
    ("champi", "Champi line", "Barracks", [[2550], [2552], [2554]], INF_NO_GAMB),
    ("firelancer", "Fire Lancer", "Barracks", [[1901], [1903]], INF_NO_GAMB),
    ("varangian", "Varangian Guard", "Barracks", [[2703], [2704]], INF_NO_GAMB),
    ("archer", "Archer line", "Archery Range", [[4], [24], [492]], ARCH),
    ("skirm", "Skirmisher line", "Archery Range", [[7], [6]], SKIRM),
    ("cavarcher", "Cavalry Archer", "Archery Range", [[39], [474]], HORSE_ARCH),
    ("mxbow", "Mounted Crossbowman", "Archery Range", [[2700], [2701]], HORSE_ARCH),
    ("elearcher", "Elephant Archer", "Archery Range", [[873], [875]], HORSE_ARCH),
    ("slinger", "Slinger", "Archery Range", [[185]], [199, 200, 201, 211, 212, 219, 93]),
    ("handcannon", "Hand Cannoneer", "Archery Range", [[5]], [211, 212, 219]),
    ("scout", "Scout line", "Stable", [[448], [546], [441, 1707]], CAV),
    ("knight", "Knight line", "Stable", [[38], [283], [569, 1813]], CAV),
    ("camel", "Camel line", "Stable", [[329], [330]], CAV),
    ("lancer", "Steppe Lancer", "Stable", [[1370], [1372]], CAV),
    ("heiguang", "Hei Guang Cavalry", "Stable", [[1944], [1946]], CAV),
    ("shrivamsha", "Shrivamsha Rider", "Stable", [[1751], [1753]], CAV),
    ("elephant", "Battle Elephant", "Stable", [[1132], [1134]], CAV),
    ("ram", "Ram line", "Siege Workshop", [[1258], [422], [548]], SIEGE),
    ("armele", "Armored Elephant", "Siege Workshop", [[1744], [1746]], SIEGE),
    ("mangonel", "Mangonel line", "Siege Workshop", [[280], [550], [588]], SIEGE),
    ("rocket", "Rocket Cart", "Siege Workshop", [[1904], [1907]], SIEGE),
    ("scorpion", "Scorpion line", "Siege Workshop", [[279], [542]], SIEGE),
    ("bbc", "Bombard Cannon", "Siege Workshop", [[36]], SIEGE),
    ("trac", "Traction Trebuchet", "Siege Workshop", [[1942]], SIEGE),
    ("treb", "Trebuchet", "Siege Workshop", [[331]], SIEGE),
    ("galley", "Galley line", "Dock", [[539], [21], [442]], SHIP),
    ("fire", "Fire line", "Dock", [[1103], [529], [532]], SHIP),
    ("demo", "Demo line", "Dock", [[1104], [527], [528]], SHIP),
    ("hulk", "Hulk line", "Dock", [[2626], [2627], [2628]], SHIP),
    ("longship", "Longship", "Dock", [[250], [533]], SHIP),
    ("cannon", "Cannon Galleon", "Dock", [[420], [691]], SHIP),
    ("dromon", "Dromon", "Dock", [[1795]], SHIP),
    ("louchuan", "Lou Chuan", "Dock", [[1948]], SHIP),
    ("catgal", "Catapult Galleon", "Dock", [[2633]], SHIP),
]
# Top units that replace the normal last tier: shown as a bonus tier when the civ has them.
EXTRA_TOP = {"camel": 207, "skirm": 1155, "bbc": 1709}
# Unique units: elite id -> base id is found by name ("Elite X" / "E. X"); class decides which techs matter.
UU_CLASS = {
    "Infantry": INF_NO_GAMB, "Foot Archer": ARCH, "Cavalry": CAV, "Mounted Archer": HORSE_ARCH, "Skirmisher": SKIRM,
    "Mounted Skirmisher": HORSE_ARCH, "Ranged Mounted Unit": HORSE_ARCH, "Warship": SHIP,
    "Foot Gunner": [211, 212, 219], "Mounted Gunner": [211, 212, 219, 435, 39], "Siege Cavalry": [377, 435, 39],
    "Gunpowder Unit": [211, 212, 219], "Siege Gunpowder Unit": SIEGE, "Siege Weapon": SIEGE,
}
# Unique units that are not a main army choice (ships, heroes and units already shown as a line are left out too).
NOT_MAIN = {"Missionary", "Flaming Camel", "Camel Scout"}
LINE_IDS = {u for l in LINES for t in l[3] for u in t} | set(EXTRA_TOP.values())
BLACKSMITH = [
    ("Melee attack", [67, 68, 75]), ("Infantry armor", [74, 76, 77]), ("Cavalry armor", [81, 82, 80]),
    ("Archer attack", [199, 200, 201]), ("Archer armor", [211, 212, 219]),
]
GROUPS = [
    ("Barracks", [602, 875, 215]), ("Archery Range", [437, 436]), ("Stable", [435, 39]),
    ("Economy", [22, 202, 203, 221, 14, 13, 12, 55, 182, 278, 279, 213, 249]),
    ("University", [93, 47, 377, 50, 51, 54, 608, 322, 380]),
    ("Defenses", [140, 63, 64, 194, 379]),
    ("Castle", [321, 315, 408]),
    ("Monastery", [316, 319, 231, 252, 439, 233, 230, 438, 441, 45, 46]),
    ("Market", [23, 17, 48, 15]),
    ("Dock", [374, 375, 373, 65, 907, 908, 909, 910]),
]
# Which unit lines a bonus text talks about. Longer names first: a matched name is removed before the next is tried.
_INF = ["militia", "spear", "eagle", "champi", "firelancer", "varangian"]
_STABLE = ["scout", "knight", "camel", "lancer", "heiguang", "shrivamsha", "elephant"]
_HA = ["cavarcher", "mxbow", "elearcher"]
_SIEGE = ["ram", "armele", "mangonel", "rocket", "scorpion", "bbc", "trac", "treb"]
# "@..." keys stand for unique units, by class.
UU_KEYS = {
    "Infantry": ["@inf"], "Foot Archer": ["@foot"], "Skirmisher": ["@foot"], "Cavalry": ["@cav"], "Mounted Archer": ["@cav", "@ha"],
    "Mounted Skirmisher": ["@cav"], "Ranged Mounted Unit": ["@cav"], "Mounted Gunner": ["@cav", "@gun"], "Foot Gunner": ["@foot", "@gun"],
    "Gunpowder Unit": ["@foot", "@gun"], "Siege Gunpowder Unit": ["@gun", "@siege"], "Siege Weapon": ["@siege"], "Siege Cavalry": ["@cav", "@siege"],
}
UU_EXTRA = {"Camel Archer": ["@camel"], "Mameluke": ["@camel"], "War Elephant": ["@ele"], "Ballista Elephant": ["@ele"]}
SUBJECTS = [
    (r"Spearman- and Militia-line", ["spear", "militia"]), (r"Militia-line", ["militia"]), (r"Spearman-(line)?", ["spear"]),
    (r"Eagle Warriors", ["eagle"]), (r"Champi Warriors", ["champi"]), (r"Fire Lancers", ["firelancer"]), (r"Varangian Guards", ["varangian"]),
    (r"Hei Guang Cavalry", ["heiguang"]), (r"Scout Cavalry-line", ["scout"]), (r"Knight-line", ["knight"]), (r"Steppe Lancers", ["lancer"]),
    (r"Camel (Units|Riders|(?=and Elephant))", ["camel", "@camel"]), (r"Battle Elephants", ["elephant"]), (r"Elephant Archers", ["elearcher"]),
    (r"Elephant Units", ["elephant", "elearcher", "@ele"]), (r"Cavalry Archers", ["cavarcher"]), (r"Mounted Crossbowmen", ["mxbow"]),
    (r"Mounted Archers", _HA + ["@ha"]), (r"Mounted Units", _STABLE + _HA + ["@cav"]), (r"Stable Units", _STABLE), (r"Cavalry", _STABLE + ["@cav"]),
    (r"Archery Range Units", ["archer", "skirm", "slinger", "handcannon"] + _HA), (r"Archer-line", ["archer"]), (r"Foot Archers", ["archer", "@foot"]),
    (r"Skirmisher(s|-line)", ["skirm"]), (r"Slingers", ["slinger"]), (r"Hand Cannoneers", ["handcannon"]), (r"Gunpowder Units", ["handcannon", "bbc", "@gun"]),
    (r"Ranged Soldiers", ["archer", "skirm", "slinger", "handcannon", "@foot"]), (r"Barracks Units", _INF), (r"Infantry", _INF + ["@inf"]),
    (r"Foot Soldiers", _INF + ["archer", "skirm", "slinger", "handcannon", "@inf", "@foot"]),
    (r"Siege Weapons", _SIEGE + ["@siege"]), (r"Siege Workshop Units", [k for k in _SIEGE if k != "treb"]), (r"Scorpions", ["scorpion"]),
    (r"Mangonel-line", ["mangonel"]), (r"Rocket Carts", ["rocket"]), (r"Bombard Cannons", ["bbc"]), (r"Traction Trebuchets", ["trac"]),
    (r"Trebuchets", ["treb"]),
]
# Things that do not make the unit itself better or cheaper.
NOT_A_BOOST = re.compile(r"line of sight|\btrain|\bupgrades?\b(?! effects)|technolog|work \+|available|population|vs\. buildings|Villagers affected|\bheals? |garrison", re.I)
EFFECT = re.compile(r"(\+\d|-\d|costs? |gold cost|attacks? |attacking|moves? |regenerates? |deals? |fires? |receives? |reflects? |gains? |armor upgrade effects|no minimum range|generates? )")

# Smaller benefits: faster production, sight, damage to buildings. The app gives them less weight.
BUILDING = {"Barracks": _INF, "Stables": _STABLE, "Archery Ranges": ["archer", "skirm", "slinger", "handcannon"] + _HA,
            "Siege Workshops": [k for k in _SIEGE if k != "treb"]}
SMALL = [(r"\btrain(?: and upgrade)? (\+\d+%) faster", r"trains \1 faster"), (r"(\+\d+) line of sight", r"\1 line of sight"),
         (r"(\+\d+ attack) vs\. buildings", r"\1 vs. buildings")]

# Bonuses the text rules cannot read. Checked: a changed wording after a patch prints a warning.
MANUAL_BOOSTS = {
    "Armenians": [("Spearman- and Militia-line upgrades", ["spear", "militia"], "early upgrades")],
    "Berbers": [("Team Castles work +25% faster", ["Camel Archer"], "trains +25% faster")],
    "Bohemians": [("Chemistry and Hand Cannoneer available in Castle Age", ["handcannon"], "early (Castle Age)")],
    "Bulgarians": [("Militia-line upgrades free", ["militia"], "free upgrades")],
    "Burgundians": [("Stable technologies cost -50%", _STABLE, "cheaper upgrades"), ("Cavalier upgrade available in Castle Age", ["knight"], "early Cavalier")],
    "Danes": [("Barracks and Siege Workshop upgrades cost -66% gold", _INF + _SIEGE, "cheaper upgrades")],
    "Dravidians": [("Barracks technologies cost -50%", _INF, "cheaper upgrades")],
    "Goths": [("Huskarls can be trained at Barracks", ["Huskarl"], "from Barracks"), ("Barracks work +100% faster", ["Huskarl"], "trains +100% faster")],
    "Huns": [("Tarkans can be trained at Stables", ["Tarkan"], "from Stables")],
    "Koreans": [("Archer armor and tower upgrades free", ["archer", "skirm", "handcannon", "cavarcher", "@foot", "@ha"], "free armor upgrades")],
    "Magyars": [("Melee attack upgrades free", _INF + _STABLE + ["@inf", "@cav"], "free attack upgrades")],
    "Malay": [("Infantry armor upgrades free", _INF + ["@inf"], "free armor upgrades")],
    "Mapuche": [("Team Castle Unique Units and Bolas Riders cost -15%", ["Kona"], "-15% cost")],
    "Poles": [("Bloodlines and Scout Cavalry-line upgrades cost -50% food", ["scout"], "cheaper upgrades")],
    "Tatars": [("Thumb Ring, Parthian Tactics free", ["cavarcher", "archer"], "free Thumb Ring")],
    "Tupi": [("Archery Range and Barracks upgrades cost -50% food", _INF + ["archer", "skirm", "slinger", "handcannon"], "cheaper upgrades")],
    "Mongols": [("Cavalry Archers attack +25% faster", ["Mangudai"], "+25% attack speed")],  # the bonus also covers Mangudai
    "Jurchens": [("Siege Engineers available in Castle Age", _SIEGE, "early Siege Engineers"),
                 ("Rocket Carts, Grenadiers and Lou Chuans detonate", ["rocket", "Grenadier"], "extra explosions")],
    "Ethiopians": [("Siege Workshop Units' blast radius increased", ["ram", "mangonel"], "bigger blast radius")],
    "Khitans": [("Melee attack upgrade effects are doubled", _INF + _STABLE + ["@inf"], "melee upgrades doubled")],
    "Varangians": [("Bloodlines and Caravan effects +50%", _STABLE + _HA + ["@cav"], "Bloodlines +50%")],
    "Lithuanians": [("Each garrisoned Relic provides +1 attack to Knight-line", ["knight"], "+1 attack per Relic (max +4)")],
    "Romans": [("Militia-line, Knight-line, and Centurions train +50% faster and receive a charge attack", ["militia", "knight", "Centurion"], "charge attack")],
    "Turks": [("Scout Cavalry-line +1 pierce armor and upgrades free", ["scout"], "+1 pierce armor"), ("Scout Cavalry-line +1 pierce armor and upgrades free", ["scout"], "free upgrades")],
}

# Shorter wording, so a boost fits next to a unit icon on a phone.
SHORTER = [
    (r"cost -5% per Town Center or Castle controlled", "up to -20% cost"), (r"^costs? (-[\d/]+%)(.*)", r"\1\2 cost"),
    (r"(-[\d/]+%) (gold|wood) cost", r"\1 \2"), (r"^attacks? (\+\d+%) faster( and generate.*)?", r"\1 attack speed"),
    (r"^moves? (.+) faster", r"\1 speed"), (r"\+(\d) melee/\+(\d) pierce armor", r"+\1/+\2 armor"),
    (r"^regenerates? (.+) HP per minute", r"\1 HP/min regen"), (r"^regenerates HP in combat", "HP regen in combat"),
    (r"^receive -(\d+%) bonus damage", r"-\1 bonus damage taken"), (r"^receive -3 damage from Mounted Units", "-3 damage from Mounted"),
    (r"^reflect 25% melee damage.*", "reflect 25% melee"), (r"^gain additional armor when massed", "more armor in groups"),
    (r"^gain additional HP when near each other", "more HP in groups"), (r"^deal more damage as they lose HP", "stronger at low HP"),
    (r"^deals? (trample|poison) damage", r"\1 damage"), (r"^deals? (\+[\d/]+% bonus damage)", r"\1"),
    (r"^fires? (an )?additional projectiles?", "extra projectile"), (r"^fire more accurately at moving targets", "more accurate"),
    (r"^deals? (.*)pass through damage", r"\1pass-through damage"), (r"^armor upgrade effects are doubled", "armor upgrades doubled"),
    (r"^attacks ignore armor", "ignore armor"), (r"^generate \+3 gold when defeating.*", "+3 gold per kill"),
    (r"^deal fire damage to ships and buildings", "fire damage vs. buildings"), (r", fire additional projectiles", ", extra projectiles"),
]

PASTURE = {14: 1014, 13: 1013, 12: 1012}  # Khitans use Pastures instead of Farms

ECO = re.compile(r"villager|forager|shepherd|hunt|lumber|miner|mining|farm|mill|fisher|fishing|fish trap|gather|town center|livestock|"
                 r"economic|start with|receive .*(wood|gold|food)|advancing|houses?\b|builders|settlement|market|trade|relic|"
                 r"resources|population space|loot|caravan|feitoria|folwark|pasture|mule cart|guilds|wheelbarrow|loom|meat|sheep|foraging|gold sources|technologies cost -5/10|fervor and sanctity|provide \+55 food|buildings cost -15% wood|no buildings required", re.I)
MIL_FIRST = re.compile(r"each garrisoned relic|villagers affected by infantry|bloodlines and caravan|villagers regenerate|"
                       r"enemy town centers|town centers \+10 garrison|foot soldiers cost|first fortified church|"
                       r"settlements can train|mounted units generate|varangian guards attack|town centers \+3 range", re.I)


def subjects(who, uu_names=()):
    """Line keys and unique unit names a phrase is about."""
    skip = " ".join(re.findall(r"except ([^)]*)\)", who))
    who, keys = re.sub(r"\([^)]*\)", "", who), []
    for n in uu_names:
        if re.search(n[:-3] + "(man|men)s?" if n.endswith("man") else n, who, re.I):
            keys.append(n)
    for pat, ks in SUBJECTS:
        if re.search(pat, who, re.I):
            who = re.sub(pat, "", who, flags=re.I)
            keys += [k for k in ks if k not in keys]
    drop = {k for pat, ks in SUBJECTS if re.search(pat, skip, re.I) for k in ks}
    return [k for k in keys if k not in drop]


def small_boosts(text, uu_names=()):
    out, last = [], []
    if m := re.match(r"(Barracks|Stables|Archery Ranges|Siege Workshops) work (\+\d+%) faster", text):
        return [(BUILDING[m[1]], f"trains {m[2]} faster")]
    for clause in re.split(r";\s*", text):
        for pat, eff in SMALL:
            if m := re.search(pat, clause):
                keys = subjects(clause[:m.start()], uu_names) or (last if not clause[:m.start()].strip() else [])
                if keys: out.append((keys, m.expand(eff)))
        last = subjects(clause, uu_names) or last
    return out


def boosts(text, uu_names=()):
    """[(line keys, short effect)] for one bonus, e.g. 'Mounted Units +20% HP starting in Feudal Age' -> '+20% HP'."""
    out = []
    for clause in re.split(r";\s*", text):
        if NOT_A_BOOST.search(clause):
            continue
        m = EFFECT.search(re.sub(r"\([^)]*\)", lambda x: " " * len(x.group()), clause))
        if not m:
            continue
        keys, eff = subjects(clause[:m.start()], uu_names), clause[m.start():]
        eff = re.sub(r"\s*\([^)]*\)| and are .*", "", eff)
        eff = re.sub(r"gold cost (is )?replaced by additional \w+ cost", "no gold cost", eff)
        eff = re.sub(r"\s+(starting )?in (Dark|Feudal|Castle|Imperial)[/\w ]*Age$", "", eff).strip()
        for a, b in SHORTER:
            eff = re.sub(a, b, eff)
        if keys:
            out.append((keys, eff))
    return out


def get(path, binary=False):
    with urllib.request.urlopen(RAW + path, timeout=30) as r:
        b = r.read()
    return b if binary else json.loads(b)


def main():
    d, s = get("data/data.json"), get("data/locales/en/strings.json")
    D = d["data"]

    def name(kind, i):
        L = int(D[kind][str(i)]["LanguageNameId"])
        off = {"Tech": 10000, "Unit": 9000}[kind]
        n = s.get(str(L + off)) or s[str(L)]
        n = re.sub(r"(?<=[a-z])- (?=[a-z])", "", re.sub(r"\s*<br>\s*", " ", n)).strip()
        return re.sub(r"^E\. ", "Elite ", re.sub(r"^H\. ", "Heavy ", n))

    def parse_help(text):
        text = re.sub(r"/\s*<br>\s*", "/", text)
        text = re.sub(r"<br>\s*", "\n", text)
        sec, out = "type", {"type": "", "bonuses": [], "units": "", "techs": [], "team": ""}
        for ln in (re.sub(r"<.*?>", "", x).strip() for x in text.split("\n")):
            if not ln:
                continue
            if re.match(r"Unique Units?:", ln): sec = "units"; continue
            if re.match(r"Unique Techs?:", ln): sec = "techs"; continue
            if re.match(r"Team Bonus", ln): sec = "team"; continue
            bullet = re.match(r"^[^\w+\-(]\s*", ln)
            body = ln[bullet.end():] if bullet else ln
            if sec == "type" and not bullet: out["type"] = body
            elif sec in ("type", "techs"):
                key = "bonuses" if sec == "type" else "techs"
                if bullet: out[key].append(body)
                else: out[key][-1] += " " + body
            else: out[sec] = (out[sec] + " " + body).strip()
        return out

    names, used_u, used_t = {}, set(), set()
    civs = {}
    with cf.ThreadPoolExecutor(8) as ex:  # per-civ trees: icon numbers and a second source for availability
        trees = dict(zip(d["civs"], ex.map(lambda c: get(f"data/trees/{c.upper()}.json"), d["civs"])))
    pic = {"Unit": {}, "Tech": {}}
    for civ, tree in trees.items():
        for n in tree["units_techs"]:
            if n["use_type"] not in pic: continue
            pic[n["use_type"]].setdefault(n["node_id"], n["picture_index"])
            listed = n["node_id"] in d["civs"][civ][n["use_type"]]
            if listed == (n["node_status"] == "NotAvailable"):
                print("sources disagree:", civ, n["name"], n["node_status"], file=sys.stderr)
    for civ, v in sorted(d["civs"].items()):
        units, techs = set(v["Unit"]), set(v["Tech"])
        h = parse_help(s[str(v["help_string_id"])])
        bonuses = [{"t": b, "eco": bool(ECO.search(b)) and not MIL_FIRST.search(b)} for b in h["bonuses"]]

        lines = []
        for key, label, group, tiers, need in LINES:
            got = [next((u for u in t if u in units), None) for t in tiers]
            if got[0] is None:
                continue
            top = [u for u in got if u][-1]
            extra = EXTRA_TOP.get(key)
            if extra in units:
                top = extra
            missing_tiers = [t[0] for t, g in zip(tiers, got) if g is None]
            lines.append({"k": key, "g": group, "top": top, "tiers": len(tiers), "have": sum(g is not None for g in got),
                          "noU": missing_tiers, "noT": [t for t in need if t not in techs]})
            if not D["Unit"][str(top)]["Cost"].get("Gold"):
                lines[-1]["trash"] = 1
            used_u.add(top); used_u.update(missing_tiers); used_t.update(need)
        uus = []
        for nm, cls in re.findall(r"([^,(]+?)\s*\(([^)]+)\)", h["units"]):
            nm = nm.strip()
            ids = [u for u in units if name("Unit", u) in (nm, "Elite " + nm) or name("Unit", u) == nm + " (Ranged)"]
            base = [u for u in ids if not name("Unit", u).startswith("Elite")]
            uid = min(base) if base else None
            need = UU_CLASS.get(cls, [])
            uu = {"id": uid, "n": nm, "c": cls, "noT": [t for t in need if t not in techs]}
            if uid not in LINE_IDS and nm not in NOT_MAIN and cls not in ("Warship", "Hero"):
                uu["main"] = 1
                if cls not in UU_CLASS: print("unknown unique unit class:", civ, nm, cls, file=sys.stderr)
            if uid and not D["Unit"][str(uid)]["Cost"].get("Gold"):
                uu["trash"] = 1
            uus.append(uu)
            if uid: used_u.add(uid)
            else: print("no unit id:", civ, nm, file=sys.stderr)
        uts = [dict(zip(("n", "t"), m.groups())) if (m := re.match(r"(.+?)\s*\((.+)\)$", x)) else {"n": x, "t": ""} for x in h["techs"]]
        have = lambda t: (PASTURE[t] if t in PASTURE and 1012 in techs else t) in techs
        no = [t for _, g in BLACKSMITH + GROUPS for t in g if not have(t)]
        texts = h["bonuses"] + [t["t"] for t in uts]
        own = [u["n"] for u in uus]
        found = [b for text in texts for b in boosts(text, own) + small_boosts(text, own)]
        for u in uus:
            u["k"] = [u["n"], *UU_KEYS.get(u["c"], []), *UU_EXTRA.get(u["n"], [])]
        for start, keys, eff in MANUAL_BOOSTS.get(civ, []):
            if any(t.startswith(start) for t in texts): found.append((keys, eff))
            else: print("manual boost no longer matches:", civ, start, file=sys.stderr)
        if found:
            for keys, eff in found:
                for l in lines:
                    if l["k"] in keys and eff not in l.setdefault("up", []):
                        l["up"].append(eff)
                for u in uus:
                    if set(u["k"]) & set(keys) and eff not in u.setdefault("up", []):
                        u["up"].append(eff)
        for x in lines + uus:  # drop the empty lists setdefault left behind
            if not x.get("up"): x.pop("up", None)
        civs[v["name_string_id"] and civ.lower()] = {
            "name": s[str(v["name_string_id"])], "type": h["type"].replace(" civilization", ""), "bonuses": bonuses,
            "uu": uus, "ut": uts, "team": h["team"], "tb": [{"k": k, "t": e} for k, e in boosts(h["team"]) + small_boosts(h["team"])]
            + ([{"k": ["scorpion"], "t": "less minimum range"}] if h["team"].startswith("Scorpions minimum range") else []), "lines": lines, "no": no,
        }
    for _, g in BLACKSMITH + GROUPS:
        used_t.update(g)
    out = {
        "source": "https://github.com/SiegeEngineers/aoe2techtree",
        "units": {str(u): name("Unit", u) for u in sorted(used_u)},
        "techs": {str(t): name("Tech", t) for t in sorted(used_t)},
        "lines": {k: {"n": lab, "g": g} for k, lab, g, _, _ in LINES},
        "blacksmith": BLACKSMITH, "groups": GROUPS, "civs": civs,
    }
    (ROOT / "data/civs.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    bs = {t for _, g in BLACKSMITH for t in g}
    jobs = [(f"img/Unit/{pic['Unit'][u]}.png", f"img/unit/{u}.png") for u in used_u if u in pic["Unit"]] \
        + [(f"img/Tech/{pic['Tech'][t]}.png", f"img/tech/{t}.png") for t in bs] \
        + [(f"img/Civs/{c}.png", f"img/civ/{c}.png") for c in civs]

    def fetch(j):
        dst = ROOT / j[1]
        if dst.exists():
            return None
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            dst.write_bytes(get(j[0], True))
        except Exception as e:
            return f"{j[0]}: {e}"
    with cf.ThreadPoolExecutor(8) as ex:
        for err in filter(None, ex.map(fetch, jobs)):
            print("image missing:", err, file=sys.stderr)
    print(len(civs), "civs,", (ROOT / "data/civs.json").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
