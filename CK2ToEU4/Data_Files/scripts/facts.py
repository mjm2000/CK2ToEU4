"""What a country of the converted mod remembers of its Crusader Kings II game: rulers, wars, land once held."""
import collections, re
from pathlib import Path

from ck2save import TAKEN
from shared import as_date, plain, read, settings, year

STYLES = {"e": ("Emperor", "Empress"), "k": ("King", "Queen"), "d": ("Duke", "Duchess"), "c": ("Count", "Countess")}


def nicknames():
    """{nick_the_great: the Great} from the game, if it is there"""
    found, folder = {}, settings().get("CK2directory")
    for path in sorted(Path(folder).glob("localisation/*.csv")) if folder else ():
        found.update(re.findall(r"^(nick_\w+);([^;\n\[\$]+);", path.read_bytes().decode("cp1252", errors="replace"), re.M))
    return found


NICKS = {}


def nickname(key):
    if not NICKS:
        NICKS.update(nicknames() or {"": ""})
    known = NICKS.get(key)
    if not known and key.startswith("nick_the_"):
        known = "the " + key[9:].replace("_", " ").title()
    return plain(known) if known else ""


def roman(number):
    text = ""
    for value, letters in ((50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while number >= value:
            text, number = text + letters, number - value
    return text


class Facts:
    """The history of one country. The lines are what the prompt says about it, their ids are what events may refer to."""

    def __init__(self, mod, save, tag):
        self.mod, self.save, self.tag = mod, save, tag
        self.title = mod.digest["countries"].get(tag, "")
        self.lines, self.ids, self.countries = [], set(), {tag}
        self.rulers, self.wars, self.claims = [], [], {}  # claims: province: country that holds it
        self.enemies, self.why = collections.Counter(), {}  # why: province: how we once held it
        self.find_rulers()
        self.describe()
        self.find_wars()
        self.find_lands()
        self.greatest = max((r for r in self.rulers if not r["now"]), key=lambda r: r["score"], default=None)

    def add(self, kind, text):
        number = 1 + sum(i.startswith(kind) for i in self.ids)
        self.ids.add(f"{kind}{number}")
        self.lines.append(f"{kind}{number}: {text}")

    def when(self, date):
        """The year of a day of the save, counted as EU4 counts"""
        return (year(date) if isinstance(date, str) else date[0]) + self.mod.shift

    def country(self, tag):
        self.countries.add(tag)
        return f"{self.mod.name(tag)} [{tag}]"

    def land(self, title):
        """The name of a title's land"""
        provinces = self.mod.digest["counties"].get(title)
        return plain(self.mod.digest["titles"].get(title) or (self.mod.province(provinces[0]) if provinces else title[2:].replace("_", " ").title()))

    # ---- people

    def find_rulers(self):
        reigns = self.save.titles.get(self.title, {}).get("reigns", [])
        end = self.mod.digest["save_date"]
        merged = []
        for (when, who, _), following in zip(reigns, [r[0] for r in reigns[1:]] + [end]):
            if who == "0" or not self.save.person(who):
                continue
            if merged and merged[-1][0] == who:
                merged[-1][2] = following
            else:
                merged.append([who, when, following])
        same = collections.Counter()
        taken = collections.Counter()
        for war in self.save.takeovers():
            taken[war["winner"]] += len(war["titles"])
        for place, (who, start, end) in enumerate(merged):
            person = self.save.person(who)
            same[person.name] += 1
            nick = nickname(person.nick) if person.nick else ""
            count = f" {roman(same[person.name])}" if same[person.name] > 1 and not nick else ""
            years = as_date(end)[0] - as_date(start)[0]
            now = place == len(merged) - 1
            famous = 6 if re.search(r"great|conqueror|glorious|magnificent|victorious|lion|wise|holy", person.nick) else 0
            self.rulers.append({
                "id": who, "name": plain(f"{person.name}{count}{' ' + nick if nick else ''}"), "woman": person.woman, "from": self.when(start), "to": self.when(end),
                "years": years, "house": plain(self.mod.digest["dynasties"].get(person.dynasty, "")), "gains": taken[who], "now": now,
                "age": as_date(person.died)[0] - as_date(person.born)[0] if person.died and person.born else None,
                "score": (years / 6 + min(taken[who], 12) + famous) / (1 + max(0, len(merged) - place) / 12)})

    def styled(self, ruler):
        if self.tag in self.mod.republics or not self.title:
            return ruler["name"]
        return f"{STYLES.get(self.title[0], STYLES['d'])[ruler['woman']]} {ruler['name']}"

    def describe(self):
        mod, tag = self.mod, self.tag
        capital = mod.capital(tag)
        subjects = sorted((t for t, lord in mod.overlord.items() if lord == tag), key=mod.weight, reverse=True)[:8]
        allies = sorted(mod.allies[tag], key=mod.weight, reverse=True)[:5]
        self.lines.append(f"{mod.name(tag)} [{tag}], adjective {mod.adjective(tag)}, {'not a monarchy' if tag in mod.republics else 'a monarchy'}, capital in "
                          f"{mod.province(capital)}, {len(mod.lands[tag])} provinces, development {mod.weight(tag)}.")
        for title, others in (("Subjects", subjects), ("Allies and relatives by marriage", allies)):
            if others:
                self.lines.append(f"{title}: " + ", ".join(map(self.country, others)))
        houses = list(dict.fromkeys(r["house"] for r in self.rulers if r["house"]))
        if len(houses) > 1:
            self.lines.append("Houses that ruled, in this order: " + ", ".join(houses[-6:]))
        best = sorted((r for r in self.rulers if not r["now"]), key=lambda r: -r["score"])[:6] + [r for r in self.rulers if r["now"]]
        for r in sorted(best, key=lambda r: r["from"]):
            self.add("R", f"{self.styled(r)}{', of the house ' + r['house'] if r['house'] else ''}, " + (
                f"rules since {r['from']}" if r["now"] else f"ruled {r['from']}-{r['to']}") + (
                f", took land in war {r['gains']} times" if r["gains"] else "") + (f", died aged {r['age']}" if r["age"] and not r["now"] else ""))

    # ---- wars

    def realm(self, who, date):
        """(tag or None, how to call somebody) on a day of the past"""
        held = self.save.titles_of(who, date)
        for title in held:
            if title in self.mod.tag_of:
                return self.mod.tag_of[title], self.mod.name(self.mod.tag_of[title])
        person = self.save.person(who)
        name = plain(person.name) if person and person.name else "a forgotten lord"
        if held and "_dyn_" in held[0]:  # the title that the game makes for rebels
            return None, f"the rebels of {name}"
        return None, f"{STYLES[held[0][0]][person.woman]} {name} of {self.land(held[0])}" if held and person else name

    def find_wars(self):
        ours = {r["id"]: r for r in self.rulers}
        now, found = as_date(self.mod.digest["save_date"]), []
        names = [n for t in self.save.held if t in ours for title in self.save.titles_of(t, now) for n in self.save.titles[title]["wars"]]
        for war in self.save.takeovers():
            for us, them, won in (("winner", "loser", True), ("loser", "winner", False)):
                if war[us] not in ours or self.title not in self.save.titles_of(war[us], war["date"]) and self.save.holder_before(self.title, war["date"]) != war[us]:
                    continue
                if self.title in war["titles"] and not won:
                    continue  # the same struggle for the throne, seen by the one who lost it
                tag, enemy = self.realm(war[them], war["date"])
                lands = [self.land(t) for t in war["titles"]]
                name = f"the {TAKEN[war['how']]} {lands[0]}"
                if tag == self.tag or self.title in war["titles"]:
                    person = self.save.person(war[them])
                    tag, enemy, name = None, plain(person.name) if person else "a rival", "the struggle for the throne"
                    lands = ["the throne"]
                found.append({"name": name, "year": self.when(war["date"]), "won": won, "tag": tag, "enemy": enemy, "running": False,
                              "ruler": ours[war[us]]["name"], "lands": lands, "titles": war["titles"], "dead": 0,
                              "score": (1 + len(lands) + (2 if tag else 0)) / (1 + (now[0] - war["date"][0]) / 40)})
        for war in self.save.running:
            for side, other in (("attackers", "defenders"), ("defenders", "attackers")):
                us = next((w for w in war[side] if w in ours and ours[w]["now"]), None)
                if not us:
                    continue
                tag, enemy = self.realm(war[other][0], now)
                if tag == self.tag:
                    continue
                begun = self.when(war["start"])  # the save names only those who fight it now
                then = next((r["name"] for r in reversed(self.rulers) if r["from"] <= begun), ours[us]["name"])
                won = sum(b["won_by_attacker"] == (side == "attackers") for b in war["battles"])
                found.append({"name": "the " + plain(war["name"]), "year": begun, "won": None, "tag": tag, "enemy": enemy, "running": True,
                              "ruler": then, "lands": [], "titles": [], "dead": sum(b[side[:-1]] for b in war["battles"]),
                              "battles": len(war["battles"]), "battles_won": won, "score": 2 + len(war["battles"])})
        self.wars = sorted(found, key=lambda w: -w["score"])[:12]
        for war in sorted(self.wars, key=lambda w: w["year"]):
            if war["tag"]:
                self.enemies[war["tag"]] += war["score"]
            enemy = self.country(war["tag"]) if war["tag"] else war["enemy"]
            text = f"{war['name'][0].upper() + war['name'][1:]}, {war['year']}, under {war['ruler']}, against {enemy}, "
            if war["running"]:
                text += "not decided when the chronicle ends" + (f", {war['battles_won']} of {war['battles']} battles so far won" if war["battles"] else "") + (
                    f", {war['dead']:,} of our men dead" if war["dead"] else "")
            else:
                text += ("won, we took " if war["won"] else "lost, they took ") + ", ".join(war["lands"][:5])
            self.add("W", text)
        for name in list(dict.fromkeys(names))[:4]:
            if not any(plain(name).lower() in w["name"].lower() for w in self.wars):
                self.add("W", f"{plain(name)}, a war of the last years that made us feared, its outcome is not recorded")

    # ---- land

    def find_lands(self):
        """Provinces that others hold and that were ours: held by one of our rulers, lost in a war, or our core"""
        mod, ours = self.mod, {r["id"]: r for r in self.rulers}
        for title, provinces in mod.digest["counties"].items():
            for when, who, _ in reversed(self.save.titles.get(title, {}).get("reigns", [])):
                if who in ours and ours[who]["from"] <= self.when(when) <= ours[who]["to"]:
                    for province in provinces:
                        self.why.setdefault(province, f"held by {ours[who]['name']} in {self.when(when)}")
                    break
        for war in self.wars:
            for title in war["titles"] if war["won"] is False else ():
                for province in mod.digest["counties"].get(title, ()):
                    self.why[province] = f"lost in {war['name']} in {war['year']}"
        groups = collections.defaultdict(list)
        for province, owner in mod.owner.items():
            if owner == self.tag or mod.overlord.get(owner) == self.tag or mod.overlord.get(self.tag) == owner:
                continue
            if self.tag in mod.cores[province] or self.tag in mod.claimed[province]:
                self.why.setdefault(province, "ours by old right")
            if province in self.why:
                groups[owner].append(province)
        for owner, provinces in sorted(groups.items(), key=lambda g: (-sum(mod.development[p] for p in g[1]), g[0]))[:5]:
            provinces = sorted(provinces, key=lambda p: (-mod.development[p], p))[:5]
            self.claims.update({p: owner for p in provinces})
            self.add("L", f"Land now held by {self.country(owner)}: " + "; ".join(f"{mod.province(p)} [{p}], {self.why[p]}" for p in provinces))

    # ---- what the missions and decisions are built from

    @property
    def rival(self):
        """The living country we have the most to settle with"""
        score = collections.Counter({t: s for t, s in self.enemies.items() if t in self.mod.lands})
        for owner in self.claims.values():
            score[owner] += 1
        lords = {self.mod.overlord.get(self.tag), *(t for t, lord in self.mod.overlord.items() if lord == self.tag)}
        found = next((t for t, _ in score.most_common() if t not in lords), None)
        near = [t for t in self.mod.neighbours().get(self.tag, ()) if t not in lords and t not in self.mod.overlord and t not in self.mod.allies[self.tag]]
        return found or max(near, key=lambda t: (self.mod.weight(t), t), default=None)

    @property
    def friend(self):
        lords = {self.mod.overlord.get(self.tag), *(t for t, lord in self.mod.overlord.items() if lord == self.tag)}
        return max((t for t in self.mod.allies[self.tag] if t != self.rival and t not in lords), key=lambda t: (self.mod.weight(t), t), default=None)

    def war_with(self, tag):
        """Our greatest war against a country"""
        return next((w for w in self.wars if w["tag"] == tag), None)
