"""Turn YouTube game titles into ranked Retrosheet game candidates.

Pipeline:
  1. normalize the title and find team mentions as whole-word aliases
  2. collect every plausible date reading from the text that is left
  3. resolve each mention to the Retrosheet codes active in a reading's year
  4. score each (reading, game) pair against the schedule and rank them
"""
import csv, re, unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from identifiers import teamdict

GAMES_DIR = Path(__file__).resolve().parent / "games"

# ---------------------------------------------------------------------------
# Schedule
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Game:
    day: date
    away: str
    home: str
    num: int  # 2 for the second game of a doubleheader, otherwise 1

class Schedule:
    def __init__(self, games_dir=GAMES_DIR):
        self.by_date = {}  # date -> [Game]
        self.by_year = {}  # year -> [Game]
        self.active = {}   # year -> {team codes that played that year}
        for file in sorted(Path(games_dir).glob("*.csv")):
            year = int(file.stem)
            with open(file, newline='', encoding='utf-8') as gamecsv:
                for raw_date, away, home in csv.reader(gamecsv):
                    day = date(*map(int, raw_date.split("/")))
                    on_day = self.by_date.setdefault(day, [])
                    num = 1 + sum(1 for g in on_day if {g.away, g.home} == {away, home})
                    game = Game(day, away, home, num)
                    on_day.append(game)
                    self.by_year.setdefault(year, []).append(game)
                    self.active.setdefault(year, set()).update((away, home))
        self.years = set(self.by_year)

# ---------------------------------------------------------------------------
# Step 1: normalization and team mentions
# ---------------------------------------------------------------------------

def normalize(title):
    t = unicodedata.normalize("NFKC", title)
    t = re.sub(r"[‐-―−]", "-", t)         # unicode dashes -> hyphen
    t = re.sub(r"[‘’ʼ]", "'", t)          # curly apostrophes
    t = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", r"\1", t, flags=re.I)  # 4th -> 4, not 3000th
    return re.sub(r"\s+", " ", t).strip()

def _alias_pattern(alias):
    # Short all-caps abbreviations (SF, LA) must match case-sensitively so "la" / "sf" in
    # ordinary words or names (Tony La Russa) don't count.
    if len(alias) <= 3 and alias.isupper():
        return f"(?-i:{re.escape(alias)})"
    return re.escape(alias)

def phrase_matcher(phrases):
    """Compile a regex matching any of phrases as whole words, case-insensitively (except
    short abbreviations). Longest phrase first so "Red Sox" wins over a shorter prefix at the
    same position. The matched phrase is group 1."""
    return re.compile(
        r"(?<!\w)(" + "|".join(_alias_pattern(p) for p in sorted(phrases, key=len, reverse=True)) + r")(?!\w)",
        re.I)

_ALIAS_RE = phrase_matcher(teamdict)
_ALIAS_CODES = {alias.lower(): frozenset(codes) for alias, codes in teamdict.items()}

@dataclass(frozen=True)
class Mention:
    text: str
    codes: frozenset

def find_mentions(text):
    """Return team mentions and the text with each mention replaced by a separator.

    Adjacent aliases that share a code are merged into one mention, so "Milwaukee Braves"
    becomes {MLN} rather than two mentions {MIL, MLN} and {BSN, MLN, ATL}.
    """
    spans = []  # [start, end, codes]
    for m in _ALIAS_RE.finditer(text):
        codes = _ALIAS_CODES[m.group(1).lower()]
        if spans and text[spans[-1][1]:m.start()].strip() == "" and spans[-1][2] & codes:
            spans[-1][1] = m.end()
            spans[-1][2] = spans[-1][2] & codes
        else:
            spans.append([m.start(), m.end(), codes])

    mentions = [Mention(text[s:e], codes) for s, e, codes in spans]
    rest, last = [], 0
    for s, e, _ in spans:
        rest.append(text[last:s])
        rest.append(" | ")
        last = e
    rest.append(text[last:])
    return mentions, "".join(rest)

