# SPDX-License-Identifier: AGPL-3.0-only
"""Tests for the deadline scheduler (BIO-EPIC-06; CN-019).

Real tournament store, registry, queue, bracket and replay vault; fake checks, fake games and a fake clock.

    python3 -m unittest backend.tournaments.tests.test_scheduler -v
"""
import random
import unittest
from unittest import mock

from backend.match_orchestrator import bracket as B
from backend.match_orchestrator import replays as P
from backend.registration import registration as G
from backend.submission_registry import registry as R
from backend.tournament_flow import flow as F
from backend.tournament_flow.tests.test_flow import BOT, DEADLINE, ENGINE, BracketBase, captain
from backend.tournaments import scheduler as S
from backend.tournaments import tournaments as T
from backend.work_queue import jobs as J

ADMIN = R.Actor("adm", "admin", frozenset(), frozenset(), frozenset())
ORG = R.Actor("org1", "organizer", tournament_ids=frozenset({"t1", "t2"}))
REG_D = DEADLINE - 50_000


class SchedBase(BracketBase):
    def setUp(self):
        super().setUp()
        self.treg = T.Tournaments.at(self.dir / "tournaments.json")
        self.make("t1")

    def make(self, tid, pool="pool", open_=True):
        T.create(self.treg, ORG, tid, f"Cup {tid}", "", REG_D, DEADLINE, idempotency_key=f"k-{tid}", now=self.clock)
        T.submit_for_approval(self.treg, ORG, tid, now=self.clock)
        T.approve(self.treg, ADMIN, tid, confirm=True, now=self.clock)
        if pool:
            T.edit(self.treg, ORG, tid, {"map_pool_id": pool}, now=self.clock)
        if open_:
            T.open_registration(self.treg, ORG, tid, now=self.clock)

    def tick(self, **kw):
        return S.tick(self.treg, self.flow, catalogue=self.catalogue, engine_version=ENGINE, alert=self.alerts.append,
                      rng=random.Random(3), now=self.clock, **kw)

    def status(self, tid="t1"):
        return T.get(self.treg, ADMIN, tid)["status"]

    def incidents(self):
        return [i for i in self.flow.store.snapshot()["incidents"] if i["incident_type"] == "tournament_blocked"]

    def up_to(self, tid, team, data=BOT, key="k1"):
        return F.upload(self.flow, captain(team), team, tid, "bot.py", data, idempotency_key=key,
                        deadline_at=DEADLINE, now=self.clock)


