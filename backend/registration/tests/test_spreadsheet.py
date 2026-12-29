# SPDX-License-Identifier: AGPL-3.0-only
"""The Google Forms response sheet import (CN-231)."""
import io
import unittest
import zipfile

from backend.registration import registration as G
from backend.registration import spreadsheet as S

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
HEAD = ["Timestamp", "Team name", "Captain name", "Captain email", "Member 2 name", "Member 2 email"]


def xlsx(rows, *, extra=None):
    """A small workbook: the first column of each row inline, the rest as shared strings."""
    shared = []
    xml = []
    for number, row in enumerate(rows, 1):
        cells = []
        for index, value in enumerate(row):
            if value == "":
                continue
            ref = chr(ord("A") + index) + str(number)
            if index == 0:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>')
            else:
                shared.append(value)
                cells.append(f'<c r="{ref}" t="s"><v>{len(shared) - 1}</v></c>')
        xml.append(f'<row r="{number}">{"".join(cells)}</row>')
    parts = {
        "xl/workbook.xml": f'<workbook {NS} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
                           'relationships"><sheets><sheet name="Form Responses 1" sheetId="1" r:id="rId7"/>'
                           '</sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                                      'relationships"><Relationship Id="rId7" Target="worksheets/sheet1.xml"/>'
                                      '</Relationships>',
        "xl/sharedStrings.xml": f'<sst {NS}>' + "".join(f"<si><t>{v}</t></si>" for v in shared) + "</sst>",
        "xl/worksheets/sheet1.xml": f'<worksheet {NS}><sheetData>{"".join(xml)}</sheetData></worksheet>',
        **(extra or {}),
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as book:
        for name, content in parts.items():
            book.writestr(name, content)
    return out.getvalue()


def table(*rows, head=HEAD):
    return [(1, list(head))] + [(n, list(row)) for n, row in enumerate(rows, 2)]


def team(name, captain, member="", *, captain_name="Cap", member_name="Mem"):
    return ["now", name, captain_name, captain, member_name if member else "", member]


def plan(rows, entries=(), head=HEAD):
    sheet = table(*rows, head=head)
    return S.plan(sheet, S.suggest_mapping(sheet[0][1]), list(entries), "cup")


def entry(email, team_name, key, number=1, role=G.CAPTAIN):
    return {"email": email, "team_name": team_name, "team_key": key, "member_number": number, "role_label": role}


class Reading(unittest.TestCase):
    def test_an_excel_workbook_and_a_csv_read_the_same(self):
        rows = [HEAD, team("Byte &amp; Co", "a@uni.edu", "b@uni.edu"), [""] * 6, team("Zoë", "c@uni.edu")]
        got = S.read_table("Form.XLSX", xlsx(rows))
        self.assertEqual([number for number, _ in got], [1, 2, 4])       # the empty row is skipped
        self.assertEqual(got[1][1][1], "Byte & Co")
        text = ",".join(HEAD) + "\nnow,Byte & Co,Cap,a@uni.edu,Mem,b@uni.edu\n\nnow,Zoë,Cap,c@uni.edu,,\n"
        self.assertEqual([c[1:4] for _, c in S.read_table("f.csv", text.encode("utf-8-sig"))],
                         [c[1:4] for _, c in got])

    def test_damaged_hostile_and_wrong_files_are_refused(self):
        bomb = '<!DOCTYPE x [<!ENTITY a "aaaa">]><sst>&a;</sst>'
        huge = "<sst>" + " " * (S.MAX_UNPACKED_BYTES + 10) + "</sst>"
        wide = f'<worksheet {NS}><sheetData><row r="1"><c r="ZZZZ1"><v>1</v></c></row></sheetData></worksheet>'
        for name, raw in (
            ("x.xls", b"old format"), ("noext", b"a,b\n1,2\n"), ("x.xlsx", b"not a zip"),
            ("x.xlsx", xlsx([HEAD, team("T", "a@uni.edu")], extra={"xl/sharedStrings.xml": bomb})),
            ("x.xlsx", xlsx([HEAD, team("T", "a@uni.edu")], extra={"xl/sharedStrings.xml": huge})),
            ("x.xlsx", xlsx([HEAD], extra={"xl/worksheets/sheet1.xml": wide})),
            ("x.xlsx", xlsx([HEAD, team("T", "a@uni.edu")], extra={"xl/sharedStrings.xml": "<sst><broken"})),
            ("x.csv", b"\xff\xfe\x00"), ("x.csv", b"only,a,heading\n"),
            ("x.csv", b"a\n" + b"x\n" * (S.MAX_ROWS + 1)), ("x.csv", b"a," * 200 + b"\nb\n"),
            ("x.csv", b"0" * (S.MAX_BYTES + 1)),
        ):
            with self.subTest(name=name, start=raw[:20]), self.assertRaises(S.Unreadable):
                S.read_table(name, raw)


class Columns(unittest.TestCase):
    def test_common_google_form_headings_are_recognised(self):
        got = S.suggest_mapping(["Timestamp", "Email Address", "What is your Team Name?", "Team Leader Name",
                                 "Team Leader Email", "Member 3 Email", "Member 2 Email", "Member 2 Name"])
        self.assertEqual(got["team"], 2)
        self.assertEqual(got["members"], [{"email": 4, "name": 3}, {"email": 6, "name": 7},
                                          {"email": 5, "name": None}])

    def test_the_collected_address_is_the_captain_when_no_column_names_one(self):
        got = S.suggest_mapping(["Email Address", "Team", "Your name", "Member 2 email"])
        self.assertEqual((got["team"], [m["email"] for m in got["members"]]), (1, [0, 3]))

    def test_a_person_heading_before_the_team_heading_is_not_the_team(self):
        got = S.suggest_mapping(["Team Leader Name", "Team Leader Email", "Number of team members", "Team"])
        self.assertEqual((got["team"], got["members"]), (3, [{"email": 1, "name": 0}]))

    def test_a_column_choice_must_make_sense(self):
        good = {"team": 1, "members": [{"email": 3, "name": None}]}
        self.assertEqual(S.check_mapping(good, 6), good)
        for bad in (None, {}, {"team": None, "members": []}, {"team": 1, "members": []},
                    {"team": 9, "members": good["members"]}, {"team": True, "members": good["members"]},
                    {"team": 3, "members": good["members"]},
                    {"team": 1, "members": [{"email": 3}]}):
            with self.subTest(bad=bad), self.assertRaises(S.Unreadable):
                S.check_mapping(bad, 6)


class Planning(unittest.TestCase):
    def test_one_row_per_team_becomes_one_entry_per_person(self):
        got = plan([team("Byte Raiders", " Sara@Uni.edu ", "ali@uni.edu"),
                    team("Solo", "nida@uni.edu", "nida@uni.edu")])
        self.assertEqual([(r["email"], r["member_number"], r["role"]) for r in got["rows"]],
                         [("sara@uni.edu", 1, "captain"), ("ali@uni.edu", 2, "member"), ("nida@uni.edu", 1, "captain")])
        keys = {r["team_key"] for r in got["rows"]}
        self.assertEqual(len(keys), 2)
        self.assertTrue(all(G.R.TEAM_ID_RE.fullmatch(k) for k in keys))
        self.assertEqual(got["problems"], [])

    def test_team_keys_stay_valid_and_distinct(self):
        got = plan([team("A B", "a@uni.edu"), team("a-b", "b@uni.edu"), team("ٹیم", "c@uni.edu"),
                    team("x" * 80, "d@uni.edu")])
        keys = [r["team_key"] for r in got["rows"]]
        self.assertEqual(len(set(keys)), 4)
        self.assertTrue(all(G.R.TEAM_ID_RE.fullmatch(k) for k in keys), keys)
        other = S.plan(table(team("A B", "a@uni.edu")), S.suggest_mapping(HEAD), [], "another-cup")
        self.assertNotIn(other["rows"][0]["team_key"], keys)

    def test_each_problem_leaves_the_whole_response_out_and_says_why(self):
        got = plan([
            team("", "a@uni.edu"), team("No captain", ""), team("Bad", "b@uni.edu", "not-an-email"),
            team("Taken", "c@uni.edu"), team("taken", "d@uni.edu"), team("Poacher", "e@uni.edu", "c@uni.edu"),
        ])
        self.assertEqual([r["email"] for r in got["rows"]], ["c@uni.edu"])
        self.assertEqual([p["row"] for p in got["problems"]], [2, 3, 4, 6, 7])
        self.assertIn("not a valid email", got["problems"][2]["reason"])
        self.assertIn("row 5", got["problems"][3]["reason"])
        self.assertNotIn("not-an-email", str(got["problems"]))

    def test_a_captain_answering_again_replaces_the_earlier_answer(self):
        got = plan([team("Old name", "a@uni.edu", "b@uni.edu"), team("New name", "a@uni.edu", "c@uni.edu")])
        self.assertEqual([(r["email"], r["team_name"]) for r in got["rows"]],
                         [("a@uni.edu", "New name"), ("c@uni.edu", "New name")])
        self.assertEqual(got["problems"][0]["row"], 2)

    def test_a_later_export_only_adds_people(self):
        roster = [entry("a@uni.edu", "Alpha", "alpha-1"), entry("gone@uni.edu", "Alpha", "alpha-1", 2, G.MEMBER),
                  entry("z@uni.edu", "Zulu", "zulu-1")]
        got = plan([team("ALPHA", "a@uni.edu", "new@uni.edu"), team("Fresh", "f@uni.edu"),
                    team("Fresh Two", "z@uni.edu")], roster)
        self.assertEqual([(r["email"], r["team_key"], r["team_name"], r["member_number"], r["role"])
                          for r in got["rows"]][0],
                         ("new@uni.edu", "alpha-1", "Alpha", 3, "member"))
        self.assertEqual([r["email"] for r in got["rows"]], ["new@uni.edu", "f@uni.edu"])
        self.assertEqual(got["problems"], [{"row": 4,
                                            "reason": "somebody in this team is already on the roster in another team"}])
        self.assertEqual(got["not_in_sheet"], 1)
        self.assertEqual([n["row"] for n in got["notes"]], [2])
        self.assertIn("check with its captain", got["notes"][0]["reason"])

    def test_a_stranger_cannot_join_a_team_on_the_roster_by_using_its_name(self):
        roster = [entry("a@uni.edu", "Alpha", "alpha-1"), entry("b@uni.edu", "Alpha", "alpha-1", 2, G.MEMBER)]
        mine = team("Alpha", "a@uni.edu", "b@uni.edu")
        for name, captain, member in (("Alpha", "stranger@uni.edu", ""), (" aLPHA ", "stranger@uni.edu", "a@uni.edu"),
                                      ("Alpha", "b@uni.edu", "stranger@uni.edu")):
            for rows in ([team(name, captain, member)], [team(name, captain, member), mine],
                         [mine, team(name, captain, member)]):
                with self.subTest(name=name, captain=captain, rows=len(rows)):
                    got = plan(rows, roster)
                    self.assertEqual((got["rows"], len(got["problems"])), ([], 1))
                    self.assertEqual([t["team_name"] for t in got["teams"]], ["Alpha"] * (len(rows) - 1))

    def test_a_roster_team_without_a_captain_is_left_to_staff(self):
        got = plan([team("Alpha", "b@uni.edu", "new@uni.edu")], [entry("b@uni.edu", "Alpha", "alpha-1", 2, G.MEMBER)])
        self.assertEqual((got["rows"], len(got["problems"])), ([], 1))

    def test_a_team_cannot_grow_past_the_limit(self):
        roster = [entry(f"m{n}@uni.edu", "Full", "full-1", n, G.CAPTAIN if n == 1 else G.MEMBER)
                  for n in range(1, G.MAX_TEAM_SIZE + 1)]
        got = plan([team("Full", "m1@uni.edu", "extra@uni.edu")], roster)
        self.assertEqual(got["rows"], [])
        self.assertIn("at most", got["problems"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