# ---------------------------------------------------------------------------
# Step 2: date readings
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DateReading:
    year: int | None
    month: int | None
    day: int | None
    penalty: int = 0  # how much less likely this reading is than the plainest one

_MONTHS = ["jan(?:uary)?", "feb(?:ruary)?", "mar(?:ch)?", "apr(?:il)?", "may", "june?", "july?",
           "aug(?:ust)?", "sep(?:t(?:ember)?)?", "oct(?:ober)?", "nov(?:ember)?", "dec(?:ember)?"]
_MONTH = r"(?P<mon>" + "|".join(_MONTHS) + r")\b\.?"
_YEAR = r"(?P<year>\d{4}\b|'\d\d\b)"
_OPT_YEAR = rf"(?:,?\s*{_YEAR})?"

def _month_num(name):
    return next(i for i, p in enumerate(_MONTHS, 1) if re.fullmatch(p, name, re.I))

# (pattern, [(field order, penalty)]) in priority order. Each match is blanked out of the
# text before the next pattern runs, so a number is only ever used by one pattern.
# Field order letters: y = year group, a / b = first / second number, m = month name.
_DATE_PATTERNS = [
    (rf"\b(?P<year>\d{{4}})(?P<sep>[-/.])(?P<a>\d{{1,2}})(?P=sep)(?P<b>\d{{1,2}})\b", [("yab", 0)]),
    (rf"\b(?P<year>\d{{4}})[-/. ]{_MONTH}[-/. ](?P<a>\d{{1,2}})\b", [("yma", 0)]),
    (rf"\b(?P<year>\d{{4}}) +(?P<a>\d{{1,2}}) +(?P<b>\d{{1,2}})\b", [("yab", 0)]),
    (rf"\b(?P<a>\d{{1,2}})(?P<sep>[-/.])(?P<b>\d{{1,2}})(?P=sep)(?P<year>\d{{4}}|\d{{2}})\b", [("yab", 0), ("yba", 2)]),
    (rf"\b{_MONTH}\s*(?P<a>\d{{1,2}})\b{_OPT_YEAR}", [("yma", 0)]),
    (rf"\b(?P<a>\d{{1,2}})\s+(?:of\s+)?{_MONTH}{_OPT_YEAR}", [("yma", 1)]),
    (rf"\b(?P<a>\d{{1,2}}) (?P<b>\d{{1,2}}) (?P<year>\d{{4}})\b", [("yab", 1), ("yba", 3)]),
    (rf"\b{_MONTH}\s+{_YEAR}", [("ym", 0)]),
    (rf"\b(?P<a>\d{{1,2}})/(?P<b>\d{{1,2}})\b", [("ab", 1), ("ba", 3)]),
]
_DATE_PATTERNS = [(re.compile(p, re.I), orders) for p, orders in _DATE_PATTERNS]
_LONE_YEAR_RE = re.compile(r"\b(?:19|20)\d\d\b|(?<!\w)'\d\d\b")

def _expand_year(raw, years):
    digits = raw.lstrip("'")
    options = [int(digits)] if len(digits) == 4 else [1900 + int(digits), 2000 + int(digits)]
    return [y for y in options if years is None or y in years]

def _valid(y, m, d):
    if m is None or not 1 <= m <= 12:
        return False
    if d is None or y is None:
        return d is None or 1 <= d <= 31
    try:
        date(y, m, d)
        return True
    except ValueError:
        return False

