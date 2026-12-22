import { useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { ApiError } from "../api/client";
import ErrorMessage from "../components/ErrorMessage";
import { useAuth } from "../auth/AuthContext";

export default function SignupPage() {
  const { signup, status } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  if (status === "authenticated") return <Navigate to="/" replace />;

  const fields = error instanceof ApiError ? error.fieldErrors() : {};

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signup(email, password, fullName);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="narrow">
      <h1>Create your account</h1>
      <form onSubmit={onSubmit}>
        <div className="field">
          <label>Full name
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} required maxLength={120} />
          </label>
          {fields.full_name ? <small className="field-error">{fields.full_name}</small> : null}
        </div>
        <div className="field">
          <label>Email
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </label>
          {fields.email ? <small className="field-error">{fields.email}</small> : null}
        </div>
        <div className="field">
          <label>Password
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                   required minLength={8} autoComplete="new-password" />
          </label>
          {fields.password
            ? <small className="field-error">{fields.password}</small>
            : <small className="muted">At least 8 characters</small>}
        </div>
        <ErrorMessage error={error} />
        <button type="submit" disabled={busy}>{busy ? "Creating…" : "Sign up"}</button>
      </form>
      <p className="muted">Already registered? <Link to="/login">Log in</Link></p>
    </section>
  );
}
