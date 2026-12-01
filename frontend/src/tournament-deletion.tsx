import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { adminTournamentList } from "./tournament-management";

type Preview = {
  deletable: boolean;
  blocked_reason: string | null;
  operational_data: "present" | "removed";
  counts: {
    roster_entries: number; submissions: number; matches: number; notifications: number; jobs: number;
    organizer_assignments: number; disputes_kept: number;
  };
};
type Outcome = { operational_data: "removed" | "pending" };

const REMOVED: [keyof Preview["counts"], string][] = [
  ["roster_entries", "Roster entries"],
  ["submissions", "Bot versions and their source files"],
  ["matches", "Games, results and match files"],
  ["notifications", "Notifications"],
  ["jobs", "Queued or finished jobs"],
  ["organizer_assignments", "Organizer assignments (revoked)"],
];

/** Permanent deletion: counts first, then a reason and an explicit confirmation. There is no undo. */
export function TournamentDeletion({ id, name }: { id: string; name: string }) {
  const path = `/tournaments/${encodeURIComponent(id)}/`;
  const [preview, setPreview] = useState<Preview>();
  const [reviewing, setReviewing] = useState(false);
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [outcome, setOutcome] = useState<Outcome>();
  const heading = useRef<HTMLHeadingElement>(null);

  // The review and the result replace the controls that opened them.
  useEffect(() => { if (preview || outcome) heading.current?.focus(); }, [preview, outcome]);

  const review = async () => {
    setReviewing(true);
    setError("");
    try {
      setPreview(await api<Preview>(`${path}deletion-preview/`));
    } catch (error) {
      setError((error as Error).message);
    } finally {
      setReviewing(false);
    }
  };

  const remove = async (event?: React.FormEvent) => {
    event?.preventDefault();
    setBusy(true);
    setError("");
    try {
      setOutcome(await api<Outcome>(path, { method: "DELETE", body: JSON.stringify({ confirm: true, reason }) }));
    } catch (error) {
      setError((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-labelledby="deletion-review-heading">
      <h2 id="deletion-review-heading" ref={heading} tabIndex={-1}>Delete permanently</h2>
      {error && <p className="error" role="alert">{error}</p>}
      {outcome ? (
        <>
          <p className="success" role="status">
            {outcome.operational_data === "removed"
              ? `${name} was permanently deleted. Its audit history is kept.`
              : `${name} is deleted, but a worker is still using some of its data.`}
          </p>
          {outcome.operational_data === "pending" &&
            <button className="primary" disabled={busy} onClick={() => remove()}>Finish removing data</button>}
          <p><a href={adminTournamentList}>All tournaments</a>{" · "}<a href="/admin/audit">Global audit log</a></p>
        </>
      ) : !preview ? (
        <>
          <p>Removes this tournament's operational data. It cannot be undone.</p>
          <button className="text-button" disabled={reviewing} onClick={review}>
            {reviewing ? "Counting…" : "Review what would be removed"}
          </button>
        </>
      ) : (
        <>
          <p>Deleting {name} cannot be undone. This will be removed:</p>
          <dl className="numbers">
            {REMOVED.map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{preview.counts[key]}</dd></div>)}
          </dl>
          <p>
            Kept: the audit history and this tournament's dispute records ({preview.counts.disputes_kept}).
            Participant accounts are not deleted.
          </p>
          {!preview.deletable ? (
            <>
              <p role="status">{preview.blocked_reason ?? "This tournament's data has already been removed."}</p>
              <button className="text-button" disabled={reviewing} onClick={review}>Check again</button>
            </>
          ) : (
            <form onSubmit={remove}>
              <label>Reason
                <input required maxLength={500} value={reason} disabled={busy}
                  onChange={(event) => setReason(event.target.value)} />
              </label>
              <label className="review-confirm">
                <input type="checkbox" checked={confirmed} disabled={busy}
                  onChange={(event) => setConfirmed(event.target.checked)} />
                Confirm permanently deleting {name}
              </label>
              <button className="primary" disabled={busy || !confirmed || !reason.trim()}>
                {busy ? "Deleting…" : "Delete tournament permanently"}
              </button>
            </form>
          )}
        </>
      )}
    </section>
  );
}