class Opening(SchedBase):
    def test_extension_after_timer_snapshot_prevents_the_draw_and_pins(self):
        self.ready(("ta", "tb"))
        self.clock.t = DEADLINE

        def registered_teams(tid):
            T.extend_deadline(self.treg, ADMIN, tid, T.SUBMISSION, DEADLINE + 100,
                              "Approved extension", confirm=True, now=self.clock)
            return ["ta", "tb"]

        result = self.tick(teams_of=registered_teams)
        self.assertEqual(result["opened"], [])
        self.assertEqual(self.snap()["pins"], {})
        self.assertEqual(self.status(), "registration_open")
        self.clock.t = DEADLINE + 100
        self.assertEqual(self.tick()["opened"], ["t1"])

    def test_nothing_happens_before_the_submission_deadline(self):
        self.ready(("ta", "tb"))
        self.clock.t = DEADLINE - 1
        out = self.tick()
        self.assertEqual((out["opened"], out["blocked"], out["waiting"]), ([], {}, {}))
        self.assertEqual((self.status(), self.snap()["pins"]), ("registration_open", {}))

    def test_the_bracket_leaves_out_tied_teams_the_qualification_draw_did_not_select(self):
        self.ready(("ta", "tb", "tc"))
        draw = T.draw_qualification(self.treg, ORG, "t1", ["tb", "tc"], 1, eligible=["ta", "tb", "tc"],
                                    now=self.clock)
        self.clock.t = DEADLINE
        out = self.tick(teams_of=lambda tid: ["ta", "tb", "tc"])
        self.assertEqual(out["opened"], ["t1"])
        bracket = B.get_bracket(self.flow.store, "t1")
        self.assertEqual(sorted(entry["team"] for entry in bracket["teams"]), sorted(["ta", *draw["selected"]]))
        self.assertEqual(sorted(self.snap()["pins"]["t1"]["teams"]), sorted(["ta", *draw["selected"]]))
        self.assertEqual(out["excluded"], {})

    def test_at_the_deadline_the_bracket_is_drawn_and_the_tournament_runs(self):
        self.ready()
        self.clock.t = DEADLINE
        out = self.tick()
        self.assertEqual((out["opened"], out["blocked"], out["waiting"]), (["t1"], {}, {}))
        self.assertEqual(self.status(), "running")
        b = B.get_bracket(self.flow.store, "t1")
        self.assertEqual((b["tournament_id"], b["map_pool"], len(b["teams"])), ("t1", "pool", 3))
        self.assertEqual(sorted(self.snap()["pins"]["t1"]["teams"]), ["ta", "tb", "tc"])

    def test_a_second_tick_changes_nothing(self):
        self.ready()
        self.clock.t = DEADLINE
        self.tick()
        before = (self.flow.store.snapshot()["brackets"], self.snap()["pins"], T.audit_log(self.treg, ADMIN, "t1"))
        out = self.tick()
        self.assertEqual((out["opened"], out["completed"], out["blocked"]), ([], [], {}))
        self.assertEqual((self.flow.store.snapshot()["brackets"], self.snap()["pins"], T.audit_log(self.treg, ADMIN, "t1")), before)

    def test_a_tick_that_died_after_the_draw_finishes_the_status_change(self):
        self.ready(("ta", "tb"))
        self.clock.t = DEADLINE
        self.open(("ta", "tb"), bracket_id="t1")                  # the draw happened, `mark_running` did not
        self.assertEqual(self.status(), "registration_open")
        self.assertEqual(self.tick()["opened"], ["t1"])
        self.assertEqual(self.status(), "running")
        self.assertEqual(len(self.flow.store.snapshot()["brackets"]), 1)

    def test_a_tournament_whose_registration_was_never_opened_is_left_alone(self):
        self.make("t2", open_=False)
        self.ready(("ta", "tb"))
        self.clock.t = DEADLINE
        self.tick()
        self.assertEqual(self.status("t2"), "approved")
        self.assertEqual(self.incidents(), [])

    def test_a_tournament_that_is_running_or_later_is_not_drawn_again(self):
        self.ready(("ta", "tb"))
        self.clock.t = DEADLINE
        self.tick()
        self.tick()
        self.assertEqual(self.status(), "running")

    def test_teams_come_from_the_uploads_unless_the_caller_names_them(self):
        self.ready(("ta", "tb", "tc"))
        self.assertEqual(S.teams_with_uploads(self.flow, "t1"), ["ta", "tb", "tc"])
        self.assertEqual(S.teams_with_uploads(self.flow, "t2"), [])
        self.clock.t = DEADLINE
        self.tick(teams_of=lambda tid: ["ta", "tb"])
        self.assertEqual([e["team"] for e in B.get_bracket(self.flow.store, "t1")["teams"]], ["ta", "tb"])


class Waiting(SchedBase):
    def test_an_unfinished_check_makes_the_tick_wait_without_an_incident_then_open(self):
        self.up("ta"), self.up("tb")
        self.check_all()
        self.up("ta", data=BOT + b"# v2\n", key="k2")             # newest version unchecked
        self.clock.t = DEADLINE
        out = self.tick()
        self.assertEqual((out["opened"], out["waiting"], out["blocked"]), ([], {"t1": ["ta"]}, {}))
        self.assertEqual((self.status(), self.snap()["pins"], self.incidents()), ("registration_open", {}, []))
        self.check_all()
        self.assertEqual(self.tick()["opened"], ["t1"])

    def test_the_tick_queues_the_check_that_nobody_queued(self):
        self.up("ta"), self.up("tb")
        self.check_all()
        R.submit(self.flow.registry, captain("ta"), "ta", "t1", "bot.py", BOT + b"# v2\n", idempotency_key="k2",
                 deadline_at=DEADLINE, now=self.clock)            # stored, no job
        self.assertEqual(J.list_jobs(self.flow.queue, J.QUEUED), [])
        self.clock.t = DEADLINE
        out = self.tick()
        self.assertEqual(len(out["housekeeping"]["checks"]["queued"]), 1)
        self.assertEqual([j["payload"] for j in J.list_jobs(self.flow.queue, J.QUEUED)], [{"submission_id": "ta-v2"}])
        self.assertEqual(out["waiting"], {"t1": ["ta"]})


