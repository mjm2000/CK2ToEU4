"""Reading a converted Europa Universalis IV mod, together with the game under it."""
import collections, re
from pathlib import Path

from shared import Problem, as_date, read, read_digest, settings, tree, values, walk, year

TEXTS = "history_scripts"  # the name of all files that history.py adds
PICTURES = """ACCUSATION ADVISOR ANGRY_MOB ASSASSINATION BATTLE BIG_BOOK BORDER_TENSION CITY_VIEW CIVIL_WAR CONQUEST COURT DEATH_OF_HEIR DIPLOMACY
ECONOMY FAMINE FEAST FORT GENERALS_DISCUSSING HARBOUR LAND_MILITARY MERCHANTS_TALKING MILITARY_CAMP NAVAL_MILITARY NOBLE_ESTATE RELIGION REVOLUTION
SIEGE SPY STREET_SPEECH TOURNAMENT UNIVERSITY VILLAGE_BURNING WOUNDED_SOLDIERS""".split()
LANGUAGES = "english french german spanish".split()


def find_eu4():
    folder = settings().get("EU4directory")
    choices = [Path(folder)] if folder else []
    choices += [Path.home() / ".local/share/Steam/steamapps/common/Europa Universalis IV",
                Path("C:/Program Files (x86)/Steam/steamapps/common/Europa Universalis IV")]
    found = next((p for p in choices if (p / "missions").is_dir()), None)
    if not found:
        raise Problem("Cannot find Europa Universalis IV. Run this next to the converter's configuration.txt.")
    return found


FAITHS = {  # words for the built-in texts, by group of religions
    "christian": {"temple": "cathedral", "priest": "bishop", "priests": "bishops", "schools": "monasteries", "village": "churches", "confidant": "confessor"},
    "muslim": {"temple": "great mosque", "priest": "chief judge", "priests": "judges", "schools": "schools of law", "village": "mosques", "confidant": "teacher"}}
OTHER_FAITH = {"temple": "great temple", "priest": "high priest", "priests": "priests", "schools": "temples", "village": "temples", "confidant": "wife"}


def history(items, start):
    """The facts of a history file on the first day of the game, as [(key, value)]"""
    now = [(k, v) for k, v in items if not re.fullmatch(r"\d+\.\d+\.\d+", k or "")]
    dated = [(as_date(k), v) for k, v in items if re.fullmatch(r"\d+\.\d+\.\d+", k or "") and isinstance(v, list)]
    for when, what in sorted(dated, key=lambda d: d[0]):
        if when <= start:
            now += what
    return now


