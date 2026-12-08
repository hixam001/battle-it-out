import { useEffect, useRef, useState } from "react";
import { api } from "./api";

type Person = { email: string; name: string; new: boolean };
type Mapping = { team: number | null; members: { email: number; name: number | null }[] };
type Code = { email: string; name: string; team_name: string; code: string; delivery?: "sent" | "failed" };
type Report = {
  columns: string[];
  mapping: Mapping;
  teams: { row: number; team_name: string; members: Person[] }[];
  new_participants: number;
  problems: { row: number; reason: string }[];
  notes: { row: number; reason: string }[];
  not_in_sheet: number;
  created?: number;
  rejected?: { email: string; reason: string }[];
  codes?: Code[];
  registered?: number;
  already_had_code?: number;
  codes_unavailable?: string | null;
};

/** A cell for a spreadsheet: names come from a public form, so none may start a formula. */
function cell(value: string) {
  const safe = /^[=+\-@\t\r]/.test(value) ? "'" + value : value;
  return `"${safe.replaceAll('"', '""')}"`;
}

function invitationSheet(codes: Code[], tournament: string) {
  const link = `${location.origin}/register?tournament=${encodeURIComponent(tournament)}`;
  const rows = [["name", "email", "team", "invitation_code", "tournament_id", "register_link"],
    ...codes.map((item) => [item.name, item.email, item.team_name, item.code, tournament, link])];
  return "﻿" + rows.map((row) => row.map(cell).join(",")).join("\r\n") + "\r\n";
}

