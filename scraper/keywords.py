import csv
import re

BODY, HEADLINE = "body", "headline"
FIELDS = (BODY, HEADLINE)
SKIP = "skip"
SEPARATOR = "~"
BOTH = "+"
COLUMNS = ("field", "phrase", "action", "comment", "marker", "whole", "veto", "pdf")
DEFAULTS = {BODY: "CC `%s` found", HEADLINE: "CC `%s` found in headline"}

RULES = []


def load(path):
    global RULES
    RULES = []
    try:
        with open(path, encoding="utf-8", newline="") as f:
            for row in csv.reader(f):
                rule = _rule(row)
                if rule:
                    RULES.append(rule)
    except FileNotFoundError:
        pass
    return RULES


def _rule(row):
    if not row or row[0].strip().startswith("#"):
        return None
    cell = dict(zip(COLUMNS, [c.strip() for c in row] + [""] * len(COLUMNS)))
    if cell["field"] not in FIELDS or not cell["phrase"]:
        return None
    cell["parts"] = [p.strip() for p in cell["phrase"].split(BOTH) if p.strip()]
    cell["pattern"] = [_word(p) for p in cell["parts"]] if cell["whole"].lower() == "y" else None
    cell["veto"] = [_word(v) for v in cell["veto"].split(SEPARATOR) if v.strip()]
    cell["comment"] = cell["comment"] or DEFAULTS[cell["field"]] % cell["phrase"]
    cell["pdf"] = cell["pdf"].lower() == "y"
    return cell


def _word(phrase):
    # \b only bites next to a word character, so a phrase edged with "(" would never match
    phrase = phrase.strip()
    start = r"\b" if phrase[:1].isalnum() else ""
    end = r"\b" if phrase[-1:].isalnum() else ""
    return re.compile(start + re.escape(phrase) + end, re.I)


def matches(rule, text):
    if not text:
        return False
    # "letter+click here" needs every part somewhere in the text
    hit = all(p.search(text) for p in rule["pattern"]) if rule["pattern"] else \
        all(p.lower() in text.lower() for p in rule["parts"])
    # a veto word always reads as a whole word: a quoted journalist is not a journal
    return bool(hit) and not any(v.search(text) for v in rule["veto"])
