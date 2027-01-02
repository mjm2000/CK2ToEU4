#!/usr/bin/env python3
"""Makes the countries of Europe's Atlantic coast likely to become colonizers, whoever they are in this history.

    atlantic_colonists.py MOD_FOLDER

EU4 tells its computer players to explore by their tags: Portugal, Castile and Spain count a thousandfold, England, France and the
Netherlands double. In a converted world the same coast often belongs to a Brittany, an Asturias or an Al-Andalus, which then hardly
ever send a colonist. This gives every one of them the same wish for it, in a copy of the game's own idea file, so that the rest of
that file is always that of the installed version.
"""
import re, sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I leaves it out
from eu4mod import find_eu4
from shared import Problem, log, read

IDEAS = "common/ideas/00_basic_ideas.txt"
TRIGGER = """# made by the CK2 converter, scripts/atlantic_colonists.py
# a free country at home in Europe with harbours on the Atlantic, the Channel, or the North or Norwegian Sea
atlantic_european_country = {
	is_subject = no
	is_colonial_nation = no
	primitives = no
	capital_scope = { continent = europe }
	any_owned_province = {
		has_port = yes
		continent = europe
		OR = {
			sea_zone = { region = north_atlantic_region }
			area = lower_andalucia_area
		}
	}
}
"""
WISHES = {
    "exploration_ideas": """
		# countries of Europe's Atlantic coast, by scripts/atlantic_colonists.py
		modifier = {
			factor = 60
			atlantic_european_country = yes
			NOT = { tag = POR }
			NOT = { tag = CAS }
			NOT = { tag = SPA }
		}
		# the game holds back those that live further north or east: not these
		modifier = {
			factor = 8
			atlantic_european_country = yes
			capital_scope = {
				NOT = {
					region = france_region
					region = iberia_region
					region = british_isles_region
					region = low_countries_region
				}
			}
		}""",
    "expansion_ideas": """
		# countries of Europe's Atlantic coast, by scripts/atlantic_colonists.py
		modifier = {
			factor = 4
			atlantic_european_country = yes
			has_idea_group = exploration_ideas
			NOT = { tag = POR }
			NOT = { tag = CAS }
			NOT = { tag = SPA }
		}""",
}


def eager(text):
    """The idea file with our wishes added to those of the game."""
    for group, wish in WISHES.items():
        start = re.search(rf"^{group}\s*=\s*\{{", text, re.M)
        found = start and re.compile(r"\bai_will_do\s*=\s*\{\s*factor\s*=\s*[\d.]+").search(text, start.end())
        following = start and re.compile(r"^\w+\s*=\s*\{", re.M).search(text, start.end())
        if not found or following and following.start() < found.start():
            raise Problem(f"the game's {group} look different than expected")
        text = text[:found.end()] + wish + text[found.end():]
    return text


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    try:
        mod, eu4 = Path(sys.argv[1]), find_eu4()
        source = next(p for p in (mod / IDEAS, eu4 / IDEAS) if p.is_file())
        text = read(source)
        if "atlantic_european_country" in text:
            raise Problem("they are in this mod already")
        text = eager(text)
        for name, content in ((IDEAS, text), ("common/scripted_triggers/atlantic_colonists.txt", TRIGGER)):
            (mod / name).parent.mkdir(parents=True, exist_ok=True)
            (mod / name).write_bytes(content.encode("cp1252", errors="replace"))
        log("The countries on Europe's Atlantic coast will look for colonies.")
    except (Problem, OSError, StopIteration) as problem:
        log(f"The countries on the Atlantic were left as they are: {problem or 'the file with the ideas is missing'}", "WARNING")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
