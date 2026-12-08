import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";

type Deletion = {
  status: "none" | "queued" | "scheduled" | "executing" | "cancelled";
  can_cancel?: boolean;
  competing_tournaments?: string[];
  teams_left_without_captain?: { tournament_id: string; team_id: string }[];
};

const PATH = "/me/deletion-request/";

function explain(request: Deletion) {
  switch (request.status) {
    case "queued":
      return `Waiting while your team competes in ${request.competing_tournaments?.join(", ")}.`;
    case "scheduled":
      return "Your account will be deleted at the next processing run.";
    default:
      return "Deletion is in progress.";
  }
}

export function AccountDeletion() {
  const [request, setRequest] = useState<Deletion>();
  const [confirmed, setConfirmed] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);

  // A change swaps the controls, so focus moves to the panel heading.
  useEffect(() => { if (message) heading.current?.focus(); }, [message]);

  useEffect(() => {
    const controller = new AbortController();
    api<Deletion>(PATH, { signal: controller.signal })
      .then(setRequest)
      .catch((error: Error) => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, []);

  const change = async (method: "POST" | "DELETE", done: string) => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await api<Deletion>(PATH, {
        method, body: method === "POST" ? JSON.stringify({ confirm: true, password }) : undefined,
      });
      setRequest(result.status === "cancelled" ? { status: "none" } : result);
      setConfirmed(false);
      setPassword("");
      setMessage(done);
    } catch (error) {
      setError((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-labelledby="deletion-heading">
      <h2 id="deletion-heading" ref={heading} tabIndex={-1}>Delete account</h2>
      {message && <p className="success" role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {!request ? (!error && <p role="status">Checking for a deletion request…</p>) : request.status === "none" ? (
        <form onSubmit={(event: React.FormEvent) => {
          event.preventDefault();
          void change("POST", "Deletion requested.");
        }}>
          <p>
            Your roster entries and personal notices are removed and you can no longer sign in. Match results stay.
            While your team is competing, the request waits and you can cancel it.
          </p>
          <label className="review-confirm">
            <input type="checkbox" checked={confirmed} disabled={busy}
              onChange={(event) => setConfirmed(event.target.checked)} />
            I want to delete my account
          </label>
          <label>Password to confirm deletion
            <input type="password" required maxLength={256} autoComplete="current-password" value={password}
              disabled={busy} onChange={(event) => setPassword(event.target.value)} />
          </label>
          <button className="primary" disabled={busy || !confirmed || !password}>{busy ? "Saving…" : "Request deletion"}</button>
        </form>
      ) : (
        <>
          <p>{explain(request)}</p>
          {request.teams_left_without_captain && request.teams_left_without_captain.length > 0 && (
            <p>
              No other registered member can take over, so {
                request.teams_left_without_captain.map((team) => team.team_id).join(", ")
              } will be left without a captain.
            </p>
          )}
          {request.can_cancel && <button className="primary" disabled={busy}
            onClick={() => change("DELETE", "Deletion request cancelled.")}>Cancel deletion request</button>}
        </>
      )}
    </section>
  );
}
