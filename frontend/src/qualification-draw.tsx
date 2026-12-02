import React, { useEffect, useRef, useState } from "react";
import { api, listAll } from "./api";

type Draw = { teams: string[]; slots: number; selected: string[]; drawn_at: string };
type Entry = { team_key: string; team_name: string; status: string };

const places = (count: number) => `${count} ${count === 1 ? "place" : "places"}`;

function useDraw(path: string, revision: unknown) {
  const [draw, setDraw] = useState<Draw | null>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    setDraw(undefined);
    setError("");
    api<{ draw: Draw | null }>(path, { signal: controller.signal })
      .then((response) => { if (!controller.signal.aborted) setDraw(response.draw); })
      .catch((error: Error) => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [path, revision]);
  return { draw, error, setDraw };
}

function Result({ draw, headingRef }: { draw: Draw; headingRef?: React.Ref<HTMLHeadingElement> }) {
  const left = draw.teams.filter((team) => !draw.selected.includes(team));
  return (
    <section className="panel tournament-overview" aria-labelledby="qualification-heading">
      <h2 id="qualification-heading" ref={headingRef} tabIndex={-1}>Qualification draw</h2>
      <p>
        {draw.teams.length} tied teams drew for {places(draw.slots)} on{" "}
        <time dateTime={draw.drawn_at}>{new Date(draw.drawn_at).toLocaleString()}</time>. The draw is final.
      </p>
      <dl>
        <div><dt>Through</dt><dd>{draw.selected.join(", ")}</dd></div>
        <div><dt>Not through</dt><dd>{left.join(", ")}</dd></div>
      </dl>
    </section>
  );
}

const drawPath = (tournament: string) => `/tournaments/${encodeURIComponent(tournament)}/qualification-draw/`;

/** The recorded draw, for everybody who can see the tournament. Nothing is shown if there was none. */
export function QualificationResult({ tournamentId, revision }: { tournamentId: string; revision?: unknown }) {
  const { draw, error } = useDraw(drawPath(tournamentId), revision);
  if (error) return <p className="error" role="alert">{error}</p>;
  return draw ? <Result draw={draw} /> : null;
}

/** Staff record the tied teams and free places once, before the bracket is drawn. */
export function QualificationControls({ tournamentId, open }: { tournamentId: string; open: boolean }) {
  const path = drawPath(tournamentId);
  const [revision, setRevision] = useState(0);
  const { draw, error: loadError, setDraw } = useDraw(path, revision);
  const [teams, setTeams] = useState<[string, string][]>();
  const [chosen, setChosen] = useState<string[]>([]);
  const [slots, setSlots] = useState("1");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [made, setMade] = useState(false);
  const [error, setError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const needsTeams = open && draw === null;

  // The result replaces the form, so focus moves to it.
  useEffect(() => { if (made) heading.current?.focus(); }, [made]);

  useEffect(() => {
    if (!needsTeams) return;
    const controller = new AbortController();
    listAll<{ items: Entry[] }>(`/tournaments/${encodeURIComponent(tournamentId)}/roster/`, { signal: controller.signal })
      .then((response) => {
        if (controller.signal.aborted) return;
        setTeams([...new Map(response.items.filter((entry) => entry.status === "registered")
          .map((entry) => [entry.team_key, entry.team_name]))].sort(([a], [b]) => a.localeCompare(b)));
      })
      .catch((error: Error) => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [needsTeams, tournamentId, revision]);

  if (draw) return <Result draw={draw} headingRef={heading} />;
  const count = Number(slots);
  const usable = chosen.length >= 2 && Number.isInteger(count) && count >= 1 && count < chosen.length;
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!usable || !confirmed || busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await api<{ draw: Draw }>(path, {
        method: "POST", body: JSON.stringify({ teams: chosen, slots: count, confirm: true }),
      });
      setDraw(response.draw);
      setMade(true);
    } catch (error) {
      setError((error as Error).message);
      setConfirmed(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-labelledby="qualification-form-heading">
      <h2 id="qualification-form-heading">Qualification draw</h2>
      {loadError ? <p className="error" role="alert">{loadError}</p> :
        draw === undefined ? <p role="status">Loading the qualification draw…</p> :
        !open ? <p>No qualification draw was made. It is possible only during open registration, before the bracket.</p> :
        <>
          <p>
            Only for teams tied for the last places. Choose them and the free places; the system picks at random,
            once. Teams not picked are left out of the bracket, which is drawn automatically at the submission
            deadline.
          </p>
          {!teams ? (!error && <p role="status">Loading registered teams…</p>) :
            teams.length < 2 ? <p>At least two registered teams are needed.</p> : (
              <form onSubmit={submit}>
                <fieldset className="choice-list" disabled={busy}>
                  <legend>Tied teams</legend>
                  {teams.map(([key, name]) => (
                    <label className="review-confirm" key={key}>
                      <input type="checkbox" checked={chosen.includes(key)} onChange={(event) => {
                        setConfirmed(false);
                        setChosen((current) => event.target.checked
                          ? [...current, key].sort() : current.filter((team) => team !== key));
                      }} />
                      {name} ({key})
                    </label>
                  ))}
                </fieldset>
                <label>Free places
                  <input type="number" required min={1} max={Math.max(1, chosen.length - 1)} value={slots}
                    disabled={busy} onChange={(event) => { setConfirmed(false); setSlots(event.target.value); }} />
                </label>
                <label className="review-confirm">
                  <input type="checkbox" checked={confirmed} disabled={busy || !usable}
                    onChange={(event) => setConfirmed(event.target.checked)} />
                  {usable
                    ? `Confirm one final draw of ${places(count)} among ${chosen.length} teams`
                    : "Choose at least two tied teams and fewer places than teams"}
                </label>
                <button className="primary" disabled={busy || !usable || !confirmed}>
                  {busy ? "Drawing…" : "Run qualification draw"}
                </button>
              </form>
            )}
          {error && <p className="error" role="alert">{error}</p>}
        </>}
      {(loadError || error) &&
        <button className="text-button" onClick={() => { setError(""); setRevision((value) => value + 1); }}>
          Reload the qualification draw
        </button>}
    </section>
  );
}
