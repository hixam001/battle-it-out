# SPDX-License-Identifier: AGPL-3.0-only
"""Turn a Google Forms response sheet (one response per team) into roster rows (BIO-501, CN-231).

`read_table` reads an .xlsx or .csv export. `suggest_mapping` guesses which column holds the team name and which
hold each member's email and name; the first member is the captain. `plan` compares the responses with the roster
and returns the rows to add, plus a reason for every response it leaves out.

The sheet only adds people. Somebody already on the roster is never changed or removed by it, so uploading a newer
export of the same form is safe; corrections are made on the roster itself. A captain who answers twice replaces
their earlier answer; two captains cannot take the same team name, and nobody can be in two teams. A response with
any problem is left out as a whole, so a team is never half imported.

Anybody who has the form can write any team name and any address in it. So a response only adds people to a team
that is already on the roster when it names that team's captain first, and staff are told to check it (SEC-027).

Names are read only so staff can address each invitation. The roster does not store them. Standard library.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
import zipfile
from xml.etree import ElementTree

from . import registration as G

MAX_BYTES = G.MAX_CSV_BYTES
MAX_UNPACKED_BYTES, MAX_PARTS = 20 * 1024 * 1024, 500
MAX_ROWS, MAX_COLUMNS, MAX_CELL = 5_000, 100, 1_000
MAX_NAME = 100


class Unreadable(G.Invalid):
    """The file as a whole cannot be used."""


# ------------------------------------------------------------------------------------------------ reading

def read_table(filename: str, raw: bytes) -> list[tuple[int, list[str]]]:
    """The non-empty rows as `(row number in the sheet, cell texts)`. The first one is the heading."""
    if len(raw) > MAX_BYTES:
        raise Unreadable(f"the file must be at most {MAX_BYTES} bytes")
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix == "xlsx":
        rows = _xlsx(raw)
    elif suffix == "csv":
        rows = _csv(raw)
    else:
        raise Unreadable("choose an .xlsx or .csv file")
    table = []
    for number, cells in rows:
        cells = [cell.strip() for cell in cells]
        if any(cells):
            if len(cells) > MAX_COLUMNS or any(len(cell) > MAX_CELL for cell in cells):
                raise Unreadable(f"row {number} has too many columns or a very long cell")
            table.append((number, cells))
            if len(table) > MAX_ROWS:
                raise Unreadable(f"the file has more than {MAX_ROWS} rows")
    if len(table) < 2:
        raise Unreadable("the file needs a heading row and at least one response")
    return table


def _csv(raw: bytes):
    try:
        text = raw.decode("utf-8-sig")
        if "\x00" in text:
            raise Unreadable("the CSV file is damaged")
        return list(enumerate(csv.reader(io.StringIO(text, newline=""), strict=True), 1))
    except UnicodeDecodeError as exc:
        raise Unreadable("the CSV file must use UTF-8 encoding") from exc
    except csv.Error as exc:
        raise Unreadable("the CSV file is damaged") from exc


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _xml(book: zipfile.ZipFile, name: str, budget: list[int]):
    try:
        with book.open(name) as part:
            data = part.read(budget[0] + 1)
    except KeyError as exc:
        raise Unreadable("this is not a spreadsheet file") from exc
    budget[0] -= len(data)
    if budget[0] < 0:
        raise Unreadable("the spreadsheet is too large when unpacked")
    # Office files never declare a document type; refusing one rules out entity expansion.
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data or data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        raise Unreadable("the spreadsheet contains unsupported XML")
    return ElementTree.fromstring(data)


def _text_of(node) -> str:
    """The visible text of a shared or inline string, without phonetic guides."""
    parts = []
    for child in node:
        if _local(child.tag) == "t":
            parts.append(child.text or "")
        elif _local(child.tag) == "r":
            parts.extend(t.text or "" for t in child if _local(t.tag) == "t")
    return "".join(parts)


def _column(reference: str) -> int:
    index = 0
    for letter in reference:
        if not "A" <= letter <= "Z":
            break
        index = index * 26 + ord(letter) - ord("A") + 1
        if index > MAX_COLUMNS:
            raise Unreadable(f"the spreadsheet has more than {MAX_COLUMNS} columns")
    return index - 1


def _xlsx(raw: bytes):
    """The first worksheet, read with the standard library."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as book:
            if len(book.infolist()) > MAX_PARTS:
                raise Unreadable("this is not a spreadsheet file")
            budget = [MAX_UNPACKED_BYTES]
            sheets = [n for n in _xml(book, "xl/workbook.xml", budget).iter() if _local(n.tag) == "sheet"]
            if not sheets:
                raise Unreadable("the spreadsheet has no sheet")
            wanted = next(v for k, v in sheets[0].attrib.items() if _local(k) == "id" and k != "sheetId")
            target = next(r.get("Target") for r in _xml(book, "xl/_rels/workbook.xml.rels", budget)
                          if r.get("Id") == wanted)
            path = target.lstrip("/") if target.startswith("/") else "xl/" + target
            shared = []
            if "xl/sharedStrings.xml" in book.namelist():
                shared = [_text_of(si) for si in _xml(book, "xl/sharedStrings.xml", budget) if _local(si.tag) == "si"]
            rows, number = [], 0
            for row in _xml(book, path, budget).iter():
                if _local(row.tag) != "row":
                    continue
                number = int(row.get("r") or number + 1)
                cells: dict[int, str] = {}
                position = -1
                for cell in row:
                    if _local(cell.tag) != "c":
                        continue
                    position = _column(cell.get("r")) if cell.get("r") else position + 1
                    kind = cell.get("t", "n")
                    value = next((n.text or "" for n in cell if _local(n.tag) == "v"), "")
                    if kind == "s" and value:
                        value = shared[int(value)]
                    elif kind == "inlineStr":
                        value = next((_text_of(n) for n in cell if _local(n.tag) == "is"), "")
                    cells[position] = value
                rows.append((number, [cells.get(i, "") for i in range(max(cells, default=-1) + 1)]))
            return rows
    except Unreadable:
        raise
    except (zipfile.BadZipFile, ElementTree.ParseError, StopIteration, ValueError, IndexError, KeyError,
            NotImplementedError, RuntimeError, OSError, EOFError) as exc:
        raise Unreadable("this spreadsheet file could not be read") from exc


