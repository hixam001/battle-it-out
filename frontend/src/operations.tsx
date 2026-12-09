import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { api } from "./api";

type Incident = {
  id: string;
  source: string;
  incident_type: string;
  job_id: string | null;
  match_id: string | null;
  submission_id: string | null;
  tournament_id: string | null;
  attempt_count: number | null;
  alerted_admin_at: string | null;
  can_resume?: boolean;
  round_number?: number;
  can_close?: boolean;
};
type OperationsSnapshot = {
  status: {
    open_incidents: number;
    unalerted_incidents: number;
    unalerted_failed_emails: number;
    queue: Record<"queued" | "running" | "done" | "dead", number>;
    email: Record<"pending" | "sending" | "sent" | "failed" | "skipped", number>;
  };
  incidents: Incident[];
  dead_jobs: { id: string; kind: string; failures: number; revive_incident_id?: string }[];
  account_deletions: {
    scheduled: number; queued: number; executing: number; truncated: boolean;
  };
  audit: { action: string; tournament_id: string; created_at: string }[];
};
type Recovery = { type: "match" | "job" | "incident"; id: string; incident: string };

const actions = {
  match: { route: "matches", action: "resume", title: "Resume match", confirm: "Confirm resume", label: "Recovery reason" },
  job: { route: "jobs", action: "revive", title: "Revive job", confirm: "Confirm revival", label: "Recovery reason" },
  incident: { route: "incidents", action: "close", title: "Close incident", confirm: "Confirm closing", label: "Closing reason" },
};

const readable = (value: string) => value.replaceAll("_", " ");

