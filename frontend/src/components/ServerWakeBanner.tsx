import { useIsFetching } from "@tanstack/react-query";
import { Hourglass } from "lucide-react";
import { useEffect, useState } from "react";
import { Alert } from "./ui/alert";

/** Appears when requests stay in flight for a while, which on free hosting means the API is waking up. */
export default function ServerWakeBanner({ delayMs = 5000 }: { delayMs?: number }) {
  const fetching = useIsFetching() > 0;
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!fetching) {
      setSlow(false);
      return;
    }
    const timer = setTimeout(() => setSlow(true), delayMs);
    return () => clearTimeout(timer);
  }, [fetching, delayMs]);

  if (!slow) return null;
  return (
    <Alert role="status" variant="warning" className="mx-auto mt-4 max-w-6xl">
      <Hourglass className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <p>
        <strong>Waking up the demo server.</strong> It sleeps when idle, so the first request can take up to a minute.
      </p>
    </Alert>
  );
}