# ------------------------------------------------------------------------------------------------ columns

def _words(heading: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", heading.lower()).split())


def _who(words: str):
    """Which person a heading is about: `captain`, a member number, or None."""
    if re.search(r"\b(captain|leader|lead)\b", words):
        return "captain"
    found = re.search(r"\d+", words)
    return int(found.group()) if found else None


def suggest_mapping(headings: list[str]) -> dict:
    """`{"team": column or None, "members": [{"email": column, "name": column or None}, ...]}`, captain first."""
    words = [_words(h) for h in headings]
    # "Team Leader Name" is about a person, so a heading naming one is never the team's.
    person = r"\b(email|mail|captain|leader|lead|member)\b"
    about_team = [i for i, w in enumerate(words) if "team" in w and not re.search(person, w)]
    team = next((i for i in about_team if "name" in words[i]), None)
    if team is None:
        team = next((i for i in about_team if not re.search(r"\b(size|number)\b", words[i])), None)
    emails = [i for i, w in enumerate(words) if re.search(r"e ?mail|\bmail\b", w)]
    # Google Forms can add the submitter's own address as "Email Address". A captain column makes it redundant.
    if any(_who(words[i]) == "captain" for i in emails):
        emails = [i for i in emails if words[i] not in ("email address", "username")]

    def order(i):
        who = _who(words[i])
        if who == "captain" or words[i] in ("email address", "username"):
            return (0, 0, i)
        return (1, who, i) if who is not None else (2, 0, i)

    names = {}
    for i, w in enumerate(words):
        if "name" in w and "mail" not in w and i not in emails and i not in about_team:
            names.setdefault(_who(w), i)
    members = []
    for position, i in enumerate(sorted(emails, key=order)):
        who = _who(words[i])
        name = names.get(who)
        if name is None and position == 0:
            name = names.get("captain")
        members.append({"email": i, "name": name})
    return {"team": team, "members": members}


def check_mapping(mapping, columns: int) -> dict:
    def column(value):
        return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < columns

    if (not isinstance(mapping, dict) or set(mapping) != {"team", "members"} or not column(mapping["team"])
            or not isinstance(mapping["members"], list) or not 1 <= len(mapping["members"]) <= G.MAX_TEAM_SIZE
            or not all(isinstance(m, dict) and set(m) == {"email", "name"} and column(m["email"])
                       and (m["name"] is None or column(m["name"])) for m in mapping["members"])):
        raise Unreadable("choose the team name column and at least one email column")
    used = [mapping["team"]] + [m["email"] for m in mapping["members"]]
    if len(set(used)) != len(used):
        raise Unreadable("each team and email column can be chosen once")
    return mapping


# ------------------------------------------------------------------------------------------------ planning

def _squash(text: str) -> str:
    return " ".join("".join(" " if unicodedata.category(c)[0] == "C" else c for c in text).split())


def _responses(table, mapping, headings):
    """One dict per data row that is readable on its own, and the problems of the others."""
    good, problems = [], []
    for number, cells in table[1:]:
        cell = lambda i: cells[i] if i is not None and i < len(cells) else ""
        name = _squash(cell(mapping["team"]))
        people, seen, reason = [], set(), None
        if not name:
            reason = "no team name"
        elif len(name) > G.MAX_TEAM_NAME:
            reason = f"the team name is longer than {G.MAX_TEAM_NAME} characters"
        for position, member in enumerate(mapping["members"]):
            if reason:
                break
            text = cell(member["email"])
            heading = _squash(headings[member["email"]])[:60]
            if not text:
                if position == 0:
                    reason = f"no email in '{heading}'"
                continue
            try:
                email = G.normalize_email(text)
            except G.Invalid:
                reason = f"'{heading}' is not a valid email address"
                continue
            if email not in seen:      # captains often list themselves again as a member
                seen.add(email)
                people.append((email, _squash(cell(member["name"]))[:MAX_NAME]))
        if reason:
            problems.append({"row": number, "reason": reason})
        else:
            good.append({"row": number, "team": name, "people": people})
    return good, problems


def _team_key(name: str, tournament_id: str, taken: set) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    stem = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:28] or "team"
    # Team keys are unique across tournaments, so each carries a short mark of its tournament.
    mark = hashlib.sha256(tournament_id.encode()).hexdigest()[:4]
    key, counter = f"{stem}-{mark}", 1
    while key in taken:
        counter += 1
        key = f"{stem}-{counter}-{mark}"
    return key


