#!/usr/bin/env python3
"""Puts the Divided Colonies mod into a converted mod, so that one mod holds both.

    divided_colonies.py MOD_FOLDER [--from DIVIDED_COLONIES_FOLDER_OR_ZIP]

MOD_FOLDER is the converter's output. The newest version of Divided Colonies is downloaded from its home on GitHub and kept in the folder
DividedColoniesDownload next to the converter. Without a connection the last download is used, or else the newest copy among the mods of
EU4. A folder DividedColonies next to the converter comes before all of them: put a version there to keep to it.
The history of the save always wins. Where both mods use a tag or a culture name for different things, the one of Divided Colonies gets a
new name, and files that both have changed are merged. The submods with the nations of more peoples come along for those peoples that live
on the Atlantic in this save.
"""
import argparse, collections, difflib, io, itertools, json, re, struct, sys, urllib.request, zipfile
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I leaves it out
from eu4mod import Mod, find_eu4
from shared import Problem, log, read, settings, tree

NAME = "Divided Colonies"
HOME = "https://api.github.com/repos/mjm2000/divided-colonies"
DOWNLOAD = Path("DividedColoniesDownload")
LEFT_OUT = ("submods/", "tools/", "history/wars/", "history/diplomacy/", "common/bookmarks/")  # tools of the mod, and the history that the save replaces
SCRIPTS = (".txt", ".gfx", ".gui", ".lua", ".csv", ".yml", ".asset")
RELIGIONS = "common/religions/00_religion.txt"
VANILLA_RELIGIONS = "common/religions/!-1_vanilla_religions.txt"  # where the converter keeps the religions of the game
STRIPS = ("country_icon_religion", "icon_religion", "icon_religion_small", "province_view_religion")
TAG = re.compile(r'^\s*([A-Z][A-Z0-9]{2})\s*=\s*"([^"]+)"', re.M)
# provinces of Europe and Morocco on the Atlantic, the Channel, and the North and Norwegian Seas
SHORE = set(map(int, """13 15 20 21 23 24 44 54 55 87 89 90 96 97 98 99 100 167 168 169 170 171 172 173 174 206 207 209 224 225 227 229 230 231 233 234 235 236 238
239 241 242 243 244 246 247 248 249 251 252 253 313 315 334 335 342 345 347 348 367 368 369 370 371 372 373 374 375 376 1110 1744 1745 1748
1749 1751 1776 1777 1851 1860 1865 1874 1931 1955 1978 1979 1984 2425 2464 2466 2469 2470 2752 4110 4111 4118 4119 4121 4130 4141 4145 4257
4258 4361 4362 4363 4364 4365 4367 4368 4369 4371 4373 4374 4375 4378 4380 4381 4382 4383 4385 4386 4554 4555 4556 4561 4563 4564 4568 4787""".split()))
# cultures that only converted games have: they count as a people that Divided Colonies knows
KIN = {
    "english": "anglo_saxon northumbrian mercian wessexian essexian east_anglian ecgfrithian britannian anglo_suebi",
    "scottish": "pictish", "irish": "hibernic", "normand": "normand_norse",
    "cosmopolitan_french": "outremer frankish gaulic gallic belgae old_burgundian cenabian atrebatian frencharab zarphatic",
    "castillian": "iberic turdetanian hispanic visigothic vandal celtiberian sephardi", "galician": "suebi", "portugese": "lusitanian",
    "norwegian": "elsinorian holmgardrian marisbaltician miklagardrian serklandic romsborgian", "swedish": "ruotsish",
    "saxon": "german alsatian sudeten theodisc ashkenazi old_prussian", "tuscan": "italian old_lombard wenedyk romano_african",
    "russian": "russian_culture ilmenian severian", "ruthenian": "volhynian", "czech": "strombian", "romanian": "aromanian",
    "croatian": "arbereshe", "latvian": "zvejian aestian",
}
NO_TAGS = {"AND", "NOT", "AUX", "CON", "NUL", "PRN", "NAT", "PIR", "REB", "HRE", "YES", "THE", "ALL", "ADM", "DIP", "MIL"}


# ---------------------------------------------------------------- the mod, as a folder or an archive

def files_of(source):
    """{path within the mod: bytes} of a mod folder or a zip. In a zip from GitHub the mod is one folder down."""
    if source.is_dir():
        found = {p.relative_to(source).as_posix(): p for p in source.rglob("*") if p.is_file()}
        return {name: p.read_bytes() for name, p in found.items() if wanted(name)}
    with zipfile.ZipFile(source) as archive:
        entries = [i for i in archive.infolist() if not i.is_dir()]
        tops = {i.filename.split("/")[0] for i in entries}
        top = tops.pop() + "/" if len(tops) == 1 and not any(i.filename.startswith("common/") for i in entries) else ""
        return {i.filename[len(top):]: archive.read(i) for i in entries if wanted(i.filename[len(top):])}


