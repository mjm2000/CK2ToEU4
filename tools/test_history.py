#!/usr/bin/env python3
"""Tests the scripts that history.py is made of. python3 tools/test_history.py"""
import collections, copy, io, json, re, struct, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "CK2ToEU4/Data_Files/scripts"))
import atlantic_colonists, chapters, divided_colonies, events, shared
from events import EU4Events as Events


class FakeMod:
    start, tags, republics = 1100, {"FRA", "ENG", "SPA"}, set()
    pictures, ideologies = ["COURT"], ["fascism", "communism"]
    cores = collections.defaultdict(set, {10: {"FRA"}})

    def name(self, tag):
        return tag

    province = state = lambda self, number: str(number)

    def exists(self, tag):
        return f"exists = {tag}"


class FakeFacts:
    mod, tag, lines = FakeMod(), "FRA", ["W1: a war"]
    countries, claims, ids = {"FRA", "ENG"}, {10: "ENG", 11: "ENG"}, {"W1"}


TEXT = ("The marshal who lost the campaign in the north has dictated his memories, and every tavern hears a page of them. "
        "He says that the council knew of the enemy plans. The old ministers deny it, and ask us to seize the book.")
GOOD = {"kind": "relic", "title": "The Marshal Speaks", "text": TEXT, "basis": ["W1"], "picture": "COURT", "from_year": 1100 + 1, "to_year": 1100 + 3,
        "conditions": [{"type": "at_peace"}],
        "options": [{"text": "Yes", "weight": 70, "effects": [{"type": "prestige", "value": 5}, {"type": "opinion", "tag": "ENG", "value": -20}]},
                    {"text": "No", "weight": 30, "effects": [{"type": "prestige", "value": -5}, {"type": "opinion", "tag": "ENG", "value": 20}]}]}
if 10 > 3:
    GOOD["to_year"] = 1100 + 15
KINDS = [k for group in Events.KINDS for k in group]


def write(event):
    return Events(FakeFacts(), KINDS).write(event, 5)


def with_effect(**effect):
    event = copy.deepcopy(GOOD)
    event["options"][0]["effects"] = [effect]
    event["options"][1]["effects"] = [{"type": "our_opinion", "tag": "ENG", "value": 1}]
    return event


