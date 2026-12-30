"""The storylines of history.py: old realms that rise again, and a great rivalry between the two strongest countries.

Who takes part, what follows on what and every effect are decided here. Claude only writes the words, and each page has built-in ones.
"""
import collections

from script import STYLE, both, event_script, fill, later, loc, modifier, opinion
from shared import Choice, Page, Story, fit, inside, listing, opening


# ---------------------------------------------------------------- old realms

def lost_realms(mod, tag):
    """[(country that is not on the map, its provinces here)], the largest first"""
    found = collections.defaultdict(list)
    for province in mod.lands[tag]:
        for other in mod.cores[province]:
            if other != tag and not mod.lands.get(other) and other in mod.tags and mod.name(other) != other:
                found[other].append(province)
    whole, taken, realms = mod.weight(tag) or 1, set(), []
    living = {mod.name(t) for t in mod.lands}
    for other, provinces in sorted(found.items(), key=lambda f: (-sum(mod.development[p] for p in f[1]), f[0])):
        share = sum(mod.development[p] for p in provinces) / whole
        if mod.capital(tag) in provinces or not 0.02 < share < 0.45 or taken & set(provinces) or mod.name(other) in living:
            continue
        taken |= set(provinces)
        realms.append((other, sorted(provinces)))
    return realms


def old_realms(mod, facts_of):
    stories = []
    for place, tag in enumerate(mod.largest(30)):
        if len(stories) == 6:
            break
        realms = lost_realms(mod, tag)[:2]
        if not realms:
            continue
        pages = [page for i, (other, land) in enumerate(realms) for page in return_of(mod, tag, other, land, mod.start + 3 + 4 * (place % 5) + 15 * i)]
        names = listing(inside(mod.name(o)) for o, _ in realms)
        stories.append(Story(f"realms_{tag}", f"the old realms in {inside(mod.name(tag))}",
                             f"A storyline of linked events: {names}, now without a ruler of their own, want one again.", pages,
                             [f"{mod.name(o)} would hold: {', '.join(mod.province(p) for p in land[:6])}." for o, land in realms] + facts_of(tag).lines,
                             mod.start, STYLE, mod.name))
    return stories


def return_of(mod, tag, other, land, begins):
    us, home, them = inside(mod.name(tag)), inside(mod.name(other)), mod.adjective(other)
    place = max(land, key=lambda p: mod.development[p])
    town, faith = mod.province(place), mod.faith(tag)
    oath, rising, diet = f"OATH_{other}", f"RISING_{other}", f"DIET_{other}"
    rebels = f"{place} = {{ spawn_rebels = {{ type = nationalist_rebels size = 2 friend = {other} }} }}"
    free = [f"release = {other}", f"if = {{ limit = {{ exists = {other} }} {opinion(other, 50)} reverse_{opinion(other, 75)} }}"]
    return [
        Page(oath, tag, f"Nobles have sworn an oath in {town} to give {home} a ruler of its own again. No blood has been shed yet.",
             fit("The Oath of ", town),
             f"There was a time when {home} had a ruler of its own, and the old people still count the years by it. On the feast of the harvest forty nobles met in a "
             f"barn near {town}, laid their hands on an old banner and swore to raise it again. One of them could not keep the secret from his {faith['confidant']}. Now it lies on our table, "
             "with all forty names.",
             [Choice("Bring me the forty.", "arrest the nobles: strong for now, but it will come to a rising", 45,
                     ["add_prestige = 5", modifier("history_open_unrest", 3), later(rising, 400)]),
              Choice("Let them have their old laws.", "confirm the old laws and a diet of their own: costs prestige, calms the land", 40,
                     ["add_prestige = -10", "add_adm_power = -25", later(diet, 1500)]),
              Choice("Forty men in a barn?", "do nothing: they grow bolder", 15, [later(rising, 900)])],
             "COURT", [f"NOT = {{ exists = {other} }}", "is_at_war = no", f"owns = {place}"], 60, f"{begins}-{begins + 25}"),
        Page(rising, tag, f"The banner of {home} flies over {town}, and armed men gather under it. It can be put down, at a price.",
             fit("The Banner over ", town),
             f"The banner was hoisted in {town} at dawn, and by noon the drums were beating in every {them} village. The captain of the guard has shut himself in the tower "
             "with thirty men and food for two weeks. A herald brings the demands: their own ruler, their own courts, and no more grain for our garrisons. He was "
             "polite, and he was well armed.",
             [Choice("Hang the herald's masters.", "fight: rebels take the field, to be beaten by our army", 75, ["add_army_tradition = 3", rebels]),
              Choice(f"Then let {home} go."[:50], f"accept the independence of {home}: lose the land, keep the peace and gain a friendly neighbour", 25, free + ["add_prestige = -20"])],
             "ANGRY_MOB"),
        Page(diet, tag, f"The diet we granted sits in {town} and asks, politely, for a ruler of its own for {home}.",
             fit("The Diet of ", town),
             f"We gave {home} its diet back so that it might quarrel about mills and tolls. For four years it did. This spring it chose a speaker, and the speaker has "
             f"ridden here with a letter: {home} thanks {us} for its protection, and asks to have a ruler of its own again, as a friend and neighbour. He "
             "is waiting in the lower hall and has refused a chair.",
             [Choice("He shall wait a long time.", "refuse: the court is pleased, the land will rise", 55, ["add_prestige = 5", later(rising, 300)]),
              Choice("Go, then, and in friendship.", f"let {home} go in friendship: lose the land, gain a friend and a calm realm", 45, free + [modifier("history_reconciled_realm", 10)])],
             "ADVISOR"),
    ]


