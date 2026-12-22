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
}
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
PASTURE = {14: 1014, 13: 1013, 12: 1012}  # Khitans use Pastures instead of Farms

ECO = re.compile(r"villager|forager|shepherd|hunt|lumber|miner|mining|farm|mill|fisher|fishing|fish trap|gather|town center|livestock|"
                 r"economic|start with|receive .*(wood|gold|food)|advancing|houses?\b|builders|settlement|market|trade|relic|"
                 r"resources|population space|loot|caravan|feitoria|folwark|pasture|mule cart|guilds|wheelbarrow|loom|meat|sheep|foraging|gold sources|technologies cost -5/10|fervor and sanctity|provide \+55 food|buildings cost -15% wood|no buildings required", re.I)
MIL_FIRST = re.compile(r"each garrisoned relic|villagers affected by infantry|bloodlines and caravan|villagers regenerate|"
                       r"enemy town centers|town centers \+10 garrison|foot soldiers cost|first fortified church|"
                       r"settlements can train|mounted units generate|varangian guards attack|town centers \+3 range", re.I)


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
            used_u.add(top); used_u.update(missing_tiers); used_t.update(need)
        uus = []
        for nm, cls in re.findall(r"([^,(]+?)\s*\(([^)]+)\)", h["units"]):
            nm = nm.strip()
            ids = [u for u in units if name("Unit", u) in (nm, "Elite " + nm) or name("Unit", u) == nm + " (Ranged)"]
            base = [u for u in ids if not name("Unit", u).startswith("Elite")]
            uid = min(base) if base else None
            need = UU_CLASS.get(cls, [])
            uus.append({"id": uid, "n": nm, "c": cls, "noT": [t for t in need if t not in techs]})
            if uid: used_u.add(uid)
            else: print("no unit id:", civ, nm, file=sys.stderr)
        uts = [dict(zip(("n", "t"), m.groups())) if (m := re.match(r"(.+?)\s*\((.+)\)$", x)) else {"n": x, "t": ""} for x in h["techs"]]
        have = lambda t: (PASTURE[t] if t in PASTURE and 1012 in techs else t) in techs
        no = [t for _, g in BLACKSMITH + GROUPS for t in g if not have(t)]
        civs[v["name_string_id"] and civ.lower()] = {
            "name": s[str(v["name_string_id"])], "type": h["type"].replace(" civilization", ""), "bonuses": bonuses,
            "uu": uus, "ut": uts, "team": h["team"], "lines": lines, "no": no,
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
