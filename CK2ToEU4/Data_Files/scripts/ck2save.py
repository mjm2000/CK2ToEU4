"""Rulers, takeovers and wars of a Crusader Kings II save."""
import bisect, collections, re

from shared import as_date

RANKS = "bcdke"  # of titles, by the first letter
TAKEN = {  # how a title changed hands by force: how people call the war
    "invasion": "invasion of", "claim": "war for", "holy_war": "holy war for", "revolt": "revolt of", "conquest": "conquest of",
    "faction_demand": "revolt of", "subjugation": "subjugation of", "usurp": "usurpation of"}
FOUGHT = re.compile(r"\b(war|conquest|invasion|revolt|crusade|jihad|rebellion|liberation|uprising|campaign|raid|feud)\b", re.I)


def number(text, key, default=0.0):
    found = re.search(rf"\n\t+{key}=(-?[\d.]+)", text)
    return float(found[1]) if found else default


class Person:
    def __init__(self, text):
        field = lambda key: (re.search(rf'\n\t\t\t{key}="?([^"\n]*)', text) or ("", ""))[1]
        self.name, self.nick, self.dynasty = field("bn"), field("nick"), field("dnt")
        self.born, self.died, self.woman = field("b_d"), field("d_d"), field("fem") == "yes"


class Save:
    def __init__(self, text):
        self.text = text
        self.titles, self.people = {}, {}  # titles: name: {holder, liege, reigns: [(date, holder, how)], wars: [name]}
        self.held = collections.defaultdict(list)  # person: [(title, from, to)]
        self.where = {found[1]: found.start() for found in re.finditer(r"\n\t\t(\d+)=\n\t\t\{", self.section("character"))}
        self.start_of_people = self.begin("character")
        for found in re.finditer(r"\n\t\t([bcdke]_[^\s=]+)=\n\t\t\{(.*?)\n\t\t\}", self.section("title"), re.S):
            if found[1][0] != "b":
                self.read_title(found[1], found[2])
        self.running = [war for war in map(self.read_war, re.findall(r"\n\tactive_war=\n\t\{(.*?)\n\t\}", text, re.S)) if war]

    def begin(self, name):
        found = re.search(rf"\n\t{name}=\n\t\{{", self.text)
        return found.end() if found else len(self.text)

    def section(self, name):
        start = self.begin(name)
        end = self.text.find("\n\t}", start)
        # The closing brace of the section is the first one with a single tab: everything inside has at least two.
        return self.text[start:end if end > 0 else len(self.text)]

    def read_title(self, name, text):
        head = lambda key: (re.search(rf'\n\t\t\t{key}="?([^"\n{{]*)', text) or ("", ""))[1]
        history, reigns = re.search(r"\n\t\t\thistory=\n\t\t\t\{(.*?)\n\t\t\t\}", text, re.S), []
        for when, what in re.findall(r"\n\t{4}([\d.]+)=\n\t{4}\{(.*?)\n\t{4}\}", history[1] if history else "", re.S):
            holder = re.search(r'\n\t{5}holder=(?:"?(\d+)|\n\t{5}\{(.*?)\n\t{5}\})', what, re.S)
            if holder:
                who = holder[1] or (re.search(r'who="?(\d+)', holder[2]) or ("", "0"))[1]
                how = (re.search(r"type=(\w+)", holder[2] or "") or ("", ""))[1]
                reigns.append((when, who, how))
        reigns.sort(key=lambda r: as_date(r[0]))
        infamy = re.search(r"\n\t\t\tinfamy=\n\t\t\t\{(.*?)\n\t\t\t\}", text, re.S)
        self.titles[name] = {"holder": head("holder"), "liege": head("liege"), "reigns": reigns,
                             "wars": [n for n in re.findall(r'\n\t+name="([^"]+)"', infamy[1] if infamy else "") if self.war_name(n)]}
        for (when, who, _), following in zip(reigns, reigns[1:] + [("99999.1.1", "", "")]):
            if who != "0":
                self.held[who].append((name, as_date(when), as_date(following[0])))

    @staticmethod
    def war_name(name):
        return FOUGHT.search(name) and not re.search(r"[\u00a7_$\[]|^Install ", name)

    def read_war(self, text):
        name = re.search(r'\n\t\tname="([^"]+)"', text)
        if not name or not self.war_name(name[1]):
            return None
        war = {"name": name[1], "attackers": re.findall(r"\n\t\tattacker=(\d+)", text), "defenders": re.findall(r"\n\t\tdefender=(\d+)", text), "battles": []}
        dates = re.findall(r"\n\t\t\t(\d+\.\d+\.\d+)=", text)
        war["start"] = min(dates, key=as_date) if dates else ""
        for battle in re.findall(r"\n\t+battle=\n(\t+)\{(.*?)\n\1\}", text, re.S):
            sides = {}
            for side in ("attacker", "defender"):
                part = re.search(rf"\n(\t+){side}=\n\1\{{(.*?)\n\1\}}", battle[1], re.S)
                losses = re.search(r"losses=\n(\t+)\{(.*?)\n\1\}", part[2], re.S) if part else None
                sides[side] = sum(int(float(n)) for n in re.findall(r"=(\d+)", losses[2])) if losses else 0
            war["battles"].append({"won_by_attacker": "\tresult=yes" in battle[1], **sides})
        return war if war["attackers"] and war["defenders"] and war["start"] else None

    def person(self, who):
        if who not in self.people:
            start = self.where.get(who)
            if start is None:
                self.people[who] = None
            else:
                start += self.start_of_people
                self.people[who] = Person(self.text[start:self.text.index("\n\t\t}", start)])
        return self.people[who]

    def titles_of(self, who, date):
        """What somebody held on a day, the highest first"""
        return sorted((t for t, start, end in self.held.get(who, ()) if start <= date < end), key=lambda t: (-RANKS.index(t[0]), t))

    def holder_before(self, title, date):
        """Who held a title until that day"""
        reigns = self.titles[title]["reigns"]
        place = bisect.bisect_left([as_date(r[0]) for r in reigns], date)
        return reigns[place - 1][1] if place else "0"

    def top_title(self, title):
        """The highest liege of a title today"""
        for _ in range(6):
            liege = self.titles.get(title, {}).get("liege")
            if not liege or liege == title:
                break
            title = liege
        return title

    def takeovers(self):
        """[{date, winner, loser, how, titles}]: land taken by force. Many counties taken in one war are one takeover."""
        if not hasattr(self, "taken"):
            groups = collections.defaultdict(list)
            for name, title in self.titles.items():
                for (_, old, _), (when, new, how) in zip([("", "0", "")] + title["reigns"], title["reigns"]):
                    if how in TAKEN and "0" not in (old, new) and old != new:
                        groups[as_date(when), new, old, how].append(name)
            self.taken = [{"date": date, "winner": new, "loser": old, "how": how, "titles": sorted(titles, key=lambda t: (-RANKS.index(t[0]), t))}
                          for (date, new, old, how), titles in sorted(groups.items())]
        return self.taken