def plan(table, mapping: dict, entries: list[dict], tournament_id: str) -> dict:
    """Compare the responses with the roster `entries`. Returns what to add and what was left out."""
    headings = table[0][1]
    check_mapping(mapping, len(headings))
    responses, problems = _responses(table, mapping, headings)

    latest = {}
    for response in responses:
        captain = response["people"][0][0]
        if captain in latest:
            problems.append({"row": latest[captain]["row"],
                             "reason": f"replaced by the same captain's later response on row {response['row']}"})
        latest[captain] = response

    by_email = {e["email"]: e for e in entries}
    roster_teams: dict[str, list] = {}
    for entry in entries:
        roster_teams.setdefault(entry["team_name"].casefold(), []).append(entry)
    taken_keys = {e["team_key"] for e in entries}

    rows, teams, notes, names_used, used, in_sheet = [], [], [], {}, {}, set()
    for response in sorted(latest.values(), key=lambda r: r["row"]):
        number, name, people = response["row"], response["team"], response["people"]
        in_sheet.update(email for email, _ in people)
        existing = roster_teams.get(name.casefold(), [])
        reason = None
        if name.casefold() in names_used:
            reason = f"another captain already uses this team name on row {names_used[name.casefold()]}"
        elif any(email in used for email, _ in people):
            row = next(used[email] for email, _ in people if email in used)
            reason = f"somebody in this team is already in the team on row {row}"
        elif len({e["team_key"] for e in existing}) > 1:
            reason = "the roster has two teams with this name; add these people on the roster screen"
        elif existing and not any(e["role_label"] == G.CAPTAIN and e["email"] == people[0][0] for e in existing):
            reason = "this team is on the roster with another captain; if its captain agrees, add these people " \
                     "with a roster file"
        elif any(email in by_email and by_email[email]["team_name"].casefold() != name.casefold()
                 for email, _ in people):
            reason = "somebody in this team is already on the roster in another team"
        new = [(email, person) for email, person in people if email not in by_email]
        if reason is None and len(existing) + len(new) > G.MAX_TEAM_SIZE:
            reason = f"a team has at most {G.MAX_TEAM_SIZE} members"
        if reason:
            problems.append({"row": number, "reason": reason})
            continue
        names_used[name.casefold()] = number
        used.update((email, number) for email, _ in people)
        key = existing[0]["team_key"] if existing else _team_key(name, tournament_id, taken_keys)
        team_name = existing[0]["team_name"] if existing else name
        taken_keys.add(key)
        numbers = {e["member_number"] for e in existing}
        if existing and new:
            notes.append({"row": number, "reason": "adds people to a team that is already on the roster; "
                                                   "check with its captain before you continue"})
        for email, _ in new:
            member = next(n for n in range(1, G.MAX_MEMBER_NUMBER + 1) if n not in numbers)
            numbers.add(member)
            role = G.CAPTAIN if email == people[0][0] else G.MEMBER       # never new in an existing team
            rows.append({"email": email, "team_key": key, "team_name": team_name, "member_number": member,
                         "role": role})
        teams.append({"row": number, "team_name": team_name, "team_key": key,
                      "members": [{"email": email, "name": person, "new": email not in by_email}
                                  for email, person in people]})
    return {
        "rows": rows,
        "teams": teams,
        "problems": sorted(problems, key=lambda p: p["row"]),
        "notes": notes,
        "not_in_sheet": sum(1 for e in entries if e["email"] not in in_sheet),
    }