class Blocked(SchedBase):
    def test_no_map_pool_blocks_with_one_incident_however_often_it_ticks(self):
        self.make("t2", pool=None)
        self.up("ta"), self.up("tb")                              # t1 is fine
        for t in ("tx", "ty"):
            self.up_to("t2", t)
        self.check_all()
        self.clock.t = DEADLINE
        out = self.tick()
        self.assertIn("map pool", out["blocked"]["t2"])
        self.tick(), self.tick()
        incs = self.incidents()
        self.assertEqual([(i["tournament_id"], i["status"]) for i in incs], [("t2", "open")])
        self.assertEqual(self.status("t2"), "registration_open")

    def test_the_incident_is_delivered_to_the_alert_channel_once(self):
        self.make("t2", pool=None)
        self.up("ta"), self.up("tb")                              # t1 is fine
        self.up_to("t2", "tx")
        self.check_all()
        self.clock.t = DEADLINE
        self.assertEqual(self.tick()["alerts"], 1)
        self.assertEqual(self.tick()["alerts"], 0)
        self.assertEqual([a["incident_type"] for a in self.alerts], ["tournament_blocked"])

    def test_a_cleared_block_is_resolved_and_a_later_one_alerts_again(self):
        self.make("t2", pool=None)
        self.up("ta"), self.up("tb")                              # t1 is fine
        for team in ("tx", "ty"):
            self.up_to("t2", team)
        self.check_all()
        self.clock.t = DEADLINE
        self.assertEqual(self.tick()["alerts"], 1)
        T.emergency_override(self.treg, ADMIN, "t2", "map_pool_id", "pool", "pool was missing", confirm=True,
                             now=self.clock)
        self.assertEqual(self.tick()["opened"], ["t2"])
        first, = self.incidents()
        self.assertEqual((first["status"], first["resolved_by"], first["resolved_at"] is not None),
                         ("resolved", "scheduler", True))

        # The running tournament runs into trouble later: that is news, not a repeat.
        def broken(reg, flow, rec, *rest):
            if rec["id"] == "t2":
                raise F.FlowError("bracket store is damaged")

        with mock.patch.object(S, "_finish", side_effect=broken):
            self.assertEqual(self.tick()["alerts"], 1)
            self.assertEqual(self.tick()["alerts"], 0)
        self.assertEqual([i["status"] for i in self.incidents()], ["resolved", "open"])
        self.assertEqual([a["incident_type"] for a in self.alerts], ["tournament_blocked"] * 2)

    def test_a_new_reason_replaces_the_open_incident_but_changing_numbers_do_not(self):
        self.up("ta"), self.up("tb")
        self.check_all()
        self.clock.t = DEADLINE
        for reason, alerts in (("port 6175 is busy", 1), ("port 6176 is busy", 0), ("the pool changed", 1)):
            with self.subTest(reason=reason), mock.patch.object(S, "_open", side_effect=F.FlowError(reason)):
                self.assertEqual(self.tick()["alerts"], alerts)
        self.assertEqual([(i["status"], i["details_redacted"]) for i in self.incidents()],
                         [("resolved", "FlowError: port 6175 is busy"), ("open", "FlowError: the pool changed")])

    def test_nobody_uploaded_anything_blocks(self):
        self.clock.t = DEADLINE
        self.assertIn("no team", self.tick()["blocked"]["t1"])

    def test_fewer_than_two_playable_teams_blocks_without_pinning_and_the_extension_recovers(self):
        self.up("ta"), self.up("tb", b"nothing useful\n")
        self.check_all()
        self.clock.t = DEADLINE
        out = self.tick()
        self.assertIn("at least 2", out["blocked"]["t1"])
        self.assertEqual((self.snap()["pins"], self.flow.store.snapshot().get("brackets", {})), ({}, {}))
        self.assertEqual(len(self.incidents()), 1)
        # An Admin extends; the second team uploads a good bot; the next ticks draw the bracket.
        T.extend_deadline(self.treg, ADMIN, "t1", "submission", DEADLINE + 5_000, "second team had a typo", confirm=True, now=self.clock)
        F.upload(self.flow, captain("tb"), "tb", "t1", "bot.py", BOT, idempotency_key="k9",
                 deadline_at=T.deadline(self.treg, "t1", "submission"), now=self.clock)
        self.assertEqual(self.tick()["opened"], [])               # deadline not reached again yet
        self.check_all()
        self.clock.t = DEADLINE + 5_000
        self.assertEqual(self.tick()["opened"], ["t1"])
        self.assertEqual(self.status(), "running")

    def test_a_bad_pool_blocks_that_tournament_and_not_the_others(self):
        self.make("t2", pool="no-such-pool")
        for t in ("ta", "tb"):
            self.up_to("t1", t)
        for t in ("tx", "ty"):
            self.up_to("t2", t)
        self.check_all()
        self.clock.t = DEADLINE
        out = self.tick()
        self.assertEqual(out["opened"], ["t1"])
        self.assertEqual(list(out["blocked"]), ["t2"])
        self.assertEqual([i["tournament_id"] for i in self.incidents()], ["t2"])

    def test_a_running_tournament_without_a_bracket_is_reported_not_ignored(self):
        self.clock.t = DEADLINE
        T.mark_running(self.treg, "t1", "scheduler", now=self.clock)
        out = self.tick()
        self.assertIn("t1", out["blocked"])
        self.assertEqual(len(self.incidents()), 1)


