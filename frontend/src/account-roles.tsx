import React, { useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";

type Role = "ADMIN" | "ORGANIZER" | "PARTICIPANT";
type Account = {
  id: string;
  username: string;
  email: string | null;
  status: "active" | "suspended" | "pending_verification" | "deleted";
  roles: Role[];
  access_version: number;
};
type Page = { items: Account[]; next_offset: number | null };

const pageSize = 25;
const names: Record<Role, string> = { ADMIN: "Admin", ORGANIZER: "Organizer", PARTICIPANT: "Participant" };
const roles = Object.keys(names) as Role[];
const readable = (value: string) => value.replaceAll("_", " ");

export function AccountRoles({ selfId }: { selfId: string }) {
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [page, setPage] = useState<Page>();
  const [target, setTarget] = useState<Account>();
  const [wanted, setWanted] = useState<Role | "">("");
  // The account whose access is being suspended or restored; the role form and this one never show together.
  const [access, setAccess] = useState<Account>();
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const formHeading = useRef<HTMLHeadingElement>(null);

  // Opening the form and completing a change both move focus to what just appeared.
  useEffect(() => { if (message) heading.current?.focus(); }, [message]);
  useEffect(() => { if (target || access) formHeading.current?.focus(); }, [target, access]);

  useEffect(() => {
    const controller = new AbortController();
    setPage(undefined);
    api<Page>(`/users/?limit=${pageSize}&offset=${offset}`, { signal: controller.signal })
      .then((response) => { if (!controller.signal.aborted) setPage(response); })
      .catch((error: Error) => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [offset, revision]);

  const clearForm = () => {
    setTarget(undefined);
    setAccess(undefined);
    setWanted("");
    setReason("");
    setConfirmed(false);
    setStale(false);
  };
  const reload = (next: number) => {
    setError("");
    setMessage("");
    clearForm();
    setOffset(next);
    setRevision((value) => value + 1);
  };

  const change = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!target || !wanted) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api(`/users/${encodeURIComponent(target.id)}/roles/`, {
        method: "PUT",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({
          roles: [wanted], expected_version: target.access_version, reason, confirm: confirmed,
        }),
      });
      // Giving up your own Admin role ends this screen's access, so the console loads afresh.
      if (target.id === selfId && wanted !== "ADMIN") {
        window.location.assign("/dashboard");
        return;
      }
      const done = `Role of ${target.username} changed to ${names[wanted]}.`;
      clearForm();
      setRevision((value) => value + 1);
      setMessage(done);
    } catch (error) {
      setError((error as Error).message);
      if (error instanceof ApiError && error.status === 409) setStale(true);
    } finally {
      setBusy(false);
    }
  };

  const suspending = access?.status === "active";
  const verb = suspending ? "Suspend" : "Reactivate";

  const changeAccess = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!access) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api(`/users/${encodeURIComponent(access.id)}/status/`, {
        method: "PUT",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({
          status: suspending ? "suspended" : "active",
          expected_version: access.access_version, reason, confirm: confirmed,
        }),
      });
      const done = `${access.username} was ${suspending ? "suspended" : "reactivated"}.`;
      clearForm();
      setRevision((value) => value + 1);
      setMessage(done);
    } catch (error) {
      setError((error as Error).message);
      if (error instanceof ApiError && error.status === 409) setStale(true);
    } finally {
      setBusy(false);
    }
  };

  const open = (account: Account, form: (value: Account) => void) => {
    setError("");
    setMessage("");
    clearForm();
    form(account);
  };

  const current = target?.roles[0];

  return (
    <>
      <div className="workspace-heading">
        <div>
          <h1 ref={heading} tabIndex={-1}>Accounts and roles</h1>
          <p>Each account holds one role. Operators create accounts and recover Admin access.</p>
        </div>
        <button className="text-button" onClick={() => reload(offset)} disabled={busy}>Refresh accounts</button>
      </div>
      {message && <p className="success" role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <section className="panel" aria-labelledby="accounts-heading">
        <h2 id="accounts-heading">Accounts</h2>
        {!page ? (!error && <p role="status">Loading accounts…</p>) :
          page.items.length === 0 ? <p>No accounts on this page.</p> : (
            <div className="table-wrap" role="region" aria-label="Account list table" tabIndex={0}>
              <table aria-label="Account list">
                <thead><tr><th scope="col">Account</th><th scope="col">Role</th><th scope="col">Change</th></tr></thead>
                <tbody>
                  {page.items.map((account) => (
                    <tr key={account.id}>
                      <th scope="row">{account.username}{account.id === selfId && " (you)"}
                        {account.email && account.email !== account.username &&
                          <span className="cell-detail">{account.email}</span>}
                      </th>
                      <td>{account.roles[0] ? names[account.roles[0]] : "—"}
                        <span className="cell-detail">{readable(account.status)}</span>
                      </td>
                      <td>{account.status === "active" ? (
                        <>
                          <button className="text-button" disabled={busy}
                            aria-label={`Change role of ${account.username}`}
                            onClick={() => open(account, setTarget)}>
                            Change
                          </button>
                          {account.id !== selfId && <button className="text-button" disabled={busy}
                            aria-label={`Suspend ${account.username}`} onClick={() => open(account, setAccess)}>
                            Suspend
                          </button>}
                        </>
                      ) : account.status === "suspended" ? (
                        <button className="text-button" disabled={busy}
                          aria-label={`Reactivate ${account.username}`} onClick={() => open(account, setAccess)}>
                          Reactivate
                        </button>
                      ) : "Unavailable"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        <nav className="notice-actions notice-pagination" aria-label="Account pages">
          <button className="text-button" disabled={busy || offset === 0}
            onClick={() => reload(Math.max(0, offset - pageSize))}>Previous</button>
          <span aria-live="polite">Page {Math.floor(offset / pageSize) + 1}</span>
          <button className="text-button" disabled={busy || page?.next_offset == null}
            onClick={() => { if (page?.next_offset != null) reload(page.next_offset); }}>Next</button>
        </nav>
      </section>
      {access && (
        <section className="panel" aria-labelledby="access-heading">
          <h2 id="access-heading" ref={formHeading} tabIndex={-1}>{verb} {access.username}</h2>
          <p>{suspending
            ? "They are signed out and cannot sign in. Their role, assignments, team place and history stay."
            : "They can sign in again with the role, assignments and team place they had."}</p>
          <form onSubmit={changeAccess}>
            <label>Reason
              <input required maxLength={500} value={reason} disabled={busy || stale}
                onChange={(event) => setReason(event.target.value)} />
            </label>
            <label className="review-confirm">
              <input type="checkbox" checked={confirmed} disabled={busy || stale}
                onChange={(event) => setConfirmed(event.target.checked)} />
              Confirm {suspending ? "suspending" : "reactivating"} {access.username}
            </label>
            <button className="primary" disabled={!confirmed || !reason.trim() || busy || stale}>
              {busy ? "Saving…" : verb}
            </button>
            <button type="button" className="text-button" onClick={clearForm} disabled={busy}>Cancel</button>
          </form>
          {stale && <p>Refresh accounts before trying again.</p>}
        </section>
      )}
      {target && current && (
        <section className="panel" aria-labelledby="change-heading">
          <h2 id="change-heading" ref={formHeading} tabIndex={-1}>Change role of {target.username}</h2>
          <p>Current role: {names[current]}. The roster, not the role, decides team membership.</p>
          <form onSubmit={change}>
            <label>New role
              <select required value={wanted} disabled={busy || stale}
                onChange={(event) => { setWanted(event.target.value as Role | ""); setConfirmed(false); }}>
                <option value="">Select a role</option>
                {roles.filter((role) => role !== current).map((role) => (
                  <option key={role} value={role}>{names[role]}</option>
                ))}
              </select>
            </label>
            {wanted && <>
              <ul>
                {wanted === "ADMIN" && <li>They control every tournament and account.</li>}
                {current === "ADMIN" && target.id !== selfId && <li>They lose all Admin screens.</li>}
                {current === "ORGANIZER" && <li>Their tournament assignments are revoked.</li>}
                {target.id === selfId && <li>This is your own account. You lose Admin access at once.</li>}
              </ul>
              <label>Reason
                <input required maxLength={500} value={reason} disabled={busy || stale}
                  onChange={(event) => setReason(event.target.value)} />
              </label>
              <label className="review-confirm">
                <input type="checkbox" checked={confirmed} disabled={busy || stale}
                  onChange={(event) => setConfirmed(event.target.checked)} />
                Confirm making {target.username} {wanted === "PARTICIPANT" ? "a" : "an"} {names[wanted]}
              </label>
              <button className="primary" disabled={!confirmed || !reason.trim() || busy || stale}>
                {busy ? "Changing…" : "Change role"}
              </button>
            </>}
            <button type="button" className="text-button" onClick={clearForm} disabled={busy}>Keep current role</button>
          </form>
          {stale && <p>Refresh accounts before trying again.</p>}
        </section>
      )}
    </>
  );
}