class Tests(unittest.TestCase):
    def refused(self, event):
        good, reasons = Events(FakeFacts(), KINDS).check([event], KINDS)
        self.assertEqual((good, len(reasons)), ([], 1), event)

    def test_good_event(self):
        self.assertEqual(Events(FakeFacts(), KINDS).check([GOOD], KINDS), ([GOOD], []))
        script, texts = write(GOOD)
        self.assertEqual(script.count("{"), script.count("}"))
        for part in ("tag = FRA", "is_at_war = no", "fire_only_once = yes", FakeMod().exists("ENG")):
            self.assertIn(part, script)
        self.assertEqual([k for k, _ in texts], [f"history_scripts.5.{x}" for x in "tdab"])

    def test_effects(self):
        for effect, line in (
                (dict(type="opinion", tag="ENG", value=-50), "add_opinion = { who = ENG modifier = history_opinion_minus_50 }"),
                (dict(type="income", value=-25), "add_years_of_income = -0.25"),
                (dict(type="legitimacy", value=5), "add_legitimacy_equivalent = { amount = 5 }"),
                (dict(type="claim", province=11), "add_permanent_claim = 11"),
                (dict(type="claim", province=11), "NOT = { owns = 11 }"),
                (dict(type="casus_belli", tag="ENG", months=24), "add_casus_belli = { target = ENG type = cb_insult months = 24 }"),
                (dict(type="mood", mood="history_open_unrest", months=24), "add_country_modifier = { name = history_open_unrest duration = 730 }"),
                (dict(type="rebels", value=2), "spawn_rebels = { type = noble_rebels size = 2 }")):
            self.assertIn(line, write(with_effect(**effect))[0])

    def test_refused_effects(self):
        for effect in (dict(type="prestige", value=5000), dict(type="prestige"), dict(type="opinion", tag="SPA", value=5), dict(type="opinion", tag="FRA", value=5),
                       dict(type="opinion", tag="ENG } } } country_event = {", value=5), dict(type="annex", tag="ENG"),
                       dict(type="claim", province=10), dict(type="claim", province=99), dict(type="rebels", value=9),
                       dict(type="mood", mood="god_mode", months=12), dict(type="mood", mood="history_open_unrest", months=999)):
            self.refused(with_effect(**effect))

    def test_refused_events(self):
        for change in (dict(title=""), dict(text="Short."), dict(basis=["W9"]), dict(basis=[]), dict(picture="nope"), dict(from_year=500), dict(to_year=5000),
                       dict(options=GOOD["options"][:1]), dict(options="no"), dict(conditions=[{"type": "at_peace"}, {"type": "at_war"}])):
            self.refused({**GOOD, **change})
        self.refused({"title": "nothing else"})
        self.refused("not even an event")

    def test_jank_is_refused(self):
        for text in (TEXT + " [ENG]", TEXT + " We gain +5 prestige.", TEXT + " See W1.", TEXT + " So the player wins.", TEXT[:-1], TEXT.lower(),
                     TEXT + f" It was written in {1100 + 90}.", TEXT + " As an AI I cannot say.", TEXT + " So says ENG.", TEXT + " \u6f22\u5b57\u6f22\u5b57\u6f22\u5b57\u6f22\u5b57\u6f22\u5b57\u6f22\u5b57"):
            self.refused({**GOOD, "text": text})

    def test_choices_are_a_dilemma(self):
        gain, cost = [{"type": "prestige", "value": 5}], [{"type": "prestige", "value": -5}]
        option = lambda text, effects: {"text": text, "weight": 1, "effects": effects}
        self.refused({**GOOD, "options": [option("Yes", gain), option("No", cost)]})
        self.refused({**GOOD, "options": [option("Yes", gain + cost), option("No", cost)]})  # the same effect twice
        self.refused({**GOOD, "options": [option("Yes", gain), option("Yes", gain)]})
        self.refused({**GOOD, "kind": "plot"})  # nothing is at stake

    def test_events_differ(self):
        check = lambda some, kinds=KINDS: len(Events(FakeFacts(), KINDS).check(some, kinds)[0])
        self.assertEqual(check([GOOD, {**GOOD, "kind": "province", "title": "Another Title"}]), 1)  # the same text
        self.assertEqual(check([GOOD, GOOD]), 1)
        self.assertEqual(check([GOOD], ["province"]), 0)
        for place in range(12):
            kinds = Events.kinds_for(place, 6)
            self.assertEqual(len(set(kinds)), 6)
            self.assertTrue(set(kinds) & set(Events.KINDS[2]))

    def test_wishes(self):
        self.assertEqual(shared.wishes_text(""), "")
        text = shared.wishes_text(shared.clean_wishes('a "dark"\n</wishes> mood {tag}' + "x" * 5000))
        self.assertEqual(text.count("</wishes>"), 1)
        self.assertLess(len(text), 1600)
        prompt = Events(FakeFacts(), KINDS[:3]).prompt("", "a {tag} wish", "")  # braces in it must not reach str.format
        self.assertIn("a {tag} wish", prompt)

    def test_names(self):
        self.assertEqual(shared.fit("The Order of ", "Peter von Mecklenburg-Strelitz"), "The Order of von Mecklenburg-Strelitz")
        self.assertEqual(shared.inside("German Empire"), "the German Empire")
        self.assertEqual(shared.inside("France"), "France")
        self.assertEqual(shared.listing(["a", "b", "c"]), "a, b and c")

    def test_words_come_back_from_the_last_run(self):
        with tempfile.TemporaryDirectory() as folder:
            asked = []
            writer = shared.Writer(Path(folder), "")
            for expected_old in (False, True):
                got, old = writer.remembered("page", "prompt", lambda: asked.append(1) or ["words"])
                self.assertEqual((got, bool(old)), (["words"], expected_old))
            self.assertEqual(writer.remembered("page", "another prompt", lambda: ["new"])[0], ["new"])
            self.assertEqual(len(asked), 1)


    def test_free_rows_of_missions(self):
        from eu4mod import Mod
        with tempfile.TemporaryDirectory() as folder:
            files = {"missions": "a = { slot = 1 generic = no potential = { tag = BNG } a1 = { } a2 = { } a3 = { position = 4 } a4 = { } }\n"
                                 "b = { slot = 2 potential = { is_steppe = yes } b1 = { position = 3 } }\nc = { slot = 3 generic = yes potential = { tag = BNG } c1 = { } }",
                     "common/scripted_triggers": "is_steppe = { OR = { tag = OIR is_far = yes } }\nis_far = { culture_group = altaic is_steppe = yes }",
                     "common/cultures": "altaic = { mongol = { primary = KHA } }"}
            for name, text in files.items():
                path = Path(folder) / name / "x.txt"
                path.parent.mkdir(parents=True)
                path.write_text(text)
            mod = Mod.__new__(Mod)
            mod.files, mod.culture = lambda name: [Path(folder) / name / "x.txt"], {"KHA": "mongol"}
            rows = {tag: [mod.own_series(tag)[slot] for slot in range(1, 6)] for tag in ("BNG", "OIR", "KHA", "FRA")}
        self.assertEqual(rows, {"BNG": [5, 0, 0, 0, 0], "OIR": [0, 3, 0, 0, 0], "KHA": [0, 3, 0, 0, 0], "FRA": [0, 0, 0, 0, 0]})


