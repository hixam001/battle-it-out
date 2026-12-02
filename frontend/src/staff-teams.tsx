import React, { useEffect, useRef, useState } from "react";
import { api, listAll } from "./api";
import { ReadOnlySubmissions, TeamRoster } from "./participant";

type Tournament = { id: string; name: string; status: string; deadlines: { submission: number } };
type RosterTeam = { team_key: string; team_name: string };

export function StaffTeams({ tournament, backPath, admin }: {
  tournament?: Tournament; backPath: string; admin: boolean;
}) {
  if (!tournament) return <section className="empty"><h1>Tournament teams</h1><p>This tournament is unavailable.</p></section>;
  return <TeamDirectory tournament={tournament} backPath={backPath} admin={admin} />;
}

/** Deleting hides the team from its members after archive; only an Admin brings it back. */
function TeamProfileControls({ tournament, team, admin }: { tournament: Tournament; team: string; admin: boolean }) {
  const path = `/tournaments/${encodeURIComponent(tournament.id)}/teams/${encodeURIComponent(team)}/`;
  const [deletedAt, setDeletedAt] = useState<string | null>();
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);

  // A change replaces the form, so focus moves to the panel heading.
  useEffect(() => { if (message) heading.current?.focus(); }, [message]);

  useEffect(() => {
    const controller = new AbortController();
    api<{ deleted_at?: string }>(path, { signal: controller.signal })
      .then((profile) => setDeletedAt(profile.deleted_at ?? null))
      .catch((error: Error) => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [path]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const restoring = Boolean(deletedAt);
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await api<{ deleted_at: string | null }>(restoring ? `${path}restore/` : path, {
        method: restoring ? "POST" : "DELETE",
        body: JSON.stringify({ confirm: confirmed, reason }),
      });
      setDeletedAt(result.deleted_at);
      setReason("");
      setConfirmed(false);
      setMessage(restoring ? "Team profile restored." : "Team profile deleted.");
    } catch (error) {
      setError((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-labelledby="team-profile-heading">
      <h2 id="team-profile-heading" ref={heading} tabIndex={-1}>{deletedAt ? "Deleted team" : "Delete team profile"}</h2>
      {message && <p className="success" role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {deletedAt === undefined ? (!error && <p role="status">Checking the team profile…</p>) : (
        <>
          <p>{deletedAt
            ? `Deleted on ${new Date(deletedAt).toLocaleString()}. Members cannot open this team's roster or bot files.`
            : "Members lose access to this team's roster and bot files. Results and audit history are kept, and an Admin can restore the team."}</p>
          {deletedAt && !admin ? <p>Only an Admin can restore it.</p> : (
            <form onSubmit={submit}>
              <label>Reason
                <input required maxLength={500} value={reason} disabled={busy}
                  onChange={(event) => setReason(event.target.value)} />
              </label>
              <label className="review-confirm">
                <input type="checkbox" checked={confirmed} disabled={busy}
                  onChange={(event) => setConfirmed(event.target.checked)} />
                {deletedAt ? `Confirm restoring ${team}` : `Confirm deleting ${team}`}
              </label>
              <button className="primary" disabled={busy || !confirmed || !reason.trim()}>
                {busy ? "Saving…" : deletedAt ? "Restore team" : "Delete team profile"}
              </button>
            </form>
          )}
        </>
      )}
    </section>
  );
}

function TeamDirectory({ tournament, backPath, admin }: { tournament: Tournament; backPath: string; admin: boolean }) {
  const id = encodeURIComponent(tournament.id);
  const [teams, setTeams] = useState<Map<string, string>>();
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    listAll<{ items: RosterTeam[] }>(`/tournaments/${id}/roster/`, { signal: controller.signal })
      .then(({ items }) => {
        if (controller.signal.aborted) return;
        const directory = new Map<string, string>();
        for (const entry of items) directory.set(entry.team_key, entry.team_name);
        setTeams(directory);
        setSelected((current) => directory.has(current) ? current : directory.keys().next().value ?? "");
      })
      .catch((error: Error) => {
        if (controller.signal.aborted) return;
        setTeams(undefined);
        setSelected("");
        setError(error.message);
      });
    return () => controller.abort();
  }, [id, revision]);

  return (
    <>
      <div className="workspace-heading">
        <div><p className="eyebrow">{tournament.name}</p><h1>Tournament teams</h1></div>
        <a href={backPath}>Back to tournament</a>
      </div>
      <section className="panel" aria-label="Team directory">
        <button className="text-button" onClick={() => setRevision((value) => value + 1)}>Refresh team list</button>
        {error ? <p className="error" role="alert">{error}</p> :
          !teams ? <p role="status">Loading teams…</p> :
          teams.size === 0 ? <p>No teams are on the roster.</p> : (
            <label>Team
              <select value={selected} onChange={(event) => setSelected(event.target.value)}>
                {Array.from(teams, ([team, name]) => <option key={team} value={team}>{name} ({team})</option>)}
              </select>
            </label>
          )}
      </section>
      {teams?.has(selected) && (
        <>
          <section className="panel" aria-label="Selected team">
            <TeamRoster key={selected} cup={tournament} team={selected} />
          </section>
          <ReadOnlySubmissions key={selected} cup={tournament} team={selected} />
          {tournament.status === "archived" &&
            <TeamProfileControls key={`profile/${selected}`} tournament={tournament} team={selected} admin={admin} />}
        </>
      )}
    </>
  );
}
