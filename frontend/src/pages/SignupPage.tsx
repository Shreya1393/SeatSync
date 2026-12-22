import { useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { toast } from "sonner";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import ErrorMessage from "../components/ErrorMessage";
import { Button } from "../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader } from "../components/ui/card";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";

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
      toast.success("Account created", { description: "You are signed in." });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-md pt-6">
      <Card>
        <CardHeader className="pb-4">
          <h1 className="text-2xl font-bold tracking-tight">Create your account</h1>
          <CardDescription>It takes a few seconds, and there is nothing to pay.</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="grid gap-4" onSubmit={onSubmit}>
            <div className="grid gap-2">
              <Label htmlFor="signup-name">Full name</Label>
              <Input id="signup-name" value={fullName} onChange={(e) => setFullName(e.target.value)} required maxLength={120} />
              {fields.full_name ? <small className="text-destructive">{fields.full_name}</small> : null}
            </div>
            <div className="grid gap-2">
              <Label htmlFor="signup-email">Email</Label>
              <Input id="signup-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
              {fields.email ? <small className="text-destructive">{fields.email}</small> : null}
            </div>
            <div className="grid gap-2">
              <Label htmlFor="signup-password">Password</Label>
              <Input id="signup-password" type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                     required minLength={8} autoComplete="new-password" />
              {fields.password
                ? <small className="text-destructive">{fields.password}</small>
                : <small className="text-muted-foreground">At least 8 characters</small>}
            </div>
            <ErrorMessage error={error} />
            <Button type="submit" size="lg" disabled={busy}>{busy ? "Creating…" : "Sign up"}</Button>
          </form>
          <p className="mt-4 text-center text-sm text-muted-foreground">
            Already registered? <Link className="font-medium text-primary hover:underline" to="/login">Log in</Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
