import { Badge } from "./ui/badge";

export default function StatusBadge({ status }: { status: string }) {
  const variant = status === "confirmed" ? "success" : status === "cancelled" ? "destructive" : "secondary";
  return <Badge variant={variant}>{status}</Badge>;
}