def wanted(name):
    parts = PurePosixPath(name).parts
    if len(parts) < 2 or ".." in parts or name.startswith("/") or any(p.startswith(".") for p in parts):
        return False
    return not name.startswith(LEFT_OUT) or name.startswith("submods/") and len(parts) > 3


def fetch(address, timeout=30):
    request = urllib.request.Request(address, headers={"User-Agent": "CK2ToEU4-converter"})
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return answer.read()


def newest():
    """(the archive of the newest version on GitHub, what to call it). The newest is the branch with the latest commit."""
    kept, note = DOWNLOAD / "divided_colonies.zip", DOWNLOAD / "version.json"
    try:
        known = json.loads(note.read_text("utf-8")) if note.is_file() and zipfile.is_zipfile(kept) else {}
    except (OSError, ValueError):
        known = {}
    try:
        heads = [b["commit"]["sha"] for b in json.loads(fetch(f"{HOME}/branches?per_page=100"))]
        dates = {}
        for sha in heads[:20]:
            dates[json.loads(fetch(f"{HOME}/commits/{sha}"))["commit"]["committer"]["date"]] = sha
        date = max(dates)
        if known.get("sha") != dates[date]:
            log(f"Downloading the newest {NAME}, of {date[:10]}.")
            data = fetch(f"{HOME}/zipball/{dates[date]}", 300)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if archive.testzip() or not any("/common/country_tags/" in n for n in archive.namelist()):
                    raise Problem("the download is damaged")
            DOWNLOAD.mkdir(exist_ok=True)
            kept.with_suffix(".new").write_bytes(data)
            kept.with_suffix(".new").replace(kept)
            known = {"sha": dates[date], "date": date}
            note.write_text(json.dumps(known), "utf-8")
        return kept, f"the newest version, of {date[:10]} ({known['sha'][:7]})"
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, Problem) as problem:
        log(f"The newest {NAME} could not be downloaded: {problem}", "WARNING")
        return (kept, f"the last download, of {known['date'][:10]} ({known['sha'][:7]})") if known else None


def age(path):
    """When a copy of the mod was last changed."""
    if path.is_file():
        return path.stat().st_mtime
    return max((p.stat().st_mtime for folder in ("common", "events", "decisions") for p in (path / folder).rglob("*.txt")), default=0)


def find_mod():
    """(folder or archive, what to call it)"""
    beside = Path("DividedColonies")
    if (beside / "common").is_dir():
        return beside, "the version in the folder DividedColonies"
    return newest() or installed()


def installed():
    """The newest copy among the mods of EU4. There can be several: from the Workshop, and by hand."""
    found = []
    mods = Path(settings().get("targetGameModPath", ""))
    for file in sorted(mods.glob("*.mod")) if mods.is_dir() else ():
        facts = dict((k, v) for k, v in tree(read(file)) if k)
        if facts.get("name") != NAME:
            continue
        place = facts.get("path") or facts.get("archive")
        if place:
            path = Path(str(place).replace("\\", "/"))
            path = path if path.is_absolute() else mods.parent / path
            if (path / "common").is_dir() or path.is_file():
                found.append(path)
    if not found:
        raise Problem(f"{NAME} was not found among the mods in {mods} either. Subscribe to it, or put its files in a folder DividedColonies next to the converter.")
    best = max(found, key=age)
    return best, f"the copy among your mods ({best.name})"


