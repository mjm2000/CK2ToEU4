"""Missions and decisions about what a country remembers. What they do is fixed here, the words can be Claude's."""
from script import MODIFIERS, STYLE, both, modifier
from shared import Page, Story, fit, inside, listing

LEGACY = "global_unrest = -1 legitimacy = 0.25 republican_tradition = 0.1 land_morale = 0.025"


def since_of(facts, rival):
    quarrel = facts.war_with(rival)
    if quarrel:
        return f"since {quarrel['name']} in {quarrel['year']}"
    held = next((facts.why[p] for p, owner in facts.claims.items() if owner == rival and " in " in facts.why[p]), None)
    return f"since the days when their land was {held}" if held else "for as long as anyone can remember"


def missions(facts):
    """Two columns, one about wars and one about rulers, or None if the country has nothing to remember."""
    ruler, war = facts.greatest, facts.wars[0] if facts.wars else None
    if not (ruler or war):
        return None
    mod, tag = facts.mod, facts.tag
    name = lambda t: inside(mod.name(t))
    rival, friend, faith = facts.rival, facts.friend, mod.faith(tag)
    pages, development = [], mod.weight(tag)

    def mission(key, column, icon, situation, title, text, trigger, effect, after=(), show=()):
        pages.append(Page(key, tag, situation, title, text, more={"column": column, "icon": icon, "trigger": trigger, "effect": effect, "after": after, "show": show}))

    house = f" of the house {ruler['house']}" if ruler and ruler["house"] else ""
    if war:
        outcome = {True: "which we won", False: "which we lost", None: "which was not decided when the chronicle ended"}[war["won"]]
        mission("muster", "wars", "mission_assemble_an_army",
                f"The realm brings its army to strength, with {war['name']} of {war['year']} in mind, {outcome}, fought under {war['ruler']}. Gives army tradition.",
                fit("The Lesson of ", war["lands"][0], limit=34) if war["lands"] and war["lands"][0] != "the throne" else "The Lesson of the Old War",
                f"In {war['year']}, under {war['ruler']}, we fought {war['name']} against {enemy_of(facts, war)}, {outcome}. The captains who were there agree on one "
                "thing: the levies came late, and too few of them. That is not to happen again.",
                ["army_size_percentage = 0.8"], ["add_army_tradition = 10", "add_prestige = 5"])
    else:
        mission("muster", "wars", "mission_assemble_an_army",
                f"The realm brings its army to strength, as it was under {ruler['name']}. Gives army tradition.",
                fit("The Banners of ", ruler["name"], limit=34),
                f"When {ruler['name']} called the banners, every village sent its men. The rolls of those years still lie in the chancery. Half of the names on them are "
                "ploughmen now, and their sons have never held a spear. The rolls are to be written anew.",
                ["army_size_percentage = 0.8"], ["add_army_tradition = 10", "add_prestige = 5"])
    if rival:
        them, claims = name(rival), [p for p, owner in facts.claims.items() if owner == rival][:3]
        since, gone = since_of(facts, rival), f"NOT = {{ exists = {rival} }}"
        lands = listing(mod.province(p) for p in claims)
        # What the rival has on the first day, so that the mission cannot be done before it begins.
        mission("rival", "wars", "mission_cannons_firing",
                f"We become a match for {them}, with whom there is a quarrel {since}. " + (f"Gives lasting claims on {lands}, which they hold." if claims else
                "Gives a reason for war against them."),
                fit("A Match for ", them, limit=34),
                f"There has been a quarrel between us and {them} {since}. They have had the longer arm in it, or have thought so. An envoy can say whatever he likes: he will "
                "be heard when our army is as large as theirs, and not a day before.",
                [f"OR = {{ {gone} army_size = {rival} }}", "army_size_percentage = 0.9"],
                [f"add_permanent_claim = {p}" for p in claims] or [f"if = {{ limit = {{ exists = {rival} }} add_casus_belli = {{ target = {rival} type = cb_insult months = 120 }} }}"],
                ["muster"], claims)
        if claims:
            mission("lands", "wars", "mission_conquer_50_development",
                    f"We hold {lands}, which {them} had: {'; '.join(mod.province(p) + ' ' + facts.why[p] for p in claims)}. Gives prestige and a proud army for years.",
                    fit("The ", mod.province(claims[0]), " Question", 34),
                    f"{lands} {'was' if len(claims) == 1 else 'were'} {facts.why[claims[0]]}. In the {faith['village']} there they still pray for a ruler of ours. A claim on parchment feeds the clerks. Only when our own men keep the gates will the matter be at an end.",
                    [f"owns_core_province = {p}" for p in claims], ["add_prestige = 25", modifier("history_proud_army", 15)], ["rival"], claims)
    last = "lands" if rival and claims else "rival" if rival else "muster"
    if ruler:
        lived = f"ruled {ruler['from']}-{ruler['to']}"
        deeds = f" and took land in war {ruler['gains']} times" if ruler["gains"] > 1 else ""
        mission("house", "rulers", "mission_early_game_buildings",
                f"Order at home, in the name of {ruler['name']}{house}, who {lived}{deeds}. Gives legitimacy and prestige.",
                fit("The Chair of ", ruler["name"], limit=34),
                f"{ruler['name']}{house} {lived}{deeds}. Judges still cite the verdicts of those years, and peasants still date their quarrels by them. Whoever sits in that "
                "chair now is measured by it, at every feast and at every bad harvest.",
                ["stability = 1", "NOT = { num_of_rebel_armies = 1 }"], ["add_legitimacy_equivalent = { amount = 10 }", "add_prestige = 5"])
        if friend:
            mission("friend", "rulers", "mission_alliances",
                    f"We keep the old friendship with {name(friend)} and find another ally. Gives diplomatic power and a better opinion of us.",
                    "The Old Friendship",
                    f"There are ties of oath and blood between us and {name(friend)}, older than the present rulers of either. Such ties wear thin if nobody "
                    "looks after them. Letters are to be written, daughters to be thought of, and a second seat to be set at the table.",
                    [f"OR = {{ alliance_with = {friend} NOT = {{ exists = {friend} }} }}", "num_of_allies = 2"], ["add_dip_power = 75", *existing(friend, both(friend, 30))], ["house"])
        goal = max(round(development * 1.3), development + 15)
        mission("surpass", "rulers", "mission_high_income",
                f"The realm grows beyond what {ruler['name']} left behind. Gives administrative power and money.",
                fit("Greater than ", ruler["name"], limit=34),
                f"The chroniclers call the reign of {ruler['name']} the great age of {name(tag)}, and mean it as a reproach. There were fewer mills then, fewer "
                "markets and fewer mouths. Let the clerks count again when we are done, and let them write down both numbers side by side.",
                [f"total_development = {goal}"], ["add_adm_power = 75", "add_years_of_income = 0.5"], ["friend"] if friend else ["house"])
        mission("legacy", "rulers", "mission_empire",
                f"The end of both columns: old wars settled, and the reign of {ruler['name']} equalled. Gives a lasting good for thirty years, under the same title.",
                fit("The Heirs of ", ruler["name"], limit=34),
                f"It is no longer said at court that everything was better under {ruler['name']}. The old wars have found their end, or at least their place in the "
                "chronicle, and the children in the street play at being the present ruler. That has not happened in living memory.",
                ["stability = 2", "prestige = 25"], [f"add_country_modifier = {{ name = history_legacy_{tag} duration = 10950 }}"], ["surpass", last])
    return Story(f"missions_{tag}", f"the missions of {mod.name(tag)}", "They are read in the mission tree, where a country sees what it could strive for. They say what is "
                 "to be achieved, and why it matters to those who remember.", pages, facts.lines, mod.start, STYLE, mod.name, title_length=34, low=180, high=420)