class Mod:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.digest = read_digest(self.folder)
        self.eu4 = find_eu4()
        self.first_day = as_date(self.digest["start_date"])
        self.start = year(self.digest["start_date"])
        self.shift = self.start - year(self.digest["save_date"])  # EU4 may begin in another year than the one in which the save ends
        self.text = {}
        for place in (self.eu4, self.folder):
            for path in sorted((place / "localisation").glob("**/*l_english.yml")):
                self.text.update(re.findall(r'^\s*([^\s:#]+):\d*\s*"(.*)"', read(path), re.M))
        self.tags = {tag for path in self.files("common/country_tags") for tag in re.findall(r'^\s*([A-Z][A-Z0-9]{2})\s*=\s*"', read(path), re.M)}
        self.owner, self.cores, self.lands, self.development = {}, collections.defaultdict(set), collections.defaultdict(list), collections.Counter()
        self.names, self.claimed = {}, collections.defaultdict(set)  # claimed: province: tags with a permanent claim
        for path in self.files("history/provinces"):
            number = re.match(r"\s*(\d+)", path.name)
            if not number:
                continue
            number, facts = int(number[1]), history(tree(read(path)), self.first_day)
            for key, value in facts:
                if key == "owner":
                    self.owner[number] = value
                elif key == "capital":
                    self.names[number] = value
                elif key == "add_core":
                    self.cores[number].add(value)
                elif key == "remove_core":
                    self.cores[number].discard(value)
                elif key == "add_permanent_claim":
                    self.claimed[number].add(value)
            numbers = values(facts)
            self.development[number] = sum(int(float(numbers.get(k, 0))) for k in ("base_tax", "base_production", "base_manpower"))
        for province, tag in self.owner.items():
            self.lands[tag].append(province)
        self.title = {tag: title for tag, title in self.digest["countries"].items() if tag in self.lands}  # countries that come from CK2
        self.tag_of = {title: tag for tag, title in self.title.items()}
        self.capitals, self.republics, self.religion, self.culture = {}, set(), {}, {}
        for path in self.files("history/countries"):
            facts = values(history(tree(read(path)), self.first_day))
            if facts.get("capital", "").isdigit():
                self.capitals[path.name[:3]] = int(facts["capital"])
            self.religion[path.name[:3]], self.culture[path.name[:3]] = facts.get("religion"), facts.get("primary_culture")
            if facts.get("government") != "monarchy":
                self.republics.add(path.name[:3])
        self.overlord, self.allies = {}, collections.defaultdict(set)
        for path in self.files("history/diplomacy"):
            for kind, treaty in tree(read(path)):
                facts = values(treaty) if isinstance(treaty, list) else {}
                first, second = facts.get("first") or facts.get("overlord"), facts.get("second") or facts.get("subject")
                if not (first in self.lands and second in self.lands and as_date(facts.get("start_date", "1.1.1")) <= self.first_day
                        < as_date(facts.get("end_date", "9999.1.1"))):
                    continue
                if kind in ("vassal", "union", "march", "dependency"):
                    self.overlord[second] = first
                elif kind in ("alliance", "royal_marriage"):
                    self.allies[first].add(second)
                    self.allies[second].add(first)
        self.pictures = PICTURES
        self.near = None

    def files(self, folder):
        """The game's files with the mod's over them. A folder that the mod replaces whole comes from the mod alone."""
        replaced = {p for path in (self.folder, self.folder.parent / (self.folder.name + ".mod")) for file in ([path / "descriptor.mod"] if path.is_dir() else [path])
                    if file.exists() for p in (q.rstrip('/') for q in re.findall(r'replace_path\s*=\s*"([^"]+)"', read(file)))}
        found = {} if folder in replaced else {p.name: p for p in (self.eu4 / folder).glob("*.txt")}
        found.update({p.name: p for p in (self.folder / folder).glob("*.txt")})
        if folder == "history/provinces":  # the same province can have another file name in the mod
            numbered = {}
            for name, path in found.items():
                key = (re.match(r"\s*(\d+)", name) or [name, name])[1]
                if key not in numbered or path.is_relative_to(self.folder):
                    numbered[key] = path
            return list(numbered.values())
        return [found[name] for name in sorted(found)]

    def exists(self, tag):
        return f"exists = {tag}"

    def weight(self, tag):
        return sum(self.development[p] for p in self.lands.get(tag, ()))

    def name(self, tag):
        return self.text.get(tag) or self.digest["titles"].get(self.digest["countries"].get(tag, ""), tag)

    def adjective(self, tag):
        # Countries without an adjective of their own get "Lombardy's" from the converter.
        return self.text.get(f"{tag}_ADJ", "").removesuffix("'s") or self.name(tag)

    def province(self, number):
        return self.text.get(f"PROV{number}") or self.names.get(number, f"province {number}")

    def capital(self, tag):
        capital = self.capitals.get(tag)
        return capital if self.owner.get(capital) == tag else max(self.lands.get(tag) or [None], key=lambda p: self.development[p])

    def faith(self, tag):
        """What the temples and priests of a country are called"""
        if not hasattr(self, "groups"):
            self.groups = {name: group for path in self.files("common/religions") for group, religions in tree(read(path)) if isinstance(religions, list)
                           for name, facts in religions if isinstance(facts, list)}
        return FAITHS.get(self.groups.get(self.religion.get(tag)), OTHER_FAITH)

    def largest(self, count):
        """The independent countries that come from the save"""
        living = [t for t in self.title if t not in self.overlord and t in self.tags]
        return sorted(living, key=lambda t: (-self.weight(t), t))[:count]

    def neighbours(self):
        """{country: {other countries}} that hold land in the same area"""
        if self.near is None:
            self.near = collections.defaultdict(set)
            for path in self.files("map"):
                if path.name != "area.txt":
                    continue
                for _, area in tree(read(path)):
                    inside = {self.owner.get(int(v)) for k, v in (area if isinstance(area, list) else []) if k is None and isinstance(v, str) and v.isdigit()} - {None}
                    for tag in inside:
                        self.near[tag] |= inside - {tag}
        return self.near

    def own_series(self, tag):
        """{slot: rows that the country's own missions fill}. General missions go away by themselves where others are."""
        if not hasattr(self, "series"):
            self.series = []
            triggers = {name: list(walk(block)) for path in self.files("common/scripted_triggers") for name, block in tree(read(path)) if isinstance(block, list)}
            self.culture_group = {name: group for path in self.files("common/cultures") for group, cultures in tree(read(path)) if isinstance(cultures, list)
                                  for name, facts in cultures if isinstance(facts, list)}

            def whom(items, seen=()):  # what a condition asks of the country, also inside of the conditions that it is made of
                for key, value in items:
                    if key in ("tag", "was_tag", "primary_culture", "culture_group"):
                        yield value
                    elif key in triggers and key not in seen:
                        yield from whom(triggers[key], (*seen, key))

            for path in self.files("missions"):
                if path.stem == TEXTS:
                    continue
                for _, block in tree(read(path)):
                    facts = values(block) if isinstance(block, list) else {}
                    if facts.get("generic") == "yes" or "slot" not in facts:
                        continue
                    potential = next((v for k, v in block if k == "potential" and isinstance(v, list)), [])
                    row = depth = 0
                    for key, mission in block:
                        if isinstance(mission, list) and key not in ("potential", "potential_on_load"):
                            position = values(mission).get("position", "")
                            row = int(position) if position.isdigit() else row + 1  # one without a position comes below the one before it
                            depth = max(depth, row)
                    self.series.append((int(facts["slot"]), set(whom(walk(potential))), depth))
        rows = collections.Counter({slot: 0 for slot in range(1, 6)})
        own = {tag, self.culture.get(tag), self.culture_group.get(self.culture.get(tag))} - {None}
        for slot, asked, depth in self.series:
            if own & asked:
                rows[slot] = max(rows[slot], depth)
        return rows


def write_texts(mod, texts):
    """The same text for every language that the game has: it shows bare keys for a missing one."""
    for language in LANGUAGES:
        path = mod.folder / "localisation" / f"{TEXTS}_l_{language}.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"l_{language}:\n" + "".join(f' {key}:0 "{text}"\n' for key, text in texts), "utf-8-sig")
