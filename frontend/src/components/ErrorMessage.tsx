import { TriangleAlert } from "lucide-react";
import { ApiError } from "../api/client";
import { Alert } from "./ui/alert";

export default function ErrorMessage({ error }: { error: unknown }) {
  if (!error) return null;
  const api = error instanceof ApiError ? error : null;
  const message = api ? api.message : error instanceof Error ? error.message : "Something went wrong";
  return (
    <Alert role="alert" variant="destructive" className="my-3">
      <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <div className="flex flex-col gap-1">
        <strong className="font-medium">{message}</strong>
        {api?.status === 429 && api.retryAfter ? <span>Try again in {api.retryAfter}s.</span> : null}
        {api?.requestId ? <small className="opacity-80">Request ID: {api.requestId}</small> : null}
      </div>
    </Alert>
  );
}
