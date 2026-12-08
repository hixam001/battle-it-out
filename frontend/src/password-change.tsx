import React, { useEffect, useRef, useState } from "react";
import { api, setCsrfToken } from "./api";

const EMPTY = { current: "", next: "", repeat: "" };

export function PasswordChange() {
  const [values, setValues] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => { if (message) heading.current?.focus(); }, [message]);

  const field = (name: keyof typeof EMPTY) => ({
    type: "password", required: true, maxLength: 256, value: values[name],
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => setValues({ ...values, [name]: event.target.value }),
  });

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setMessage("");
    if (values.next !== values.repeat) {
      setError("The new passwords do not match. Enter the same password twice.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await api<{ csrf: string }>("/me/password/", {
        method: "POST", body: JSON.stringify({ current_password: values.current, new_password: values.next }),
      });
      setCsrfToken(result.csrf);
      setValues(EMPTY);
      setMessage("Password changed. Other signed-in sessions of this account have ended.");
    } catch (error) {
      setError((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-labelledby="password-heading">
      <h2 id="password-heading" ref={heading} tabIndex={-1}>Change password</h2>
      {message && <p className="success" role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <form onSubmit={submit}>
        <label>Current password
          <input {...field("current")} autoComplete="current-password" />
        </label>
        <label>New password
          <input {...field("next")} minLength={8} autoComplete="new-password" aria-describedby="new-password-hint" />
        </label>
        <p id="new-password-hint" className="field-hint">
          At least 8 characters. Avoid common passwords, only numbers and your email address.
        </p>
        <label>Repeat new password
          <input {...field("repeat")} minLength={8} autoComplete="new-password" />
        </label>
        <button className="primary" disabled={busy}>{busy ? "Saving…" : "Change password"}</button>
      </form>
    </section>
  );
}
