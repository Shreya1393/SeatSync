import { ApiError } from "../api/client";

export default function ErrorMessage({ error }: { error: unknown }) {
  if (!error) return null;
  const api = error instanceof ApiError ? error : null;
  const message = api ? api.message : error instanceof Error ? error.message : "Something went wrong";
  return (
    <div role="alert" className="error">
      <strong>{message}</strong>
      {api?.status === 429 && api.retryAfter ? <span> Try again in {api.retryAfter}s.</span> : null}
      {api?.requestId ? <small>Request ID: {api.requestId}</small> : null}
    </div>
  );
}
