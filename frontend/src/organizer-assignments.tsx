import React, { useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";

type Tournament = { id: string; name: string };
type Organizer = { id: string; username: string };
type Assignment = { id: string; organizer_user_id: string; assigned_at: string; active: boolean };
type Loaded = {
  organizers: Organizer[];
  assignments: Assignment[];
  version: number;
  truncated: boolean;
};

export function OrganizerAssignments({ tournament, backPath }: { tournament?: Tournament; backPath: string }) {
  if (!tournament) {
    return <section className="empty"><h1>Assigned Organizers</h1><p>This tournament is unavailable.</p></section>;
  }
  return <AssignmentManager tournament={tournament} backPath={backPath} />;
}

function AssignmentManager({ tournament, backPath }: { tournament: Tournament; backPath: string }) {
  const path = `/tournaments/${encodeURIComponent(tournament.id)}/organizer-assignments/`;
  const [data, setData] = useState<Loaded>();
  const [revision, setRevision] = useState(0);
  const [chosen, setChosen] = useState("");
  const [revoking, setRevoking] = useState<Assignment>();
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);

  // A completed change replaces its form, so focus returns to the page heading.
  useEffect(() => { if (message) heading.current?.focus(); }, [message]);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    Promise.all([
      api<{ items: Organizer[]; next_offset: number | null }>("/admin/organizers/?limit=200", { signal }),
      api<{ items: Assignment[]; access_version: number; next_offset: number | null }>(`${path}?limit=200`, { signal }),
    ]).then(([organizers, assignments]) => {
      if (signal.aborted) return;
      setData({
        organizers: organizers.items,
        assignments: assignments.items,
        version: assignments.access_version,
        truncated: organizers.next_offset !== null || assignments.next_offset !== null,
      });
    }).catch((error: Error) => { if (!signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [path, revision]);

  const clearForm = () => {
    setChosen("");
    setRevoking(undefined);
    setReason("");
    setConfirmed(false);
  };
  const refresh = () => {
    setData(undefined);
    setError("");
    setMessage("");
    setStale(false);
    clearForm();
    setRevision((value) => value + 1);
  };
  const name = (id: string) => data?.organizers.find((organizer) => organizer.id === id)?.username ?? `Account ${id}`;

  const change = async (event: React.FormEvent, target: string, init: RequestInit, done: string) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api(target, { ...init, headers: { "Idempotency-Key": crypto.randomUUID() } });
      clearForm();
      setData(undefined);
      setRevision((value) => value + 1);
      setMessage(done);
    } catch (error) {
      setError((error as Error).message);
      if (error instanceof ApiError && error.status === 409) setStale(true);
    } finally {
      setBusy(false);
    }
  };

  const assigned = new Set(data?.assignments.map((item) => item.organizer_user_id));
  const available = data?.organizers.filter((organizer) => !assigned.has(organizer.id)) ?? [];
  const confirmation = (label: string) => (
    <>
      <label>Reason
        <input required maxLength={500} value={reason} disabled={busy || stale}
          onChange={(event) => setReason(event.target.value)} />
      </label>
      <label className="review-confirm">
        <input type="checkbox" checked={confirmed} disabled={busy || stale}
          onChange={(event) => setConfirmed(event.target.checked)} />
        {label}
      </label>
    </>
  );
  const ready = confirmed && reason.trim() && !busy && !stale;

  return (
    <>
      <div className="workspace-heading">
        <div>
          <p className="eyebrow">{tournament.name}</p>
          <h1 ref={heading} tabIndex={-1}>Assigned Organizers</h1>
        </div>
        <a href={backPath}>Back to tournament</a>
      </div>
      {message && <p className="success" role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <button className="text-button" onClick={refresh} disabled={busy}>Refresh assignments</button>
      {!data ? (!error && <p role="status">Loading assignments…</p>) : (
        <>
          <section className="panel" aria-labelledby="current-heading">
            <h2 id="current-heading">Current access</h2>
            {data.truncated && <p>Only the first 200 accounts are shown.</p>}
            {data.assignments.length === 0 ? <p>No Organizer is assigned to this tournament.</p> : (
              <div className="table-wrap" role="region" aria-label="Current assignments table" tabIndex={0}>
                <table aria-label="Current assignments">
                  <thead><tr><th scope="col">Organizer</th><th scope="col">Assigned</th><th scope="col">Access</th></tr></thead>
                  <tbody>
                    {data.assignments.map((item) => (
                      <tr key={item.id}>
                        <th scope="row">{name(item.organizer_user_id)}</th>
                        <td>{new Date(item.assigned_at).toLocaleString()}</td>
                        <td>
                          <button className="text-button" disabled={busy || stale}
                            aria-label={`Revoke ${name(item.organizer_user_id)}`}
                            onClick={() => { clearForm(); setRevoking(item); }}>Revoke</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {revoking && (
              <form onSubmit={(event) => change(event, `${path}${revoking.id}/`, {
                method: "DELETE",
                body: JSON.stringify({ confirm: confirmed, expected_version: data.version, reason }),
              }, "Assignment revoked.")}>
                <h3>Revoke {name(revoking.organizer_user_id)}</h3>
                <p>They lose this tournament at their next request. The assignment history is kept.</p>
                {confirmation(`Confirm revoking ${name(revoking.organizer_user_id)}`)}
                <button className="primary" disabled={!ready}>Revoke assignment</button>
                <button type="button" className="text-button" onClick={clearForm} disabled={busy}>Keep assignment</button>
              </form>
            )}
          </section>
          <section className="panel" aria-labelledby="assign-heading">
            <h2 id="assign-heading">Assign an Organizer</h2>
            {data.organizers.length === 0 ? <p>No Organizer accounts are provisioned. An operator creates them.</p> :
              available.length === 0 ? <p>Every provisioned Organizer is already assigned.</p> : (
                <form onSubmit={(event) => change(event, path, {
                  method: "POST",
                  body: JSON.stringify({
                    organizer_user_id: chosen, confirm: confirmed, expected_version: data.version, reason,
                  }),
                }, "Organizer assigned.")}>
                  <label>Organizer
                    <select required value={revoking ? "" : chosen} disabled={busy || stale}
                      onChange={(event) => { clearForm(); setChosen(event.target.value); }}>
                      <option value="">Select an Organizer</option>
                      {available.map((organizer) => (
                        <option key={organizer.id} value={organizer.id}>{organizer.username}</option>
                      ))}
                    </select>
                  </label>
                  {chosen && <>
                    {confirmation(`Confirm assigning ${name(chosen)}`)}
                    <button className="primary" disabled={!ready}>Assign Organizer</button>
                  </>}
                </form>
              )}
          </section>
        </>
      )}
    </>
  );
}
