import { useAuth } from "../auth/AuthContext";
import PageHeader from "../components/PageHeader";
import { Badge } from "../components/ui/badge";
import { Card, CardContent } from "../components/ui/card";

function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("") || "?";
}

export default function AccountPage() {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <section className="mx-auto max-w-xl">
      <PageHeader title="Your account" />
      <Card>
        <CardContent className="grid gap-6 p-6">
          <div className="flex items-center gap-4">
            <div
              className="flex size-14 items-center justify-center rounded-full bg-primary/10 text-lg font-semibold text-primary"
              aria-hidden="true"
            >
              {initials(user.full_name)}
            </div>
            <Badge variant={user.role === "admin" ? "default" : "secondary"}>{user.role}</Badge>
          </div>
          <dl className="grid gap-4 text-sm sm:grid-cols-2">
            <div><dt className="text-muted-foreground">Name</dt><dd className="font-medium">{user.full_name}</dd></div>
            <div><dt className="text-muted-foreground">Email</dt><dd className="font-medium">{user.email}</dd></div>
          </dl>
        </CardContent>
      </Card>
    </section>
  );
}
