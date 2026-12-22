import { Compass } from "lucide-react";
import { Link } from "react-router-dom";
import { buttonVariants } from "../components/ui/button";

export default function NotFoundPage() {
  return (
    <section className="mx-auto flex max-w-md flex-col items-center gap-4 pt-10 text-center">
      <div className="rounded-full bg-muted p-4">
        <Compass className="size-8 text-muted-foreground" aria-hidden="true" />
      </div>
      <h1 className="text-2xl font-bold tracking-tight">Page not found</h1>
      <p className="text-muted-foreground">The page you are looking for does not exist or has moved.</p>
      <Link className={buttonVariants()} to="/">Back to search</Link>
    </section>
  );
}
