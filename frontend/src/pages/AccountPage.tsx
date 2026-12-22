import { useAuth } from "../auth/AuthContext";

export default function AccountPage() {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <section className="narrow">
      <h1>Your account</h1>
      <dl>
        <dt>Name</dt><dd>{user.full_name}</dd>
        <dt>Email</dt><dd>{user.email}</dd>
        <dt>Role</dt><dd>{user.role}</dd>
      </dl>
    </section>
  );
}