export function Operations() {
  const [data, setData] = useState<OperationsSnapshot>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [recovery, setRecovery] = useState<Recovery>();
  const [recoveryError, setRecoveryError] = useState("");
  const [receipt, setReceipt] = useState("");
  const [saving, setSaving] = useState(false);
  const reasonField = useRef<HTMLInputElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => { if (recovery) reasonField.current?.focus(); }, [recovery]);

  useEffect(() => {
    const controller = new AbortController();
    api<OperationsSnapshot>("/admin/operations/", { signal: controller.signal })
      .then((snapshot) => { if (!controller.signal.aborted) setData(snapshot); })
      .catch((error: Error) => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [revision]);

  function refresh() {
    setData(undefined);
    setError("");
    setRevision((value) => value + 1);
  }

  function choose(action: Recovery, button: HTMLButtonElement) {
    trigger.current = button;
    setReceipt("");
    setRecoveryError("");
    setRecovery(action);
  }

  async function recover(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!recovery || saving) return;
    const reason = String(new FormData(event.currentTarget).get("reason")).trim();
    if (!reason) {
      setRecoveryError("Enter a reason.");
      return;
    }
    setSaving(true);
    setRecoveryError("");
    const { route, action } = actions[recovery.type];
    const target = recovery.type === "incident" ? {} : { incident_id: recovery.incident };
    try {
      const result = await api<{ job_id: string }>(`/admin/operations/${route}/${encodeURIComponent(recovery.id)}/${action}/`, {
        method: "POST", body: JSON.stringify({ confirm: true, reason, ...target }),
      });
      setReceipt(recovery.type === "match" ? `Round queued as job ${result.job_id}.`
        : recovery.type === "job" ? `Job ${result.job_id} returned to the queue.` : "Incident closed.");
      setRecovery(undefined);
      refresh();
    } catch (error) {
      setRecoveryError((error as Error).message);
    } finally {
      setSaving(false);
    }
  }

  const loading = !data && !error;
  return (
    <>
      <div className="workspace-heading">
        <h1>Operations</h1>
        <button className="text-button" onClick={refresh} disabled={loading || saving}>Refresh operations</button>
      </div>
      {receipt && <p role="status">{receipt}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {loading && <p role="status">Loading service state…</p>}
      {recovery && <section className="panel" aria-labelledby="operation-recovery">
        <h2 id="operation-recovery">{actions[recovery.type].title} {recovery.id}</h2>
        {recovery.type === "incident" && <p>Closing records that you dealt with it. It repairs nothing.</p>}
        <form onSubmit={recover} key={`${recovery.type}/${recovery.id}`}>
          <label htmlFor="recovery-reason">{actions[recovery.type].label}</label>
          <input id="recovery-reason" name="reason" ref={reasonField} required maxLength={500} disabled={saving} />
          {recoveryError && <p className="error" role="alert">{recoveryError}</p>}
          <div className="panel-toolbar">
            <button className="text-button" type="submit" disabled={saving}>
              {actions[recovery.type].confirm}
            </button>
            <button className="text-button" type="button" disabled={saving} onClick={() => {
              setRecovery(undefined);
              trigger.current?.focus();
            }}>Cancel</button>
          </div>
        </form>
      </section>}
      {data && <>
        <div className="stats">
          <div><span>Open incidents</span><strong>{data.status.open_incidents}</strong></div>
          <div><span>Unalerted incidents</span><strong>{data.status.unalerted_incidents}</strong></div>
          <div><span>Failed emails awaiting alert</span><strong>{data.status.unalerted_failed_emails}</strong></div>
          <div><span>Dead jobs</span><strong>{data.dead_jobs.length}</strong></div>
        </div>
        <section className="panel">
          <h2 id="operations-incidents">Open incidents</h2>
          {data.incidents.length ? <div className="table-wrap" role="region" aria-labelledby="operations-incidents" tabIndex={0}>
            <table aria-label="Open incidents">
              <thead><tr><th scope="col">Incident</th><th scope="col">Source</th><th scope="col">Reference</th>
                <th scope="col">Attempts</th><th scope="col">Admin alert</th><th scope="col">Recovery</th></tr></thead>
              <tbody>{data.incidents.map((incident) => (
                <tr key={`${incident.source}/${incident.id}`}>
                  <th scope="row">{readable(incident.incident_type)}</th><td>{incident.source}</td>
                  <td>{incident.match_id ?? incident.job_id ?? incident.submission_id ?? incident.tournament_id ?? incident.id}</td>
                  <td>{incident.attempt_count ?? "—"}</td>
                  <td>{incident.alerted_admin_at ? <Timestamp value={incident.alerted_admin_at} /> : "Pending"}</td>
                  <td>{incident.can_resume && incident.match_id &&
                    <button className="text-button" disabled={saving} onClick={(event) => choose({
                      type: "match", id: incident.match_id!, incident: incident.id,
                    }, event.currentTarget)}>Resume match</button>}
                    {incident.can_close &&
                    <button className="text-button" disabled={saving} onClick={(event) => choose({
                      type: "incident", id: incident.id, incident: incident.id,
                    }, event.currentTarget)}>Close incident</button>}
                    {incident.can_resume && <div>{incident.tournament_id} · Round {incident.round_number}</div>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div> : <p>No open incidents.</p>}
        </section>
        <section className="panel">
          <h2>Dead jobs</h2>
          {data.dead_jobs.length ? <div className="table-wrap" role="region" aria-label="Dead jobs table" tabIndex={0}>
            <table aria-label="Dead jobs">
              <thead><tr><th scope="col">Job ID</th><th scope="col">Type</th><th scope="col">Failures</th>
                <th scope="col">Recovery</th></tr></thead>
              <tbody>{data.dead_jobs.map((job) => (
                <tr key={job.id}><th scope="row">{job.id}</th><td>{readable(job.kind)}</td><td>{job.failures}</td>
                  <td>{job.revive_incident_id && <button className="text-button" disabled={saving} onClick={(event) => choose({
                    type: "job", id: job.id, incident: job.revive_incident_id!,
                  }, event.currentTarget)}>Revive job</button>}</td></tr>
              ))}</tbody>
            </table>
          </div> : <p>No dead jobs.</p>}
        </section>
        <section className="panel">
          <h2>Service counts</h2>
          <div className="two-col">
            <StatusCounts name="Worker queue" rows={[
              ["Queued", data.status.queue.queued],
              ["Running", data.status.queue.running],
              ["Completed", data.status.queue.done],
              ["Dead", data.status.queue.dead],
            ]} />
            <StatusCounts name="Email delivery" rows={[
              ["Pending", data.status.email.pending],
              ["Sending", data.status.email.sending],
              ["Sent", data.status.email.sent],
              ["Failed", data.status.email.failed],
              ["Skipped", data.status.email.skipped],
            ]} />
          </div>
        </section>
        <section className="panel" aria-labelledby="operations-deletions">
          <h2 id="operations-deletions">Account deletion requests</h2>
          <StatusCounts name="Unfinished requests" rows={[
            ["Scheduled", data.account_deletions.scheduled],
            ["Waiting for the team", data.account_deletions.queued],
            ["In progress", data.account_deletions.executing],
          ]} />
          {data.account_deletions.truncated && <p>Only the oldest requests are counted.</p>}
        </section>
        <section className="panel">
          <div className="panel-toolbar">
            <h2>Recent audit events</h2><a href="/admin/audit">Open global audit log</a>
          </div>
          {data.audit.length ? <ul className="plain-list">{data.audit.map((item, index) => (
            <li className="map-row" key={index}>
              <strong>{readable(item.action)}</strong>
              <span>{item.tournament_id} · <Timestamp value={item.created_at} /></span>
            </li>
          ))}</ul> : <p>No web audit events recorded.</p>}
        </section>
      </>}
    </>
  );
}

function StatusCounts({ name, rows }: { name: string; rows: [string, number][] }) {
  return (
    <div className="table-wrap" role="region" aria-label={`${name} table`} tabIndex={0}>
      <table aria-label={name}>
        <thead><tr><th scope="col">{name}</th><th scope="col">Count</th></tr></thead>
        <tbody>{rows.map(([status, count]) => (
          <tr key={status}><th scope="row">{status}</th><td>{count}</td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function Timestamp({ value }: { value: string }) {
  return <time dateTime={value}>{new Date(value).toLocaleString(undefined, { timeZoneName: "short" })}</time>;
}
