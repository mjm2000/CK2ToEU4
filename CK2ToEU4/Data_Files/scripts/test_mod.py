#!/usr/bin/env python3
"""Tests a converted mod without starting the game: looks for things that Europa Universalis IV would crash on, ignore or show broken.

    test_mod.py MOD_FOLDER

MOD_FOLDER is the converter's output. Nothing in the mod is changed, apart from test_report.txt with everything that was found.
"""
import argparse, collections, re, sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I leaves it out
from eu4mod import TEXTS, Mod
from shared import Problem, Report, log, read, tree, values, walk


class ModTest:
    def __init__(self, folder):
        path = Path(folder).resolve()
        if not (path / "history/provinces").is_dir():
            raise Problem(f"{path} is not a converted mod.")
        self.data = Mod(path)
        self.mod, self.files, self.report = path, self.data.files, Report()
        self.error, self.warn = self.report.error, self.report.warn

    def ours(self, folder):
        return sorted((self.mod / folder).glob("**/*.txt"))

    def run(self):
        for title, test in (("Files", self.braces), ("Countries", self.countries), ("Provinces", self.provinces), ("Treaties and wars", self.treaties),
                            ("Missions", self.missions), ("Events and decisions", self.scripts), ("Texts", self.texts)):
            self.report.section(title)
            test()
        lands = self.data.lands
        summary = f"{len(lands)} countries own {len(self.data.owner)} provinces, {len(self.data.title)} of them come from the save"
        if len(self.data.owner) < 500 or len(self.data.title) < 5:
            self.error("the world is nearly empty", summary)
        return self.report.finish(self.mod, summary)

    def braces(self):
        for folder in ("common", "events", "decisions", "missions", "history"):
            for path in self.ours(folder):
                text = re.sub(r'"[^"\n]*"', '""', re.sub(r"#[^\n]*", "", read(path)))
                if text.count("{") != text.count("}"):
                    (self.error if path.stem == TEXTS else self.warn)("file with unequal braces", path.relative_to(self.mod))

    def countries(self):
        files, seen = {}, collections.Counter()
        for path in self.files("common/country_tags"):
            for tag, file in re.findall(r'^\s*([A-Z][A-Z0-9]{2})\s*=\s*"([^"]+)"', read(path), re.M):
                files[tag] = file
                seen[tag] += 1
        self.tags = set(files)
        for tag, count in seen.items():
            if count > 1:
                self.warn("country is listed twice", tag)
        kept = ("graphical_culture", "dynasty_names", "male_names", "female_names", "country", "primary", "second_graphical_culture")
        self.cultures = {name for path in self.files("common/cultures") for _, group in tree(read(path)) if isinstance(group, list)
                         for name, facts in group if isinstance(facts, list) and name not in kept}
        self.religions = {name for path in self.files("common/religions") for _, group in tree(read(path)) if isinstance(group, list)
                          for name, facts in group if isinstance(facts, list)}
        histories = {}
        for path in self.files("history/countries"):
            histories[path.name[:3]] = path
        for tag in sorted(self.data.lands):
            if tag not in files:
                self.error("land of an unknown country", tag)
                continue
            if not any((base / "common" / files[tag]).exists() for base in (self.mod, self.data.eu4)):
                self.error("country without its file in common/countries", f"{tag} {files[tag]}")
            if not any((base / "gfx/flags" / f"{tag}.tga").exists() for base in (self.mod, self.data.eu4)):
                self.error("country without a flag", tag)
            if tag not in self.data.text:
                self.warn("country without a name", tag)
            if tag not in histories:
                self.error("living country without a history file", tag)
                continue
            if self.data.owner.get(self.data.capitals.get(tag)) != tag:
                self.warn("country whose capital belongs to another", f"{tag} {self.data.capitals.get(tag)}")
            for key, value in tree(read(histories[tag])):
                if key == "primary_culture" and value not in self.cultures:
                    self.error("country with an unknown culture", f"{tag} {value}")
                elif key == "religion" and value not in self.religions:
                    self.error("country with an unknown religion", f"{tag} {value}")

    def provinces(self):
        for path in self.ours("history/provinces"):
            number = (re.match(r"\s*(\d+)", path.name) or [path.name])[0]
            for key, value in tree(read(path)):
                if key in ("owner", "controller", "add_core", "add_permanent_claim") and value not in self.tags:
                    self.error("province of an unknown country", f"{number} {value}")
                elif key == "culture" and value not in self.cultures:
                    self.error("province with an unknown culture", f"{number} {value}")
                elif key == "religion" and value not in self.religions:
                    self.error("province with an unknown religion", f"{number} {value}")

    def treaties(self):
        for folder in ("history/diplomacy", "history/wars"):
            for path in self.ours(folder):
                for key, value in walk(tree(read(path))):
                    if key in ("first", "second", "overlord", "subject", "add_attacker", "add_defender") and isinstance(value, str) and value not in self.tags:
                        self.error("treaty or war of an unknown country", f"{path.name} {value}")
        for tag, lord in self.data.overlord.items():
            if self.data.overlord.get(lord) == tag:
                self.error("two countries that are each other's subjects", f"{tag} {lord}")

    def pictures(self):
        return {name for base in (self.data.eu4, self.mod) for path in (base / "interface").glob("**/*.gfx") for name in re.findall(r'name\s*=\s*"?(\w+)', read(path))}

    def missions(self):
        path = self.mod / f"missions/{TEXTS}.txt"
        if not path.exists():
            return
        pictures, missions, spots = self.pictures(), {}, set()
        for series, block in tree(read(path)):
            slot, tag = values(block).get("slot"), next((values(v).get("tag") for k, v in block if k == "potential"), None)
            for name, mission in block:
                if name == "potential" or not isinstance(mission, list):
                    continue
                facts = values(mission)
                if name in missions:
                    self.error("mission that exists twice", name)
                missions[name] = [v for k, v in walk([m for m in mission if m[0] == "required_missions"]) if isinstance(v, str)]
                if (tag, slot, facts.get("position")) in spots:
                    self.error("missions on top of each other", name)
                spots.add((tag, slot, facts.get("position")))
                if facts.get("icon") not in pictures:
                    self.warn("mission with an unknown picture", f"{name} {facts.get('icon')}")
                for key in (name + "_title", name + "_desc"):
                    if not self.data.text.get(key):
                        self.error("mission without a text", key)
        for name, needed in missions.items():
            for other in needed:
                if other not in missions:
                    self.error("mission that needs an unknown one", f"{name} {other}")

    def scripts(self):
        events, pictures = {}, self.pictures()
        for path in self.files("events"):
            for kind, event in tree(read(path)):
                if kind in ("country_event", "province_event") and isinstance(event, list):
                    name = values(event).get("id")
                    if name in events and path.is_relative_to(self.mod) and not events[name].name.startswith("!"):  # those come first to replace others
                        self.error("two events with the same number", f"{name} in {path.name} and {events[name].name}")
                    events[name] = path
        modifiers = {k for folder in ("event_modifiers", "triggered_modifiers", "static_modifiers") for path in self.files(f"common/{folder}") for k, _ in tree(read(path))}
        opinions = {k for path in self.files("common/opinion_modifiers") for k, _ in tree(read(path))}
        reasons = {k for path in self.files("common/cb_types") for k, _ in tree(read(path))}
        tag_keys = {"tag", "exists", "war_with", "alliance_with", "release", "who", "target", "friend", "army_size"}
        for folder in ("events", "decisions", "missions"):
            for path in self.ours(folder):
                add = self.error if path.stem == TEXTS else self.warn
                for key, value in walk(tree(read(path))):
                    facts = values(value) if isinstance(value, list) else {}
                    if key in ("country_event", "province_event") and facts.get("id") and facts["id"] not in events:
                        add("script that calls an event which does not exist", f"{path.name} {facts['id']}")
                    elif key == "add_country_modifier" and facts.get("name") not in modifiers:
                        add("modifier that is not defined", f"{path.name} {facts.get('name')}")
                    elif key in ("add_opinion", "reverse_add_opinion") and facts.get("modifier") not in opinions:
                        add("opinion that is not defined", f"{path.name} {facts.get('modifier')}")
                    elif key == "add_casus_belli" and facts.get("type") not in reasons:
                        add("unknown reason for war", f"{path.name} {facts.get('type')}")
                    elif key in tag_keys and isinstance(value, str) and re.fullmatch("[A-Z][A-Z0-9]{2}", value) and value not in self.tags | {"REB", "PIR", "NAT"}:
                        add("script about an unknown country", f"{path.name} {value}")
        for folder in ("events", "decisions"):
            path = self.mod / f"{folder}/{TEXTS}.txt"
            for kind, block in tree(read(path)) if path.exists() else []:
                if kind == "country_event":
                    facts = values(block)
                    needed = [facts.get("title"), facts.get("desc")] + [values(v).get("name") for k, v in block if k == "option"]
                    if facts.get("picture") not in pictures:
                        self.warn("event with an unknown picture", f"{facts.get('id')} {facts.get('picture')}")
                elif kind == "country_decisions":
                    needed = [f"{name}_{part}" for name, _ in block for part in ("title", "desc")]
                else:
                    continue
                for key in needed:
                    if not self.data.text.get(key):
                        self.error("event or decision without a text", key)

    def texts(self):
        for path in sorted((self.mod / "localisation").glob("**/*.yml")):
            if not path.read_bytes().startswith(b"\xef\xbb\xbf"):
                self.warn("text file without the mark of its encoding, the game skips it", path.relative_to(self.mod))
        for key, text in self.data.text.items():
            if key.startswith("history_") and ("$" in text or "\u00a7" in text):
                self.error("text with a stray sign", key)


def main():
    parser = argparse.ArgumentParser(description="Tests a converted mod without starting Europa Universalis IV.")
    parser.add_argument("mod", help="folder of the converted mod")
    try:
        log("Testing the mod.")
        return ModTest(parser.parse_args().mod).run()
    except Problem as why:
        log(str(why), "WARNING")
        return 2


if __name__ == "__main__":
    sys.exit(main())
