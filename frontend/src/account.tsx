import React, { useEffect, useRef, useState } from "react";
import { api, ApiError, setCsrfToken } from "./api";
import { Mark } from "./mark";

type Registered = {
  tournament_id: string;
  registration_status: "pending_verification" | "active";
  verification_delivery?: "sent" | "failed" | "unavailable";
};

async function publicPost<T>(path: string, body: object) {
  const session = await api("/auth/session/");
  setCsrfToken(session.csrf);
  return api<T>(path, { method: "POST", body: JSON.stringify(body) });
}

function AccountShell({ children }: { children: React.ReactNode }) {
  return (
    <main className="login-shell" id="main-content">
      <a className="text-button back" href="/">Back to Battle It Out</a>
      <div className="login-card">
        <Mark />
        {children}
      </div>
    </main>
  );
}

/** The outcome replaces the form, so focus moves to its heading. */
function Outcome({ title, children }: { title: string; children: React.ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  return (
    <>
      <h1 ref={heading} tabIndex={-1}>{title}</h1>
      {children}
    </>
  );
}

export function Register() {
  const [tournament, setTournament] = useState(
      () => new URLSearchParams(location.search).get("tournament") ?? "",
    ),
    [email, setEmail] = useState(""),
    [code, setCode] = useState(""),
    [password, setPassword] = useState(""),
    [repeated, setRepeated] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [result, setResult] = useState<Registered | null>(null);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (password !== repeated) {
      setError("The passwords do not match. Enter the same password twice.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      setResult(await publicPost<Registered>("/auth/register/", {
        tournament_id: tournament.trim(),
        email: email.trim(),
        invitation_code: code.trim(),
        password,
      }));
      setPassword("");
      setRepeated("");
    } catch (error) {
      setError((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (result?.registration_status === "active") {
    return (
      <AccountShell>
        <Outcome title="You're in.">
          <p>Your place in {result.tournament_id} is confirmed. Sign in with your email.</p>
          <a className="primary" href="/login">Sign in</a>
        </Outcome>
      </AccountShell>
    );
  }
  if (result) {
    const sent = result.verification_delivery === "sent";
    return (
      <AccountShell>
        <Outcome title={sent ? "Check your email." : "One step left."}>
          <p>
            {sent
              ? `A verification link is on its way to ${email.trim()}.`
              : "Your place is claimed, but no verification email was sent. Ask your Organizer for your verification link."}
            {" "}Open the link and enter the password you just chose. It lasts 48 hours.
          </p>
          <p><a href="/resend-verification">Request a new verification link</a></p>
          <button className="text-button" onClick={() => setResult(null)}>Back to the form</button>
        </Outcome>
      </AccountShell>
    );
  }
  return (
    <AccountShell>
      <h1>Claim your place.</h1>
      <p>Use the tournament ID, official email and invitation code from your Organizer.</p>
      <form onSubmit={submit}>
        <label>
          Tournament ID
          <input required maxLength={128} autoCapitalize="none" spellCheck={false}
            value={tournament} onChange={(e) => setTournament(e.target.value)} />
        </label>
        <label>
          Official email
          <input type="email" required maxLength={150} autoComplete="email"
            value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>
          Invitation code
          <input required maxLength={64} autoComplete="off" autoCapitalize="characters" spellCheck={false}
            value={code} onChange={(e) => setCode(e.target.value)} />
        </label>
        <label>
          Password
          <input type="password" required minLength={8} maxLength={256} autoComplete="new-password"
            aria-describedby="password-hint" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <p id="password-hint" className="field-hint">
          At least 8 characters. Avoid common passwords, only numbers and your email address. If you already
          have an account, enter its password.
        </p>
        <label>
          Repeat password
          <input type="password" required maxLength={256} autoComplete="new-password"
            value={repeated} onChange={(e) => setRepeated(e.target.value)} />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Registering…" : "Register"}</button>
      </form>
      <p>Already registered? <a href="/login">Sign in</a></p>
    </AccountShell>
  );
}

export function VerifyEmail() {
  const [token] = useState(() => new URLSearchParams(location.hash.slice(1)).get("token") ?? ""),
    [password, setPassword] = useState(""),
    [failure, setFailure] = useState<{ status: number; code: string | null; message: string } | null>(null),
    [busy, setBusy] = useState(false),
    [verified, setVerified] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setFailure(null);
    try {
      await publicPost("/auth/verify-email/", { token, password });
      // The link has done its work; keep it out of the browser history.
      history.replaceState(null, "", "/verify-email");
      setVerified(true);
    } catch (error) {
      setFailure({
        status: error instanceof ApiError ? error.status : 0,
        code: error instanceof ApiError ? error.code : null,
        message: (error as Error).message,
      });
    } finally {
      setBusy(false);
    }
  };

  if (verified) {
    return (
      <AccountShell>
        <Outcome title="Email verified.">
          <p>Your registration is complete. Sign in with your official email.</p>
          <a className="primary" href="/login">Sign in</a>
        </Outcome>
      </AccountShell>
    );
  }
  if (!token) {
    return (
      <AccountShell>
        <h1>Open your link.</h1>
        <p>
          Open the full link from your verification email or your Organizer. You can also{" "}
          <a href="/resend-verification">request a new verification link</a>.
        </p>
      </AccountShell>
    );
  }
  return (
    <AccountShell>
      <h1>Verify your email.</h1>
      <p>Enter the password you chose at registration.</p>
      <form onSubmit={submit}>
        <label>
          Password
          <input type="password" required maxLength={256} autoComplete="current-password"
            value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {failure && <p className="error" role="alert">{failure.message}</p>}
        <button className="primary" disabled={busy}>{busy ? "Verifying…" : "Verify email"}</button>
      </form>
      {failure?.code === "VERIFICATION_EXPIRED" &&
        <p><a href="/resend-verification">Request a new verification link</a></p>}
      {failure?.status === 409 && <p><a href="/login">Sign in</a></p>}
    </AccountShell>
  );
}

export function ResetPassword() {
  const [token] = useState(() => new URLSearchParams(location.hash.slice(1)).get("token") ?? "");
  return <AccountShell>{token ? <ChoosePassword token={token} /> : <RequestAccountLink purpose="reset" />}</AccountShell>;
}

export function ResendVerification() {
  return <AccountShell><RequestAccountLink purpose="verify" /></AccountShell>;
}

const accountLink = {
  reset: {
    endpoint: "/auth/password-reset/",
    title: "Reset your password.",
    instructions: "Enter your official email. This also finishes a registration still waiting for verification. Organizer and Admin accounts are recovered by the operator.",
    submit: "Request a reset link",
    queued: "If a participant account uses that address, a reset link is on its way. It lasts one hour.",
    unavailable: "This site does not send email yet. Ask your Organizer for a password reset link.",
  },
  verify: {
    endpoint: "/auth/verify-email/resend/",
    title: "Get a new verification link.",
    instructions: "Enter the official email you used to claim your place. You’ll need the password you chose at registration when you open the link.",
    submit: "Request a verification link",
    queued: "If a registration is waiting for verification at that address, a link is on its way. It lasts 48 hours.",
    unavailable: "This site does not send email yet. Ask your Organizer for a verification link.",
  },
};

function RequestAccountLink({ purpose }: { purpose: keyof typeof accountLink }) {
  const form = accountLink[purpose];
  const [email, setEmail] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [delivery, setDelivery] = useState<"queued" | "unavailable" | null>(null);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await publicPost<{ delivery: "queued" | "unavailable" }>(
        form.endpoint, { email: email.trim() });
      setDelivery(result.delivery);
    } catch (error) {
      setError((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (delivery) {
    return (
      <Outcome title={delivery === "queued" ? "Check your email." : "Ask your Organizer."}>
        <p>{form[delivery]}</p>
        <a className="primary" href="/login">Back to sign in</a>
      </Outcome>
    );
  }
  return (
    <>
      <h1>{form.title}</h1>
      <p>{form.instructions}</p>
      <form onSubmit={submit}>
        <label>
          Official email
          <input type="email" required maxLength={150} autoComplete="email"
            value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Requesting…" : form.submit}</button>
      </form>
      <p><a href="/login">Back to sign in</a></p>
    </>
  );
}

function ChoosePassword({ token }: { token: string }) {
  const [password, setPassword] = useState(""),
    [repeated, setRepeated] = useState(""),
    [failure, setFailure] = useState<{ status: number; message: string } | null>(null),
    [busy, setBusy] = useState(false),
    [result, setResult] = useState<{ verified_email: boolean } | null>(null);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (password !== repeated) {
      setFailure({ status: 0, message: "The passwords do not match. Enter the same password twice." });
      return;
    }
    setBusy(true);
    setFailure(null);
    try {
      const reset = await publicPost<{ verified_email: boolean }>("/auth/password-reset/confirm/", { token, password });
      // The link has done its work; keep it out of the browser history.
      history.replaceState(null, "", "/reset-password");
      setResult(reset);
    } catch (error) {
      setFailure({
        status: error instanceof ApiError ? error.status : 0,
        message: (error as Error).message,
      });
    } finally {
      setBusy(false);
    }
  };

  if (result) {
    return (
      <Outcome title="Password changed.">
        <p>{result.verified_email
          ? "Your email is verified. Sign in with the new password to open your tournament dashboard."
          : "Every signed-in session of this account has ended. Sign in with the new password."}</p>
        <a className="primary" href="/login">Sign in</a>
      </Outcome>
    );
  }
  return (
    <>
      <h1>Choose a new password.</h1>
      <form onSubmit={submit}>
        <label>
          New password
          <input type="password" required minLength={8} maxLength={256} autoComplete="new-password"
            aria-describedby="password-hint" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <p id="password-hint" className="field-hint">
          At least 8 characters. Avoid common passwords, only numbers and your email address.
        </p>
        <label>
          Repeat password
          <input type="password" required maxLength={256} autoComplete="new-password"
            value={repeated} onChange={(e) => setRepeated(e.target.value)} />
        </label>
        {failure && <p className="error" role="alert">{failure.message}</p>}
        <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save new password"}</button>
      </form>
      {(failure?.status === 410 || failure?.message.startsWith("This reset link")) &&
        <p><a href="/reset-password">Request a new link</a></p>}
    </>
  );
}