# ---------------------------------------------------------------- the great rivalry

def between(mod, a, b, only_near=False):
    """A weaker country between them that belongs to neither"""
    near = mod.neighbours()
    tied = set(mod.overlord) | set(mod.overlord.values()) | {a, b} | set(mod.largest(5))
    free = [t for t in mod.title if t not in tied and t in mod.tags]
    middle = [t for t in free if t in near[a] and t in near[b]]
    if not middle and b in near[a]:
        middle = [t for t in free if t in near[a] or t in near[b]]
    if not middle and not only_near:
        middle = [t for t in free if t in near[a] or t in near[b]] or free
    return max(middle, key=lambda t: (min(mod.weight(t), mod.weight(b) / 4), t), default=None)


def great_rivalry(mod, facts_of):
    strongest = mod.largest(8)
    # The two strongest that are neighbours, or have a weaker neighbour in common. Two giants at the ends of the world have no rivalry.
    pairs = [(p, q) for i, p in enumerate(strongest) for q in strongest[i + 1:] if between(mod, p, q, only_near=True)]
    pair = max(pairs, key=lambda pair: min(map(mod.weight, pair)), default=strongest[:2])
    if len(pair) < 2:
        return []
    a, b = pair
    x = between(mod, a, b)
    if not x:
        return []
    us, them, land = (inside(mod.name(t)) for t in (a, b, x))
    town = mod.province(mod.capital(x))
    begins = mod.start + 4
    there = [f"exists = {x}", f"exists = {b}", f"NOT = {{ war_with = {b} }}", f"NOT = {{ war_with = {x} }}", f"NOT = {{ alliance_with = {b} }}", "is_subject = no"]
    war = facts_of(a).war_with(b)
    past = f" Neither court has forgotten {war['name']} of {war['year']}." if war else ""
    ask = lambda tag, key, days: f"{tag} = {{ {later(key, days)} }}"

    def treaty(key, me, other, title, text, picture):
        name = inside(mod.name(other))
        return Page(key, me, f"{opening(name)} proposes that both powers swear to leave {land} alone.", title, text,
                    [Choice("So be it. We swear.", f"swear: both leave {land} alone, relations improve, the young nobles grumble", 65,
                            ["add_prestige = -5", "add_dip_power = 50", *both(other, 75), f"if = {{ limit = {{ exists = {x} }} {opinion(x, 25)} }}"]),
                     Choice("We swear nothing.", "refuse: the rivalry goes on, colder than before", 35, ["add_army_tradition = 5", *both(other, -50)])], picture)
    pages = [
        Page("OPEN", a, f"The ruler of {land}, a weaker country between us and {them}, asks for our protection. {opening(them)} will not like it.",
             fit("The Envoy from ", town),
             f"An envoy of {land} came by the back stairs, in the coat of a wool merchant. His ruler feels old, and the neighbours have begun to count his "
             f"castles. He asks for captains, for silver, and above all for a letter with our seal that can be shown to others.{past} In the court of {them} they have "
             f"their own plans for {town}, and they are not patient people.",
             [Choice("Give him the letter.", f"send captains and silver: wins {land}, alarms {them}", 70,
                     ["add_years_of_income = -0.2", *both(x, 50), "reverse_" + opinion(b, -50), ask(b, "ANSWER", 60)]),
              Choice("Silver, but no seal.", f"help in secret: cheaper, but {them} will hear of it", 30, ["add_years_of_income = -0.1", *both(x, 25), ask(b, "ANSWER", 200)])],
             "DIPLOMACY", there, 60, f"{begins}-{begins + 25}"),
        Page("ANSWER", b, f"Captains in the pay of {us} have been seen in {town}, the capital of {land}, which we count among our own friends.",
             fit("Strangers in ", town),
             f"A horse dealer who has never lied to us counted them himself: eleven captains of {us}, drilling the pikemen of {land} behind the walls of {town}. Until last "
             f"year the same men bought their horses from us. The marshal wants to ride at once. The chancellor wants to write first. {opening(us)}, when asked, knows "
             "nothing about any captains.",
             [Choice("Send captains of our own.", f"compete: court {land} ourselves", 50,
                     ["add_years_of_income = -0.2", f"if = {{ limit = {{ exists = {x} }} {' '.join(both(x, 40))} }}", "reverse_" + opinion(a, -40), ask(a, "CRISIS", 500)]),
              Choice("Write, and write sharply.", "protest before all courts: prestige, and ruined relations", 35, ["add_prestige = 10", *both(a, -60), ask(a, "CRISIS", 300)]),
              Choice("Offer them a meeting.", "offer a treaty: looks weak, may keep the peace", 15, ["add_prestige = -10", *both(a, 25), ask(a, "TREATY", 120)])], "SPY"),
        Page("CRISIS", a, f"Our captains in {town} have been murdered at table. The trail seems to lead to {them}. Nothing is proved.",
             fit("The Supper at ", town),
             f"Four of our captains sat down to supper in {town} and did not get up again. The cook has vanished. In his chest they found a purse with coins of {them}, which "
             f"proves much or nothing, for such coins are taken everywhere. The widow of the eldest has come to court in black and will not leave the gate. The council has "
             "sat since midnight, and nobody wants to be the one who hesitated.",
             [Choice("Call the banners.", f"arm and send {them} an ultimatum", 55,
                     ["add_army_tradition = 5", "add_yearly_manpower = 0.5", ask(b, "ULTIMATUM", 60)]),
              Choice("Find me that cook first.", "wait for proof: disappoints the army, opens the way to a treaty", 45, ["add_prestige = -10", "add_dip_power = 25", ask(b, "TREATY_B", 200)])],
             "ASSASSINATION"),
        Page("ULTIMATUM", b, f"{opening(us)} demands within forty days the men behind the murders in {town}, and that we leave {land} for good.",
             "Forty Days",
             f"The herald of {us} read his letter standing and in a loud voice, so that the pages could hear it. Within forty days we are to hand over three men of our council, "
             f"call our friends home from {town}, and swear never to go there again. He laid a glove on the table, very gently. It is still lying there. No one "
             "has wanted to touch it.",
             [Choice("Send him back his glove.", f"refuse: {us} gets a reason for war against us and we against them", 50,
                     ["add_prestige = 15", modifier("history_proud_army", 5), f"add_casus_belli = {{ target = {a} type = cb_insult months = 60 }}",
                      f"{a} = {{ add_casus_belli = {{ target = {b} type = cb_insult months = 60 }} }}", *both(a, -100)]),
              Choice("We bow, this once.", "give in: peace, and a humiliation that will be felt at court for years", 50,
                     ["add_prestige = -25", modifier("history_quarrel_at_court", 5), ask(a, "TRIUMPH", 20)])], "BORDER_TENSION"),
        Page("TRIUMPH", a, f"{opening(them)} has given in. {opening(land)} looks to us alone now.",
             "Three Men in a Cart",
             f"They came on the thirty-ninth day: three men in a cart, with a letter that calls us friend and brother. In {town} they dance in the streets, and here the kitchens are open to all until "
             f"the new moon. The old chancellor does not feast. He says that a lion which has once been led on a rope remembers the rope.",
             [Choice("Let them ring.", "enjoy the triumph", 60, ["add_prestige = 20", modifier("history_proud_army", 5), f"if = {{ limit = {{ exists = {x} }} {' '.join(both(x, 40))} }}"]),
              Choice("Send the three home, with gifts.", f"spare {them} the shame: less glory, better relations", 40, ["add_prestige = 5", "add_dip_power = 50", *both(b, 60)])], "FEAST"),
        treaty("TREATY", a, b, fit("The Meeting at ", town),
               f"Both rulers have pitched their tents on an island in the river near {town}, because neither would cross it to the other. The {mod.faith(a)['priests']} have written nine articles: no "
               f"captains in {land}, no silver in secret, and quarrels to be judged by three old men. {opening(them)} would swear today. Our own marshal says that he "
               "has seen many oaths, and that most of them are dead.", "GENERALS_DISCUSSING"),
        treaty("TREATY_B", b, a, "The Three Old Men",
               f"The cook has been found, and has told four different stories. Both courts are quietly glad of it. {opening(us)} now proposes an oath: no captains in {land}, no "
               "silver in secret, and three old men to judge whatever comes up. Our envoy writes that they mean it, this time. The marshal says that this is what worries him.", "RELIGION"),
    ]
    history = [f"The two powers are {mod.name(a)} and {mod.name(b)}. The country between them is {mod.name(x)}."]
    return [Story("great_rivalry", f"the great rivalry of {us} and {them}", f"A storyline of linked events: the two powers compete for {land}, up to an oath or a war.",
                  pages, history + facts_of(a).lines + [""] + facts_of(b).lines, mod.start, STYLE, mod.name)]


def event_pages(story, mod, first):
    """(script, texts, [line for the list]) with event numbers from first on"""
    ids = {p.key: first + i for i, p in enumerate(story.pages)}
    scripts, texts, listed = [f"# {story.title}\n"], [], []
    for page in story.pages:
        title, text, labels = story.of(page)
        window = tuple(map(int, page.when.split("-"))) if page.when else None
        options = [(name, c.weight, [fill(e, ids) for e in c.effects]) for name, c in zip(labels, page.choices)]
        script, more = event_script(page.tag, ids[page.key], page.picture, options, page.trigger, window, page.months)
        scripts.append(script)
        texts += loc(ids[page.key], title, text) + more
        listed.append(f"{ids[page.key]}  {page.tag}  {page.when or 'follows'}  {title}")
    return "\n".join(scripts), texts, listed