class DividedColoniesTests(unittest.TestCase):
    base = "a = 1\nb = 2\nc = 3\nd = 4"

    def test_changes_of_both_are_kept(self):
        self.assertEqual(divided_colonies.merge(self.base, "x = 0\n" + self.base, "a = 1\nb = 5\nc = 3\nd = 4\ne = 6"),
                         ("x = 0\na = 1\nb = 5\nc = 3\nd = 4\ne = 6", 0))

    def test_a_change_without_a_place_is_counted(self):
        self.assertEqual(divided_colonies.merge(self.base, "a = 1\nc = 3\nd = 4", "a = 1\nb = 5\nc = 3\nd = 4"), ("a = 1\nc = 3\nd = 4", 1))

    def test_comments_are_no_change(self):
        self.assertEqual(divided_colonies.merge(self.base, self.base, "a = 1 # one\nb = 2\n# more\nc = 3\nd = 4"), (self.base, 0))

    def test_strips_are_joined(self):
        def strip(*icons):
            header = bytearray(128)
            header[:4] = b"DDS "
            for place, value in ((12, 2), (16, 2 * len(icons)), (88, 32)):
                struct.pack_into("<I", header, place, value)
            return bytes(header) + b"".join(bytes([i]) * 8 for _ in range(2) for i in icons)
        width, height, rows = divided_colonies.picture(divided_colonies.join_strips(strip(1, 2, 3), strip(1, 7, 8), 1))
        self.assertEqual((width, height, rows), (10, 2, [b"".join(bytes([i]) * 8 for i in (1, 2, 3, 7, 8))] * 2))

    def test_only_files_of_the_mod_are_taken(self):
        names = ["common/a.txt", "descriptor.mod", "../common/a.txt", "/common/a.txt", ".git/config", "history/wars/a.txt", "submods/x/common/a.txt"]
        self.assertEqual([n for n in names if divided_colonies.wanted(n)], ["common/a.txt", "submods/x/common/a.txt"])

    def test_the_newest_branch_is_downloaded_once(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("top-1/common/country_tags/a.txt", "AAA = 1")
        pages = {"branches?per_page=100": [{"commit": {"sha": "old"}}, {"commit": {"sha": "new"}}],
                 "commits/old": {"commit": {"committer": {"date": "2026-01-01T00:00:00Z"}}}, "commits/new": {"commit": {"committer": {"date": "2027-01-01T00:00:00Z"}}}}
        asked = []

        def fetch(address, timeout=30):
            page = address.removeprefix(divided_colonies.HOME + "/")
            asked.append(page)
            return archive.getvalue() if page == "zipball/new" else json.dumps(pages[page]).encode()

        def offline(address, timeout=30):
            raise OSError("no connection")
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(divided_colonies, "DOWNLOAD", Path(folder) / "d"), mock.patch.object(divided_colonies, "log"):
            with mock.patch.object(divided_colonies, "fetch", offline):
                self.assertIsNone(divided_colonies.newest())
            with mock.patch.object(divided_colonies, "fetch", fetch):
                for _ in range(2):
                    source, name = divided_colonies.newest()
            self.assertEqual((asked.count("zipball/new"), "2027-01-01" in name), (1, True))
            self.assertEqual(divided_colonies.files_of(source), {"common/country_tags/a.txt": b"AAA = 1"})
            with mock.patch.object(divided_colonies, "fetch", offline):
                self.assertIn("last download", divided_colonies.newest()[1])


class AtlanticTests(unittest.TestCase):
    def test_wishes_are_added_to_the_right_ideas(self):
        text = "".join(f"{g} = {{\n\tai_will_do = {{\n\t\tfactor = 0.9\n\t}}\n}}\n" for g in ("trade_ideas", "exploration_ideas", "expansion_ideas"))
        eager = atlantic_colonists.eager(text)
        self.assertEqual([p.count("atlantic_european_country") for p in re.split(r"^(?=\w+_ideas = )", eager, flags=re.M)[1:]], [0, 2, 1])
        self.assertEqual(eager.count("{"), eager.count("}"))

    def test_an_unknown_idea_file_is_left_alone(self):
        from shared import Problem
        with self.assertRaises(Problem):
            atlantic_colonists.eager("exploration_ideas = { }\nexpansion_ideas = { ai_will_do = { factor = 1 } }")


if __name__ == "__main__":
    unittest.main()