class Finishing(SchedBase):
    def start(self):
        self.ready(("ta", "tb"))
        self.clock.t = DEADLINE
        self.tick()

    def test_a_running_tournament_with_a_champion_completes(self):
        self.start()
        F.start_round(self.flow, "t1", 1, "org-1", now=self.clock)
        self.assertEqual(self.tick()["completed"], [])            # games not played yet
        self.play("t1")
        out = self.tick()
        self.assertEqual((out["completed"], self.status()), (["t1"], "completed"))
        self.assertEqual(self.tick()["completed"], [])            # once

    def test_the_replays_of_finished_games_are_stored_by_the_tick_when_a_vault_is_given(self):
        self.start()
        F.start_round(self.flow, "t1", 1, "org-1", now=self.clock)
        self.play("t1")
        vault = P.Vault(self.dir / "vault", P.ReplayIndex.at(self.dir / "replays.json"))
        out = self.tick(vault=vault)
        self.assertIn("t1", out["housekeeping"]["replays"])
        self.assertEqual(out["housekeeping"]["archived_skipped"], [])

    def test_a_tick_does_not_start_rounds(self):
        self.start()
        self.tick()
        self.assertEqual(B.get_bracket(self.flow.store, "t1")["rounds"][0]["status"], "ready")
        self.assertEqual(J.list_jobs(self.flow.queue, J.QUEUED), [])


def _row(email, team, n, role):
    return {"email": email, "team_key": team, "team_name": team.upper(), "member_number": n, "role": role}


