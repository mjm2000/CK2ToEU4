"""How history.py writes for Europa Universalis IV: the style of the words, and what is written in more than one place."""
import re

NAMESPACE = "history_scripts"
MODIFIERS = {  # name: (what it does, for Claude; script)
    "history_proud_army": ("an army proud of its past: land morale +5%", "land_morale = 0.05"),
    "history_austere_court": ("an austere court: stability costs 10% less, yearly prestige -0.5", "stability_cost_modifier = -0.1 prestige = -0.5"),
    "history_open_unrest": ("open unrest: unrest +2, taxes -10%", "global_unrest = 2 global_tax_modifier = -0.1"),
    "history_quarrel_at_court": ("a quarrel at court: advisors cost 10% more, yearly legitimacy -0.5", "advisor_cost = 0.1 legitimacy = -0.5"),
    "history_reconciled_realm": ("a realm at peace with itself: unrest -1, diplomatic reputation +1", "global_unrest = -1 diplomatic_reputation = 1"),
    "history_remembrance": ("a day of remembrance: army tradition decays 0.5% slower", "army_tradition_decay = -0.005"),
    "history_order": ("a knightly order: yearly army tradition +0.25, yearly prestige +0.25", "army_tradition = 0.25 prestige = 0.25")}
MODIFIER_TEXTS = [
    ("history_proud_army", "Pride of the Old Wars"), ("history_austere_court", "An Austere Court"), ("history_open_unrest", "Old Wounds Reopened"),
    ("history_quarrel_at_court", "A Quarrel at Court"), ("history_reconciled_realm", "The Old Quarrel Buried"), ("history_remembrance", "A Day of Remembrance"),
    ("history_order", "A New Order of Honour")]

STYLE = """Style: like the missions and the flavour events of Europa Universalis IV, told by a chronicler at court who knows the old stories.
- A title is short and particular: "The Lands of Clovis", "The Heirs of Gascogne", "A Claimant from Tunis". Not a riddle, a joke or a mood.
- The text first gives the background in a sentence: what lies behind this, and since when. Then what is happening now, where and by \
whose hand, and why it matters to the state.
- It is concrete: envoys, bishops, captains and widows have names and offices, places are named, numbers are given. Invented people \
get names that fit their people and their time.
- The tone is sober and vivid, with weight. No jokes, no morals, no purple prose, and no "thee" and "thou".
- A choice in an event is a short spoken answer of the ruler: "He shall have his answer.", "Let the matter rest." """

opinions = set()  # the values of opinion that were used, each needs a modifier of its own


def opinion_name(value):
    return f"history_opinion_{'minus_' if value < 0 else ''}{abs(value)}"


def opinion(target, value):
    """What we think of a country from now on. It fades away over the years."""
    value = int(value)
    opinions.add(value)
    return f"add_opinion = {{ who = {target} modifier = {opinion_name(value)} }}"


def remember_opinions(effect):
    """Notes the opinions that a finished effect uses, so that they get their modifiers"""
    opinions.update(int(v) * (-1 if minus else 1) for minus, v in re.findall(r"history_opinion_(minus_)?(\d+)", effect))


def both(tag, value):
    """Two countries think better or worse of each other"""
    return [opinion(tag, value), "reverse_" + opinion(tag, value)]


def modifier(name, years):
    return f"add_country_modifier = {{ name = {name} duration = {365 * years} }}"


def opinion_file():
    return "".join(f"{opinion_name(v)} = {{\n\topinion = {v}\n\tyearly_decay = {max(1, abs(v) // 25)}\n}}\n" for v in sorted(opinions))


def modifier_file(more):
    """The modifiers above, and those that missions end in. more: [(name, script)]"""
    return "".join(f"{name} = {{ {script} }}\n" for name, script in [(n, s) for n, (_, s) in MODIFIERS.items()] + more)


def event_script(tag, key, picture, options, trigger=(), window=None, months=0):
    """An event that happens by itself within a window of years, or one that other events lead to."""
    lines = ["country_event = {", f"\tid = {NAMESPACE}.{key}", f"\ttitle = {NAMESPACE}.{key}.t", f"\tdesc = {NAMESPACE}.{key}.d",
             f"\tpicture = {picture}_eventPicture", "\tfire_only_once = yes"]
    if window:
        first, last = window
        lines += ["", "\ttrigger = {", f"\t\ttag = {tag}", f"\t\tis_year = {first}", f"\t\tNOT = {{ is_year = {last} }}"]
        lines += [f"\t\t{t}" for t in trigger] + ["\t}", "", f"\tmean_time_to_happen = {{ months = {months} }}"]
    else:
        lines.append("\tis_triggered_only = yes")
        lines.remove("\tfire_only_once = yes")
    texts = []
    for letter, (label, weight, effects) in zip("abcd", options):
        texts.append((f"{NAMESPACE}.{key}.{letter}", label))
        lines += ["", "\toption = {", f"\t\tname = {NAMESPACE}.{key}.{letter}", f"\t\tai_chance = {{ factor = {weight} }}"]
        lines += [f"\t\t{e}" for e in effects] + ["\t}"]
    return "\n".join(lines + ["}", ""]), texts


def loc(key, title, text):
    return [(f"{NAMESPACE}.{key}.t", title), (f"{NAMESPACE}.{key}.d", text)]


def later(key, days):
    """Another page of the same storyline, for the country that chooses or in a scope of its own"""
    return f"country_event = {{ id = @{key}@ days = {days} }}"


def fill(effect, ids):
    return re.sub(r"@(\w+)@", lambda m: f"{NAMESPACE}.{ids[m[1]]}", effect)
