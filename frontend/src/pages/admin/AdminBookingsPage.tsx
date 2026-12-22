import { Ticket } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { useAdminBookings, useVenueMap } from "../../api/queries";
import AdminNav from "../../components/AdminNav";
import BookingsTable from "../../components/BookingsTable";
import EmptyState from "../../components/EmptyState";
import ErrorMessage from "../../components/ErrorMessage";
import PageHeader from "../../components/PageHeader";
import Pagination from "../../components/Pagination";
import { Label } from "../../components/ui/label";
import { Select } from "../../components/ui/select";
import { Skeleton } from "../../components/ui/skeleton";
import { parseStatus } from "../BookingsPage";

const PAGE_SIZE = 15;

export default function AdminBookingsPage() {
  const [params, setParams] = useSearchParams();
  const status = parseStatus(params.get("status"));
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);
  const list = useAdminBookings({ status, page, pageSize: PAGE_SIZE });
  const venues = useVenueMap();

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params);
    for (const [k, v] of Object.entries(next)) {
      if (v) merged.set(k, v);
      else merged.delete(k);
    }
    if (!("page" in next)) merged.delete("page");
    setParams(merged);
  }

  const data = list.data;
  return (
    <section>
      <PageHeader title="All bookings" description="Every booking across all users." />
      <AdminNav />
      <form className="mb-6 grid w-48 gap-2" onSubmit={(e) => e.preventDefault()}>
        <Label htmlFor="admin-status">Status</Label>
        <Select id="admin-status" value={status ?? ""} onChange={(e) => update({ status: e.target.value })}>
          <option value="">All</option>
          <option value="confirmed">Confirmed</option>
          <option value="cancelled">Cancelled</option>
        </Select>
      </form>
      <ErrorMessage error={list.error} />
      {list.isPending ? (
        <div aria-busy="true" aria-label="Loading bookings" className="space-y-2">
          {Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-14 w-full" />)}
        </div>
      ) : null}
      {data && data.items.length === 0 ? <EmptyState icon={Ticket} title="No bookings found." /> : null}
      {data && data.items.length > 0 ? <BookingsTable items={data.items} venues={venues} showUser /> : null}
      {data && data.total > 0 ? (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total}
                    onChange={(p) => update({ page: p === 1 ? "" : String(p) })} />
      ) : null}
    </section>
  );
}