class Registered(SchedBase):
    """The draw starts from the roster (CN-021): participants register with a code, a captain uploads with the
    Actor the registration hands out, and the tick draws the registered teams."""

    def setUp(self):
        super().setUp()
        self.roster = G.Registration.at(self.dir / "registration.json", self.treg)
        self.users = {}

    def register(self, teams=("ta", "tb", "tc"), confirm=True, *, tid="t1"):
        rows = [_row(f"{t}@uni.edu", t, 1, "captain") for t in teams]
        G.import_roster(self.roster, ADMIN, tid, rows, now=self.clock)
        codes = {}
        for item in G.issue_codes(self.roster, ADMIN, tid, now=self.clock)["issued"]:
            codes[item["entry_id"]] = item["code"]
        by_email = {e["email"]: e["id"] for e in G.list_roster(self.roster, ADMIN, tid)}
        for t in teams:
            user = f"user-{t}"
            G.claim(self.roster, tid, f"{t}@uni.edu", codes[by_email[f"{t}@uni.edu"]], user, now=self.clock)
            if confirm:
                G.confirm_email(self.roster, tid, user, now=self.clock)
            self.users[t] = user

    def upload(self, team):
        actor = G.actor_for(self.roster, self.users[team])
        return F.upload(self.flow, actor, team, "t1", "bot.py", BOT, idempotency_key="k1", deadline_at=DEADLINE,
                        now=self.clock)

    def draw(self):
        self.check_all()
        self.clock.t = DEADLINE
        return self.tick(registration=self.roster)

    def test_the_registered_teams_are_drawn_and_a_registered_team_without_a_bot_is_named_as_excluded(self):
        self.register()
        self.upload("ta")
        self.upload("tb")
        out = self.draw()
        self.assertEqual((out["opened"], out["blocked"]), (["t1"], {}))
        self.assertEqual(self.snap()["pins"]["t1"]["teams"], {"ta": "ta-v1", "tb": "tb-v1", "tc": None})
        self.assertEqual(sorted(e["team"] for e in B.get_bracket(self.flow.store, "t1")["teams"]), ["ta", "tb"])

    def test_a_team_that_is_not_on_the_roster_is_not_drawn_even_if_it_has_a_bot(self):
        self.register(("ta", "tb"))
        self.upload("ta")
        self.upload("tb")
        self.up_to("t1", "tx")                                  # an upload that did not come from a registration
        out = self.draw()
        self.assertEqual(out["opened"], ["t1"])
        self.assertEqual(sorted(self.snap()["pins"]["t1"]["teams"]), ["ta", "tb"])

    def test_a_captain_who_has_not_verified_the_email_cannot_upload_and_is_not_drawn(self):
        self.register(("ta", "tb"))
        self.upload("ta")
        self.upload("tb")
        self.register_unverified()
        with self.assertRaises(R.NotFound):
            self.upload("tc")
        out = self.draw()
        self.assertEqual(sorted(self.snap()["pins"]["t1"]["teams"]), ["ta", "tb"])
        self.assertEqual(out["opened"], ["t1"])

    def register_unverified(self):
        rows = [_row("tc@uni.edu", "tc", 1, "captain")]
        G.import_roster(self.roster, ADMIN, "t1", rows, now=self.clock)
        entry = next(e for e in G.list_roster(self.roster, ADMIN, "t1") if e["email"] == "tc@uni.edu")
        code = G.issue_codes(self.roster, ADMIN, "t1", [entry["id"]], now=self.clock)["issued"][0]["code"]
        G.claim(self.roster, "t1", "tc@uni.edu", code, "user-tc", now=self.clock)       # claimed, not confirmed
        self.users["tc"] = "user-tc"

    def test_with_nobody_registered_the_tournament_is_blocked_with_one_incident(self):
        self.clock.t = DEADLINE
        out = self.tick(registration=self.roster)
        self.assertIn("t1", out["blocked"])
        self.assertEqual(len(self.incidents()), 1)
        self.assertEqual(self.status(), "registration_open")

    def test_one_registered_team_with_a_bot_is_not_enough(self):
        self.register(("ta", "tb"))
        self.upload("ta")
        out = self.draw()
        self.assertIn("only 1 team(s)", out["blocked"]["t1"])
        self.assertEqual(self.snap()["pins"], {})                # nothing pinned: an extension can still fix it

    def test_the_whole_way_from_roster_to_a_completed_tournament(self):
        self.register(("ta", "tb", "tc"))
        self.upload("ta")
        self.upload("tb")
        self.assertEqual(self.draw()["opened"], ["t1"])
        F.start_round(self.flow, "t1", 1, "org-1", now=self.clock)
        self.play("t1")
        out = self.tick(registration=self.roster)
        self.assertEqual((out["completed"], self.status()), (["t1"], "completed"))

    def test_both_sources_at_once_are_refused(self):
        with self.assertRaises(ValueError):
            self.tick(registration=self.roster, teams_of=lambda tid: ["ta"])

    def test_a_registration_of_another_tournament_record_is_refused(self):
        other = G.Registration.at(self.dir / "other.json", T.Tournaments.at(self.dir / "other-t.json"))
        with self.assertRaises(ValueError):
            self.tick(registration=other)

    def test_without_a_registration_the_teams_that_uploaded_are_still_the_default(self):
        self.ready(("ta", "tb"))
        self.clock.t = DEADLINE
        self.assertEqual(self.tick()["opened"], ["t1"])


if __name__ == "__main__":
    unittest.main()