def enemy_of(facts, war):
    return inside(facts.mod.name(war["tag"])) if war["tag"] else war["enemy"]


def existing(tag, effects):
    """Effects on a country that may be gone by then"""
    return [f"if = {{ limit = {{ exists = {tag} }} {' '.join(effects)} }}"]


def mission_scripts(stories, mod):
    """(script, texts, [(modifier, script)])"""
    scripts, texts, modifiers = [], [], []
    for story in stories:
        tag = story.pages[0].tag
        rows = mod.own_series(tag)
        # The columns of the missions that everybody has are 2 to 4. Below the country's own missions, where there are least of them.
        columns = {"wars": min((1, 2), key=lambda s: (rows[s], s)), "rulers": min((5, 4), key=lambda s: (rows[s], -s))}
        names = {p.key: f"history_{tag}_{p.key}" for p in story.pages}
        row_of = {}
        for page in story.pages:  # below what it requires, and below the one above it in its column
            above = [row_of[a] for a in page.more["after"]] + [row_of[p.key] for p in story.pages if p.key in row_of and p.more["column"] == page.more["column"]]
            row_of[page.key] = 1 + max(above, default=max(rows[s] for s in columns.values()))
        for column, slot in columns.items():
            pages = [p for p in story.pages if p.more["column"] == column]
            if not pages:
                continue
            scripts += [f"history_{tag}_{column} = {{", f"\tslot = {slot}", "\tgeneric = no", "\tai = yes", f"\tpotential = {{ tag = {tag} }}", "\thas_country_shield = yes"]
            for page in pages:
                more, (title, words, _) = page.more, story.of(page)
                texts += [(names[page.key] + "_title", title), (names[page.key] + "_desc", words)]
                if page.key == "legacy":
                    texts.append((f"history_legacy_{tag}", title))
                    modifiers.append((f"history_legacy_{tag}", LEGACY))
                scripts += [f"\t{names[page.key]} = {{", f"\t\ticon = {more['icon']}", f"\t\tposition = {row_of[page.key]}",
                            "\t\trequired_missions = { " + " ".join(names[a] for a in more["after"]) + " }"]
                if more["show"]:
                    scripts.append("\t\tprovinces_to_highlight = { OR = { " + " ".join(f"province_id = {p}" for p in more["show"]) + f" }} NOT = {{ owned_by = {tag} }} }}")
                scripts += ["\t\ttrigger = {"] + [f"\t\t\t{t}" for t in more["trigger"]] + ["\t\t}", "\t\teffect = {"] + [f"\t\t\t{e}" for e in more["effect"]] + ["\t\t}", "\t}"]
            scripts += ["}", ""]
    return "\n".join(scripts), texts, modifiers