def text_of(data):
    """(text, encoding) of a script. The encoding is needed to write it back as it was."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig"), "utf-8-sig"
    try:
        return data.decode("cp1252"), "cp1252"
    except UnicodeDecodeError:
        return data.decode("latin-1"), "latin-1"


# ---------------------------------------------------------------- merging

def merge(base, ours, theirs):
    """Our lines with the changes that theirs made to base, and how many of these did not fit."""
    strip = lambda lines: [re.sub(r"\s+", " ", re.sub(r"#.*", "", line)).strip() for line in lines]
    base, ours, theirs = (text.replace("\r\n", "\n").split("\n") for text in (base, ours, theirs))
    place = {}  # line of base -> the same line of ours
    for a, b, size in difflib.SequenceMatcher(None, strip(base), strip(ours), False).get_matching_blocks():
        place.update((a + i, b + i) for i in range(size))
    changes, lost = [], 0
    for kind, a1, a2, b1, b2 in difflib.SequenceMatcher(None, strip(base), strip(theirs), False).get_opcodes():
        if kind == "equal" or not any(strip(base[a1:a2]) + strip(theirs[b1:b2])):  # the same, or nothing but comments
            continue
        spots = [place.get(i) for i in range(a1, a2)]
        if kind == "insert":
            before, after = place.get(a1 - 1), place.get(a1)
            start = end = before + 1 if before is not None else after
        else:
            start, end = (spots[0], spots[-1] + 1) if None not in spots and spots[-1] - spots[0] == a2 - a1 - 1 else (None, None)
        if start is None:
            lost += 1
        else:
            changes.append((start, end, theirs[b1:b2]))
    for start, end, lines in sorted(changes, key=lambda c: c[0], reverse=True):
        ours[start:end] = lines
    return "\n".join(ours), lost


def picture(data):
    """(width, height, rows) of an uncompressed 32 bit DDS picture."""
    height, width = struct.unpack_from("<II", data, 12)
    bits = struct.unpack_from("<I", data, 88)[0]
    if data[:4] != b"DDS " or bits != 32 or struct.unpack_from("<I", data, 80)[0] & 4 or len(data) < 128 + width * height * 4:
        raise Problem("a strip with religion icons has an unexpected format")
    return width, height, [data[128 + y * width * 4:128 + (y + 1) * width * 4] for y in range(height)]


def join_strips(ours, theirs, known):
    """Our strip of square icons, followed by theirs from the known-th on."""
    width, height, rows = picture(ours)
    _, their_height, their_rows = picture(theirs)
    if height != their_height:
        raise Problem("the strips with religion icons have different heights")
    rows = [a + b[known * height * 4:] for a, b in zip(rows, their_rows)]
    header = bytearray(ours[:128])
    struct.pack_into("<II", header, 16, len(rows[0]) // 4, len(rows[0]))  # width and bytes per row
    struct.pack_into("<I", header, 8, struct.unpack_from("<I", header, 8)[0] & ~0x20000)
    struct.pack_into("<I", header, 28, 0)  # no smaller copies
    return bytes(header) + b"".join(rows)


class Merger:
    def __init__(self, folder, source):
        self.mod = Path(folder).resolve()
        if not (self.mod / "history/provinces").is_dir():
            raise Problem(f"{self.mod} is not a converted mod.")
        self.eu4 = find_eu4()
        if not self.eu4:
            raise Problem("Europa Universalis IV was not found.")
        self.data = Mod(self.mod)
        self.files = files_of(source)
        self.packs = collections.defaultdict(dict)
        for name in [n for n in self.files if n.startswith("submods/")]:
            _, pack, inside = name.split("/", 2)
            self.packs[pack][inside] = self.files.pop(name)
        self.kept, self.new_names = 0, {}

    def vanilla(self, name):
        path = self.eu4 / name
        return path if path.is_file() else None

    def write(self, name, data):
        path = self.mod / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def run(self):
        if not any(name.startswith("common/country_tags/") for name in self.files):
            raise Problem(f"this copy of {NAME} has no countries")
        if (self.mod / "common/scripted_effects/dc_merged.txt").exists():
            raise Problem(f"{NAME} is already part of this mod")
        self.more_peoples()
        self.rename()
        self.kin()
        self.religions()
        self.countries()
        self.provinces()
        for name, data in self.files.items():
            if (self.mod / name).exists():
                self.kept += 1
            else:
                self.write(name, data)
        self.write("common/scripted_effects/dc_merged.txt", f"# {NAME} was put into this mod by scripts/divided_colonies.py\n".encode())
        names = ", ".join(f"{old} is now {new}" for old, new in sorted(self.new_names.items()))
        log(f"Added {NAME} with {len(self.tags)} countries." + (f" To avoid mix-ups: {names}." if names else ""))

    # ------------------------------------------------ who lives on the Atlantic

    def more_peoples(self):
        """Adds the submods whose peoples have a country on the Atlantic. A submod only fills files that the mod has empty."""
        homes = {tag for number, tag in self.data.owner.items() if number in SHORE}
        cultures = self.cultures_of(homes)
        base = {own: known for known, others in KIN.items() for own in others.split()}
        cultures |= {base[c] for c in cultures if c in base}
        slots = {name for name in self.files if "/dc_pack_" in name}
        fills = {pack: {name for name in files if "/dc_pack_" in name} for pack, files in self.packs.items()}
        added = []
        for pack, files in sorted(self.packs.items()):
            rest = set().union(*(f for other, f in fills.items() if len(f) < len(fills[pack])))
            if not fills[pack] or not fills[pack] <= slots or fills[pack] <= rest:  # of an older version, or since split into smaller ones
                continue
            theirs = {c for name, data in files.items() if name.startswith("decisions/") for c in re.findall(r"\bprimary_culture = (\w+)", text_of(data)[0])}
            if theirs & cultures:
                self.files.update(files)
                added.append(re.sub("^dc_|_colonizers$", "", pack).replace("_", " "))
        if added:
            log(f"Peoples on the Atlantic that get colonial nations of their own, besides the usual ones: {', '.join(added)}.")

    def cultures_of(self, tags):
        found = set()
        for path in (self.mod / "history/countries").glob("*.txt"):
            if path.name[:3] in tags:
                found.update(v for k, v in tree(read(path)) if k == "primary_culture")
        return found

    def kin(self):
        """Lets the cultures that only converted games have form the nations of their closest relatives."""
        there = {name for path in (self.mod / "common/cultures").glob("*.txt") for _, group in tree(read(path)) if isinstance(group, list) for name, _ in group if name}
        more = {known: [c for c in own.split() if c in there] for known, own in KIN.items()}
        key = r"(?<!\w)(primary_culture|culture|accepted_culture)\s*=\s*"
        several = re.compile(key + r"\w+(?:\s+\1\s*=\s*\w+)+")
        single = re.compile(r"(?<=\bOR = \{ )" + key + r"\w+(?= \})")

        def longer(m):
            had = re.findall(r"=\s*(\w+)", m[0])
            extra = [c for h in had for c in more.get(h, ()) if c not in had]
            return m[0] + "".join(f" {m[1]} = {c}" for c in extra)

        for name, data in self.files.items():
            if name.endswith(".txt") and name.startswith(("common/scripted_", "decisions/", "events/", "missions/")) and not self.vanilla(name):
                t, encoding = text_of(data)
                changed = single.sub(longer, several.sub(longer, t))
                if changed != t:
                    self.files[name] = changed.encode(encoding)

    # ------------------------------------------------ names that both use

    def rename(self):
        text = {name: text_of(data) for name, data in self.files.items() if name.lower().endswith(SCRIPTS)}
        ours = {tag: file for path in (self.mod / "common/country_tags").glob("*.txt") for tag, file in TAG.findall(read(path))}
        theirs = {tag: file for name, (t, _) in text.items() if name.startswith("common/country_tags/") for tag, file in TAG.findall(t)}
        used = set(ours) | set(theirs) | NO_TAGS
        free = (f"{a}{b}{c}" for a in "XQVWUKYJ" for b, c in itertools.product("ABCDEFGHIJKLMNOPQRSTUVWXYZ", repeat=2) if f"{a}{b}{c}" not in used)
        tags = {tag: next(free) for tag in sorted(theirs) if tag in ours and ours[tag] != theirs[tag]}

        cultures = lambda t: {name for _, group in tree(t) if isinstance(group, list) for name, facts in group
                              if name and isinstance(facts, list) and not name.endswith(("_names", "country", "province"))}
        our_cultures = set().union(*(cultures(read(p)) for p in (self.mod / "common/cultures").glob("*.txt")))
        their_cultures = set().union(*(cultures(t) for name, (t, _) in text.items() if name.startswith("common/cultures/")))
        same = {name: "dc_" + name for name in our_cultures & their_cultures}

        self.new_names = {**tags, **same}
        self.tags = {tags.get(tag, tag): file for tag, file in theirs.items()}
        if self.new_names:
            old_tags, old_cultures = "|".join(tags) or "(?!)", "|".join(map(re.escape, same)) or "(?!)"
            token = re.compile(rf"(?<![A-Za-z0-9_])(?:({old_tags})(?![A-Za-z0-9])|({old_cultures})(?![A-Za-z0-9_]))")
            in_text = re.compile(rf"(?<=[\[$])({old_tags})(?=[.$])")
            new = lambda m: self.new_names[m[0]]

            def translate(name, t):
                if not name.endswith(".yml"):
                    return token.sub(new, t)
                # only the keys and the commands, not the words
                lines = [re.match(r'(\s*[^\s:"]+:)?(.*)', line, re.S) for line in t.split("\n")]
                return "\n".join(token.sub(new, m[1] or "") + in_text.sub(new, m[2]) for m in lines)

            for name, (t, encoding) in text.items():
                changed = translate(name, t)
                if changed != t:
                    self.files[name] = changed.encode(encoding)
            moved = re.compile(rf"^({old_tags})(?![A-Za-z0-9])")
            for name in list(self.files):
                folder, _, file = name.rpartition("/")
                if folder in ("gfx/flags", "history/countries") and moved.match(file):
                    self.files[f"{folder}/{moved.sub(new, file)}"] = self.files.pop(name)

    # ------------------------------------------------ religions and their icons

    def religions(self):
        theirs, base, target = self.files.pop(RELIGIONS, None), self.vanilla(RELIGIONS), self.mod / VANILLA_RELIGIONS
        strips = {name: (self.files.pop(f"gfx/interface/{name}.dds", None), self.mod / f"gfx/interface/{name}.dds", self.vanilla(f"gfx/interface/{name}.dds"))
                  for name in STRIPS}
        if theirs is None or base is None:
            return
        if not target.exists():
            target = self.mod / RELIGIONS
        theirs = text_of(theirs)[0]
        icons = [(name, new, ours, old) for name, (new, ours, old) in strips.items() if new and old and ours.exists()]
        if len(icons) == len(STRIPS):
            frames = lambda data: picture(data)[0] // picture(data)[1]
            known, added, present = (frames(d) for d in (icons[0][3].read_bytes(), icons[0][1], icons[0][2].read_bytes()))
            for _, new, ours, _ in icons:
                ours.write_bytes(join_strips(ours.read_bytes(), new, known))
            total = present + added - known
            theirs = re.sub(r"(\bicon\s*=\s*)(\d+)", lambda m: m[1] + str(int(m[2]) + (present - known if int(m[2]) > known else 0)), theirs)
            count = lambda old, t: re.sub(rf"(noOfFrames\s*=\s*){old}\b", rf"\g<1>{total}", t)
            for path in (self.mod / "interface").glob("*.gfx"):
                t, encoding = text_of(path.read_bytes())
                if count(present, t) != t:
                    path.write_bytes(count(present, t).encode(encoding))
            for name in [n for n in self.files if n.startswith("interface/") and n.endswith(".gfx")]:
                t, encoding = text_of(self.files[name])
                self.files[name] = count(added, t).encode(encoding)
        ours = read(target) if target.exists() else read(base)
        merged, lost = merge(read(base), ours, theirs)
        if lost:
            log(f"{lost} changes that {NAME} makes to the religions were left out, the converter has changed the same lines.", "WARNING")
        target.write_bytes(merged.encode("cp1252", errors="replace"))

    # ------------------------------------------------ history

    def countries(self):
        """Countries from the save stay as they are. Others take what Divided Colonies knows about them."""
        converted = set(self.data.title)
        ours = {path.name[:3]: path for path in (self.mod / "history/countries").glob("*.txt")}
        for name in [n for n in self.files if n.startswith("history/countries/")]:
            tag = PurePosixPath(name).name[:3]
            if tag in ours:
                data = self.files.pop(name)
                if tag not in converted and self.same_as_vanilla(ours[tag], "history/countries"):
                    ours[tag].write_bytes(data)
        files = {file: tag for path in (self.mod / "common/country_tags").glob("*.txt") for tag, file in TAG.findall(read(path))}
        for name in [n for n in self.files if n.startswith("common/countries/")]:
            tag = files.get(name.removeprefix("common/"))
            if tag and tag not in converted:
                self.write(name, self.files.pop(name))

    def provinces(self):
        ours = {number(path.name): path for path in (self.mod / "history/provinces").glob("*.txt")}
        for name in [n for n in self.files if n.startswith("history/provinces/")]:
            data, path = self.files.pop(name), ours.get(number(PurePosixPath(name).name))
            if path is None:
                self.write(name, data)
            elif self.same_as_vanilla(path, "history/provinces"):
                path.write_bytes(data)
            else:
                self.kept += 1

    def same_as_vanilla(self, path, folder):
        old = self.vanilla(f"{folder}/{path.name}")
        return old is not None and tree(read(old)) == tree(read(path))


def number(file):
    found = re.match(r"\d+", file)
    return int(found[0]) if found else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mod")
    parser.add_argument("--from", dest="source")
    arguments = parser.parse_args()
    try:
        source, version = (Path(arguments.source), arguments.source) if arguments.source else find_mod()
        log(f"Taking {NAME} from {version}.")
        Merger(arguments.mod, source).run()
    except (Problem, OSError, zipfile.BadZipFile) as problem:
        log(f"{NAME} was not added: {problem}", "WARNING")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
