import React, { useEffect, useRef, useState } from "react";
import { api, setCsrfToken } from "./api";

type Secret = { secret: string; uri: string };
type Status = { applies: boolean; enabled: boolean; backup_codes_left: number };

/** Password, then the new secret, then one code from the app, then the backup codes. */
export function AuthenticatorSetup({ done }: { done: () => void }) {
  const [password, setPassword] = useState("");
  const [secret, setSecret] = useState<Secret>();
  const [code, setCode] = useState("");
  const [backup, setBackup] = useState<string[]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const step = useRef<HTMLHeadingElement>(null);

  useEffect(() => { if (secret) step.current?.focus(); }, [secret, backup]);

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (error) {
      setError((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (backup) return (
    <div>
      <h3 ref={step} tabIndex={-1}>Save your backup codes</h3>
      <p>Each code signs you in once if you lose your phone. They are shown only now.</p>
      <ul aria-label="Backup codes">{backup.map((value) => <li key={value}><code>{value}</code></li>)}</ul>
      <button className="primary" type="button" onClick={done}>I have saved these codes</button>
    </div>
  );

  return (
    <div>
      {error && <p className="error" role="alert">{error}</p>}
      {!secret ? (
        <form onSubmit={(event) => {
          event.preventDefault();
          void run(async () => {
            setSecret(await api<Secret>("/me/second-factor/", {
              method: "POST", body: JSON.stringify({ password }),
            }));
            setPassword("");
          });
        }}>
          <label>Your password
            <input type="password" required maxLength={256} autoComplete="current-password" value={password}
              onChange={(event) => setPassword(event.target.value)} />
          </label>
          <button className="primary" disabled={busy}>{busy ? "Checking…" : "Start set-up"}</button>
        </form>
      ) : (
        <form onSubmit={(event) => {
          event.preventDefault();
          void run(async () => {
            const result = await api<{ backup_codes: string[]; csrf: string }>("/me/second-factor/confirm/", {
              method: "POST", body: JSON.stringify({ code }),
            });
            setCsrfToken(result.csrf);
            setBackup(result.backup_codes);
          });
        }}>
          <h3 ref={step} tabIndex={-1}>Add this key to your authenticator app</h3>
          <p>In Google Authenticator or a similar app, choose “Enter a setup key” and type this key.</p>
          <output aria-label="Setup key"><code>{secret.secret.replace(/(.{4})/g, "$1 ").trim()}</code></output>
          <p><a href={secret.uri}>Open in an authenticator app on this device</a></p>
          <label>Six-digit code from the app
            <input required inputMode="numeric" autoComplete="one-time-code" maxLength={16} value={code}
              onChange={(event) => setCode(event.target.value)} />
          </label>
          <button className="primary" disabled={busy}>{busy ? "Checking…" : "Turn on"}</button>
        </form>
      )}
    </div>
  );
}

export function AuthenticatorPanel() {
  const [status, setStatus] = useState<Status>();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api<Status>("/me/second-factor/", { signal: controller.signal })
      .then(setStatus)
      .catch((error: Error) => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [revision]);

  if (status && !status.applies) return null;
  return (
    <section className="panel" aria-labelledby="authenticator-heading">
      <h2 id="authenticator-heading">Authenticator app</h2>
      {error && <p className="error" role="alert">{error}</p>}
      {!status ? !error && <p role="status">Checking your authenticator…</p> : (
        <>
          <p>{status.enabled
            ? `On. Signing in asks for a code. Backup codes left: ${status.backup_codes_left}.`
            : "Off. Signing in asks only for your password."}</p>
          {open ? <AuthenticatorSetup done={() => { setOpen(false); setRevision((value) => value + 1); }} /> : (
            <button className="text-button" type="button" onClick={() => setOpen(true)}>
              {status.enabled ? "Replace authenticator" : "Set up authenticator"}
            </button>
          )}
        </>
      )}
    </section>
  );
}