# ---------------------------------------------------------------- decisions

def decisions(facts):
    ruler, war = facts.greatest, facts.wars[0] if facts.wars else None
    mod, tag, rival, friend = facts.mod, facts.tag, facts.rival, facts.friend
    name, faith = lambda t: inside(mod.name(t)), mod.faith(tag)
    pages = []

    def decision(key, situation, title, text, effects, visible=(), allow=(), ai=1):
        pages.append(Page(key, tag, situation, title, text, more={"effects": effects, "visible": visible, "allow": allow, "ai": ai}))

    if war:
        place = war["lands"][0] if war["lands"] and war["lands"][0] != "the throne" else ""
        fought = f"{war['name']} of {war['year']}, fought under {war['ruler']} against {enemy_of(facts, war)}"
        decision("remember", f"A yearly day of remembrance for those who fell in {fought}. Costs money, slows the decay of army tradition for ten years. Can be repeated.",
                 fit("Remember ", place, limit=34) if place else "Remember the Fallen",
                 f"Those who fell in {fought}, have no day in the calendar and no light in the {faith['temple']}. The {faith['priest']} has offered both, for a modest gift. The veterans ask for one "
                 "thing more: that the names be read aloud.",
                 ["add_years_of_income = -0.15", modifier("history_remembrance", 10)], ["NOT = { has_country_modifier = history_remembrance }"], ["is_at_war = no", "years_of_income = 0.3"])
    if ruler:
        house = f" of the house {ruler['house']}" if ruler["house"] else ""
        decision("order", f"We found an order of honour in the name of {ruler['name']}{house}, who ruled {ruler['from']}-{ruler['to']}. Costs military power, gives army "
                 "tradition and prestige every year for twenty years.",
                 fit("The Order of ", ruler["name"], limit=34),
                 f"Twelve seats, a plain sword on a blue ribbon, and an oath on the tomb of {ruler['name']}{house}: that is what the marshals propose. The great families will quarrel over the "
                 "seats for a year, and then send their sons to earn them.",
                 ["add_mil_power = -50", modifier("history_order", 20)], ["NOT = { has_country_flag = history_order_founded }"], ["mil_power = 50", "prestige = 10"])
        pages[-1].more["effects"].append("set_country_flag = history_order_founded")
        decision("chronicle", f"A chronicle of the rulers from the beginning to this day, with the reign of {ruler['name']} at its heart. Costs administrative power, gives legitimacy and prestige.",
                 "The Chronicle of the Realm",
                 f"Three {faith['schools']} keep three chronicles, and in each of them {ruler['name']} dies another death. A learned man is to be given a room, a stove and the keys to all archives, and to "
                 "write down once and for all who we are and by what right we rule.",
                 ["add_adm_power = -50", "add_legitimacy_equivalent = { amount = 10 }", "add_prestige = 10", "set_country_flag = history_chronicle_written"],
                 ["NOT = { has_country_flag = history_chronicle_written }"], ["adm_power = 50", "is_at_war = no"])
    if rival:
        them, claims, since = name(rival), [p for p, owner in facts.claims.items() if owner == rival][:3], since_of(facts, rival)
        lands, settled = listing(mod.province(p) for p in claims), f"history_settled_{rival}"
        there = [f"exists = {rival}", f"NOT = {{ has_country_flag = {settled} }}"]
        peace = [f"NOT = {{ war_with = {rival} }}", f"NOT = {{ alliance_with = {rival} }}"]
        decision("press", f"We press our old case against {them}, open {since}. " + (f"Gives claims on {lands}. " if claims else "Gives a reason for war. ")
                 + "Costs diplomatic power and ruins relations. Rules out the reconciliation.",
                 "To Press the Old Claim",
                 f"There has been a quarrel between us and {them} {since}. The chancery has gathered every deed, oath and witness into one roll, eleven ells long. If it is "
                 "read out before their court it cannot be taken back, and nobody there will forgive the reading.",
                 ["add_dip_power = -50", f"set_country_flag = {settled}", *([f"add_permanent_claim = {p}" for p in claims] or
                  [f"add_casus_belli = {{ target = {rival} type = cb_insult months = 120 }}"]), *both(rival, -75)], there, ["dip_power = 50", "is_subject = no"] + peace)
        decision("bury", f"We bury the quarrel with {them}, open {since}. Costs prestige, improves relations both ways, and calms the realm for ten years. Rules out pressing the claim.",
                 "To Bury the Old Quarrel",
                 f"There has been a quarrel between us and {them} {since}. Those who began it are dust. Two {faith['priests']} have found a form of words that lets both sides swear without anyone "
                 "kneeling. The young nobles call it shameful. Their mothers do not.",
                 ["add_prestige = -10", f"set_country_flag = {settled}", *both(rival, 75), modifier("history_reconciled_realm", 10)], there, ["prestige = 0"] + peace)
    if friend:
        decision("kin", f"A feast for {name(friend)}, our old friend and kin. Costs money, improves relations both ways. Can be repeated after ten years.",
                 "A Feast for Old Friends",
                 f"It is long since anyone from {name(friend)} sat at our table, though our houses are tied by oath and blood. The steward has drawn up a list: forty oxen, "
                 "music for nine days, and rooms far apart for those who are not to meet.",
                 ["add_years_of_income = -0.15", *both(friend, 30), "set_country_flag = history_feast_held"],
                 [f"exists = {friend}", "OR = { NOT = { has_country_flag = history_feast_held } had_country_flag = { flag = history_feast_held days = 3650 } }"],
                 ["years_of_income = 0.3", f"NOT = {{ war_with = {friend} }}"])
        pages[-1].more["effects"].insert(0, "clr_country_flag = history_feast_held")
    if len(pages) < 2:
        return None
    return Story(f"decisions_{tag}", f"the decisions of {mod.name(tag)} about its past", "They are read in the list of decisions. The text says what would be done, and why some "
                 "want it.", pages, facts.lines, mod.start, STYLE, mod.name, title_length=34, low=150, high=360)


def decision_script(stories):
    """(script, texts)"""
    scripts, texts = ["country_decisions = {"], []
    for story in stories:
        for page in story.pages:
            more, (title, words, _), name = page.more, story.of(page), f"history_{page.tag}_{page.key}"
            texts += [(name + "_title", title), (name + "_desc", words)]
            scripts += [f"\t{name} = {{", "\t\tmajor = yes", "\t\tpotential = {", f"\t\t\ttag = {page.tag}"] + [f"\t\t\t{v}" for v in more["visible"]] + ["\t\t}", "\t\tallow = {"]
            scripts += [f"\t\t\t{a}" for a in more["allow"]] + ["\t\t}", "\t\teffect = {"] + [f"\t\t\t{e}" for e in more["effects"]] + ["\t\t}"]
            scripts += [f"\t\tai_will_do = {{ factor = {more['ai']} }}", "\t}", ""]
    return "\n".join(scripts + ["}", ""]), texts