def parse_dates(text, years=None):
    """Return every plausible DateReading in text. `years` limits which years are allowed."""
    found = []  # (year options or None, month, day, penalty)

    def collect(orders):
        def repl(m):
            g = m.groupdict()
            for order, penalty in orders:
                ys = _expand_year(g["year"], years) if "y" in order and g.get("year") else None
                nums = {"a": g.get("a"), "b": g.get("b")}
                if "m" in order:
                    month, day = _month_num(g["mon"].rstrip(".")), nums["a"]
                else:
                    first, second = order.replace("y", "")[:2]
                    month, day = nums[first], nums[second]
                found.append((ys, int(month), int(day) if day else None, penalty))
            return " | "
        return repl

    rest = text
    for pattern, orders in _DATE_PATTERNS:
        rest = pattern.sub(collect(orders), rest)
    lone_years = {y for raw in _LONE_YEAR_RE.findall(rest) for y in _expand_year(raw, years)}

    readings = {}
    def add(y, m, d, penalty):
        key = (y, m, d)
        if (m is None or _valid(y, m, d)) and (key not in readings or penalty < readings[key].penalty):
            readings[key] = DateReading(y, m, d, penalty)

    for ys, month, day, penalty in found:
        if ys is None:  # no year in the match itself: pair with any standalone year
            for y in lone_years or [None]:
                add(y, month, day, penalty)
        else:
            for y in ys:
                add(y, month, day, penalty)
    # Year-only fallbacks, so a mistyped month/day still leaves the season to search.
    for y in lone_years | {r.year for r in readings.values() if r.year is not None}:
        add(y, None, None, 0)
    return sorted(readings.values(), key=lambda r: (r.penalty, r.year or 0, r.month or 0, r.day or 0))

# ---------------------------------------------------------------------------
# Steps 3 and 4: resolve teams per year and score against the schedule
# ---------------------------------------------------------------------------

_GAME_NUM_RE = re.compile(r"\b(?:game|gm|g|dh)\s*#?\s*([12])\b", re.I)

@dataclass(frozen=True)
class ParsedTitle:
    normalized: str
    mentions: tuple
    dates: tuple
    game_num: int | None

def parse_title(title, years=None):
    text = normalize(title)
    mentions, rest = find_mentions(text)
    game_num = None
    if m := _GAME_NUM_RE.search(rest):
        game_num = int(m.group(1))
        rest = rest[:m.start()] + " | " + rest[m.end():]
    return ParsedTitle(text, tuple(mentions), tuple(parse_dates(rest, years)), game_num)

@dataclass(frozen=True)
class Candidate:
    game: Game
    score: int
    reading: DateReading

def _team_hits(game, mentions):
    """2 if away and home each match a different mention, 1 if only one side matches."""
    away = [i for i, codes in enumerate(mentions) if game.away in codes]
    home = [i for i, codes in enumerate(mentions) if game.home in codes]
    if any(i != j for i in away for j in home):
        return 2
    return 1 if away or home else 0

def rank_candidates(title, schedule):
    """Return candidate games for title, best first.

    Score = 10 per matched team + date precision (full 6, month 3, year 0) - reading penalty,
    +/-1 when the title names a doubleheader game. A full date needs one matching team;
    a month or year alone needs both.
    """
    parsed = parse_title(title, schedule.years)
    best = {}
    for r in parsed.dates:
        if r.year not in schedule.by_year:
            continue
        active = schedule.active[r.year]
        mentions = [codes & active for m in parsed.mentions if (codes := m.codes & active)]
        if not mentions:
            continue
        if r.day is not None:
            pool, precision, needed = schedule.by_date.get(date(r.year, r.month, r.day), []), 6, 1
        elif r.month is not None:
            pool, precision, needed = [g for g in schedule.by_year[r.year] if g.day.month == r.month], 3, 2
        else:
            pool, precision, needed = schedule.by_year[r.year], 0, 2
        for game in pool:
            hits = _team_hits(game, mentions)
            if hits < needed:
                continue
            score = 10 * hits + precision - r.penalty
            if parsed.game_num:
                score += 1 if game.num == parsed.game_num else -1
            if game not in best or score > best[game].score:
                best[game] = Candidate(game, score, r)
    return sorted(best.values(), key=lambda c: (-c.score, c.game.day, c.game.num))

def best_candidate(candidates, margin=1):
    """The top candidate if it beats the runner-up by at least margin, else None (ambiguous)."""
    if candidates and (len(candidates) == 1 or candidates[0].score - candidates[1].score >= margin):
        return candidates[0]
    return None