function download(codes: Code[], tournament: string) {
  const url = URL.createObjectURL(new Blob([invitationSheet(codes, tournament)], { type: "text/csv;charset=utf-8" }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `invitations-${tournament}.csv`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const count = (number: number, one: string, many: string) => `${number} ${number === 1 ? one : many}`;

export function SheetImport({ path, tournament, admin, onImport }: {
  path: string; tournament: string; admin: boolean; onImport: () => void;
}) {
  const [file, setFile] = useState<File>();
  const [report, setReport] = useState<Report>();
  const [mapping, setMapping] = useState<Mapping>();
  const [replace, setReplace] = useState(false);
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const done = report?.created !== undefined;
  const outcome = useRef<HTMLHeadingElement>(null);
  // The button that applied the sheet is gone once it has, so focus moves to the result.
  useEffect(() => {
    if (done) outcome.current?.focus();
  }, [done]);

  async function send(chosen: File, columns: Mapping | undefined, apply: boolean) {
    setBusy(true);
    setError("");
    try {
      const body = new FormData();
      body.append("file", chosen);
      if (columns) body.append("mapping", JSON.stringify(columns));
      if (apply) body.append("apply", "true");
      if (apply && replace) body.append("replace_codes", "true");
      const result = await api<Report>(path + "spreadsheet/", {
        method: "POST", body, headers: { "Idempotency-Key": key || crypto.randomUUID() },
      });
      setReport(result);
      setMapping(result.mapping);
      if (apply) {
        if (result.codes?.length) download(result.codes, tournament);
        onImport();
      }
    } catch (error) {
      setError((error as Error).message);
      if (!apply) setReport(undefined);
    } finally {
      setBusy(false);
    }
  }

  const choose = (change: Mapping) => {
    setMapping(change);
    if (file && change.team !== null && change.members.length) void send(file, change, false);
  };
  const option = (label: string, value: number | null, none: string, change: (value: number | null) => void) => (
    <label>{label}
      <select aria-label={label} value={value ?? ""} disabled={busy || done}
        onChange={(event) => change(event.target.value === "" ? null : Number(event.target.value))}>
        <option value="">{none}</option>
        {report!.columns.map((heading, index) => <option key={index} value={index}>{heading || `Column ${index + 1}`}</option>)}
      </select>
    </label>
  );

  return (
    <section className="panel sheet-import" aria-labelledby="sheet-heading">
      <h2 id="sheet-heading">Import the registration form</h2>
      <p>Upload the response sheet of your Google Form (.xlsx or .csv, up to 1 MiB), one response per team. Each
        person gets their own invitation code. Uploading a newer copy later only adds new people.</p>
      <label>Response sheet
        <input type="file" accept=".xlsx,.csv" disabled={busy} onChange={(event) => {
          const chosen = event.target.files?.[0];
          setFile(chosen);
          setReport(undefined);
          setMapping(undefined);
          setReplace(false);
          setKey(crypto.randomUUID());
          setError("");
          if (chosen) void send(chosen, undefined, false);
        }} />
      </label>
      {busy && <p role="status">Reading the sheet…</p>}
      {error && <p className="error" role="alert">{error}</p>}

      {report && mapping && !done && (
        <>
          <h3>Columns</h3>
          {option("Team name", mapping.team, "Choose a column", (team) => choose({ ...mapping, team }))}
          {mapping.members.map((member, position) => (
            <div className="sheet-pair" key={position}>
              {option(position === 0 ? "Captain email" : `Member ${position + 1} email`, member.email, "Remove", (email) =>
                choose({ ...mapping, members: email === null
                  ? mapping.members.filter((_, i) => i !== position)
                  : mapping.members.map((m, i) => i === position ? { ...m, email } : m) }))}
              {option(position === 0 ? "Captain name" : `Member ${position + 1} name`, member.name, "Not in the sheet", (name) =>
                choose({ ...mapping, members: mapping.members.map((m, i) => i === position ? { ...m, name } : m) }))}
            </div>
          ))}
          {mapping.members.length < 10 && option(
            mapping.members.length === 0 ? "Captain email" : "Add another email column", null, "Choose a column", (email) => {
              if (email !== null) choose({ ...mapping, members: [...mapping.members, { email, name: null }] });
            })}
        </>
      )}

      {report && report.teams.length + report.problems.length > 0 && !done && (
        <>
          <h3>What will happen</h3>
          <p role="status">{count(report.teams.length, "team", "teams")}.{" "}
            {count(report.new_participants, "person", "people")} to add.{" "}
            {count(report.problems.length, "response", "responses")} left out.</p>
          <ul aria-label="First teams in the sheet">{report.teams.slice(0, 5).map((team) => (
            <li key={team.row}>{team.team_name}: {team.members.map((m) => m.email).join(", ")}</li>
          ))}</ul>
        </>
      )}
      {report && report.problems.length > 0 && <ul aria-label="Responses left out">{report.problems.map((p, i) => (
        <li key={i}>Row {p.row}: {p.reason}</li>
      ))}</ul>}
      {report && report.notes.length > 0 && <ul aria-label="Notes on the sheet">{report.notes.map((p, i) => (
        <li key={i}>Row {p.row}: {p.reason}</li>
      ))}</ul>}
      {report && report.not_in_sheet > 0 &&
        <p>On the roster but not in this sheet: {count(report.not_in_sheet, "person", "people")}. Nobody is removed.</p>}

      {report && !done && report.teams.length > 0 && file && mapping && (
        <>
          {admin && <label className="review-confirm">
            <input type="checkbox" checked={replace} disabled={busy} onChange={(event) => setReplace(event.target.checked)} />
            Also make new codes for people who already have one and have not registered (their old codes stop working)
          </label>}
          <button className="primary" type="button" disabled={busy} onClick={() => void send(file, mapping, true)}>
            Add people and create codes
          </button>
        </>
      )}

      {report && done && (
        <div className="sheet-done">
          <h3 ref={outcome} tabIndex={-1}>Done</h3>
          <p role="status">Added {report.created}. Codes created: {report.codes?.length ?? 0}.{" "}
            Already had a code: {report.already_had_code ?? 0}. Already registered: {report.registered ?? 0}.</p>
          {report.codes_unavailable && <p className="error" role="alert">
            No codes were created: {report.codes_unavailable}. Upload the sheet again once registration is open.</p>}
          {report.rejected && report.rejected.length > 0 && <ul aria-label="People not added">
            {report.rejected.map((item) => <li key={item.email}>{item.email}: {item.reason}</li>)}</ul>}
          {Boolean(report.codes?.length) && <>
            <p><strong>Keep the downloaded file.</strong> The codes cannot be shown again after you leave this
              page. Send each code only to the address beside it.</p>
            <button className="primary" type="button" onClick={() => download(report.codes!, tournament)}>
              Download invitation sheet again
            </button>
          </>}
        </div>
      )}
    </section>
  );
}
