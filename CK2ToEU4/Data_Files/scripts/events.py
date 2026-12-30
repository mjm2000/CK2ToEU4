"""The effects, conditions and script of the free events in Europa Universalis IV."""
from script import MODIFIERS, both, event_script, loc, modifier, opinion
from shared import Events, need

PAST = {
    "relic": "a sword, a crown or a bone of a named ruler turns up, and somebody claims it",
    "chronicle": "a chronicler or a preacher tells the story of a named ruler or war in a way that suits somebody",
    "claimant": "a man or a woman appears who claims descent from a named ruler or an earlier ruling house",
    "deed": "an old charter, oath or testament of a named ruler is found and must be honoured or burned"}
PROBLEM = {
    "nobles": "families who won or lost by a named war or a change of the ruling house quarrel at court",
    "veterans": "the captains or widows of a named war want their due",
    "church": "the clergy judges a named ruler, a marriage or a war",
    "town": "a town has rights from a named ruler and insists on them",
    "province": "a part of the country that was once another's keeps its own customs"}
STAKES = {
    "border": "an incident at the border with a country that holds land of the L facts or was an enemy in the W facts",
    "marriage": "a match, a treaty or an old friendship with a named country is put to the test",
    "plot": "a foreign court is caught paying nobles of ours",
    "rising": "a party that swears by a named ruler takes up arms"}


class EU4Events(Events):
    KINDS = (PAST, PROBLEM, STAKES)
    NUMBERS = {"prestige": (-30, 30), "stability": (-2, 1), "income": (-100, 100), "adm_power": (-100, 100), "dip_power": (-100, 100), "mil_power": (-100, 100),
               "legitimacy": (-20, 20), "army_tradition": (-15, 15), "manpower": (-50, 50), "war_exhaustion": (-2, 3), "corruption": (-1, 2),
               "opinion": (-100, 100), "our_opinion": (-100, 100)}
    OTHER_EFFECTS = ["claim", "casus_belli", "mood", "rebels"]
    CONDITIONS = ["at_peace", "at_war", "at_war_with (tag)", "not_at_war_with (tag)", "allied_with (tag)", "not_allied_with (tag)"]
    RARE = ("claim", "casus_belli", "rebels")
    GAINS = {"prestige": 1, "stability": 1, "income": 1, "adm_power": 1, "dip_power": 1, "mil_power": 1, "legitimacy": 1, "army_tradition": 1, "manpower": 1,
             "war_exhaustion": -1, "corruption": -1, "opinion": 1}
    HEAVY = {"opinion": 50, "stability": 1, "prestige": 20, "claim": 0, "casus_belli": 0, "mood": 0, "rebels": 0}
    WINDOW, SPAN = 80, (10, 25)

    def explain(self):
        return ("- prestige -30..30, stability -2..1, income in percent of a year's income -100..100, adm_power, dip_power and mil_power -100..100, legitimacy -20..20, "
                "army_tradition -15..15, manpower in percent of a year's recruits -50..50, war_exhaustion -2..3, corruption -1..2. Ordinary events use a third of the range.\n"
                "- opinion: value -100..100 with \"tag\", both countries think better or worse of each other. our_opinion: the same, but only we think so.\n"
                "- claim: a lasting claim on \"province\", a number from the L facts. At most one choice in all your events.\n"
                "- casus_belli: a reason for war against \"tag\" for \"months\" 12..120. At most one choice in all your events. Dangerous.\n"
                "- rebels: value 1..3 is their strength. They rise in the country at once. At most one choice in all your events. Dangerous.\n"
                "- mood: a mood of the country for \"months\" 24..240, \"mood\" is one of: " + "; ".join(f"{k} ({v[0]})" for k, v in MODIFIERS.items()))

    def fields(self):
        return {"province": {"type": "integer"}, "mood": {"enum": sorted(MODIFIERS)}, "months": {"type": "integer"}}

    def effect(self, item):
        kind = item["type"]
        if kind in self.NUMBERS:
            value = self.number(item)
            if kind in ("income", "manpower"):
                return f"add_{'years_of_income' if kind == 'income' else 'yearly_manpower'} = {value / 100:g}"
            if kind in ("war_exhaustion", "corruption"):
                return f"add_{kind} = {value:g}"
            value = round(value) or (1 if value > 0 else -1)
            if kind == "opinion":
                return " ".join(both(self.tag(item), value))
            if kind == "our_opinion":
                return opinion(self.tag(item), value)
            return f"add_legitimacy_equivalent = {{ amount = {value} }}" if kind == "legitimacy" else f"add_{kind} = {value}"
        if kind == "claim":
            province = item.get("province")
            need(province in self.facts.claims, f"claim: province {province} is not in the L facts")
            need(self.facts.tag not in self.mod.cores[province], f"claim: {self.mod.province(province)} is already our core")
            self.trigger(f"NOT = {{ owns = {province} }}")
            return f"add_permanent_claim = {province}"
        if kind == "casus_belli":
            tag = self.tag(item)
            self.trigger(f"NOT = {{ war_with = {tag} }}")
            return f"add_casus_belli = {{ target = {tag} type = cb_insult months = {min(max(self.months(item), 12), 120)} }}"
        if kind == "rebels":
            value = item.get("value")
            need(isinstance(value, (int, float)) and 1 <= value <= 3, "rebels: value must be 1 to 3")
            kind = "noble_rebels" if self.facts.tag not in self.mod.republics else "pretender_rebels"
            return f"random_owned_province = {{ limit = {{ is_capital = no }} spawn_rebels = {{ type = {kind} size = {value:g} }} }}"
        need(kind == "mood" and item.get("mood") in MODIFIERS, f"unknown effect {kind} {item.get('mood', '')}")
        return modifier(item["mood"], max(2, round(self.months(item) / 12)))

    def condition(self, item):
        kind = item["type"]
        words = {"at_war_with": "war_with", "allied_with": "alliance_with"}
        if kind in ("at_peace", "at_war"):
            self.trigger(f"is_at_war = {'yes' if kind == 'at_war' else 'no'}")
            need(not {"is_at_war = yes", "is_at_war = no"} <= set(self.triggers), "two of its conditions exclude each other")
        elif kind in words:
            self.trigger(f"{words[kind]} = {self.tag(item)}")
        else:
            need(kind.removeprefix("not_") in words, f"unknown condition {kind}")
            self.trigger(f"NOT = {{ {words[kind.removeprefix('not_')]} = {self.tag(item)} }}")

    def script(self, event, key, title, text, options):
        first, last = event["from_year"], event["to_year"]
        # Four half-lives fit in the window, so nineteen out of twenty events happen.
        script, more = event_script(self.facts.tag, key, event["picture"], options, self.triggers, (first, last), (last - first) * 3)
        return script, loc(key, title, text) + more
