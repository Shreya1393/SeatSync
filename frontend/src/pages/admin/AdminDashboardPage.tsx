import { Download, IndianRupee, Minus, Ticket, TrendingDown, TrendingUp, Users } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import {
  useAdminCancellations, useAdminOccupancy, useAdminRevenue, useAdminSummary, useVenues,
} from "../../api/queries";
import type { AdminFilters, GroupBy, OccupancyRow, RevenueRow } from "../../api/types";
import AdminNav from "../../components/AdminNav";
import ColumnChart from "../../components/ColumnChart";
import EmptyState from "../../components/EmptyState";
import ErrorMessage from "../../components/ErrorMessage";
import PageHeader from "../../components/PageHeader";
import Pagination from "../../components/Pagination";
import SortableHead from "../../components/SortableHead";
import { Button } from "../../components/ui/button";
import { Card, CardContent } from "../../components/ui/card";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { Select } from "../../components/ui/select";
import { Skeleton } from "../../components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "../../components/ui/table";
import { centsToDecimal, downloadCsv } from "../../lib/csv";
import { shortDayLabel } from "../../lib/dates";
import { formatDateTime, formatMoney, formatPercent, shortId } from "../../lib/format";
import { describeDelta, PRESETS, presetRange, previousPeriod, type Delta } from "../../lib/period";
import { nextSort, sortRows, type SortState } from "../../lib/sort";
import { cn } from "../../lib/utils";

const CURRENCY = "INR";
const PAGE_SIZE = 10;

type OccKey = "label" | "slots" | "booked" | "rate";
type RevKey = "label" | "bookings" | "gross" | "refunded" | "net";

const occAccessors: Record<OccKey, (r: OccupancyRow) => string | number> = {
  label: (r) => r.label, slots: (r) => r.slots, booked: (r) => r.seats_booked, rate: (r) => r.occupancy_rate,
};
const revAccessors: Record<RevKey, (r: RevenueRow) => string | number> = {
  label: (r) => r.label, bookings: (r) => r.bookings, gross: (r) => r.gross_cents,
  refunded: (r) => r.refunded_cents, net: (r) => r.net_cents,
};

function DeltaLine({ delta }: { delta: Delta | null }) {
  if (!delta) return null;
  const Icon = delta.tone === "up" ? TrendingUp : delta.tone === "down" ? TrendingDown : Minus;
  return (
    <p
      className={cn(
        "mt-2 flex items-center gap-1 text-xs font-medium",
        delta.tone === "up" && "text-success",
        delta.tone === "down" && "text-destructive",
        delta.tone === "flat" && "text-muted-foreground",
      )}
    >
      <Icon className="size-3.5" aria-hidden="true" />
      {delta.text}
    </p>
  );
}

function Kpi({ title, icon, value, detail, delta }: {
  title: string; icon: ReactNode; value: string; detail: string; delta: Delta | null;
}) {
  return (
    <Card>
      <CardContent className="p-5">
        <div className="flex items-center justify-between text-muted-foreground">
          <h3 className="text-sm font-medium">{title}</h3>
          {icon}
        </div>
        <p className="mt-2 text-3xl font-bold tracking-tight">{value}</p>
        <p className="mt-1 text-sm text-muted-foreground">{detail}</p>
        <DeltaLine delta={delta} />
      </CardContent>
    </Card>
  );
}

function SectionHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-3 mt-8 flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </div>
  );
}

export default function AdminDashboardPage() {
  const [params, setParams] = useSearchParams();
  const dateFrom = params.get("date_from") ?? "";
  const dateTo = params.get("date_to") ?? "";
  const venueId = params.get("venue_id") ?? "";
  const groupBy: GroupBy = params.get("group_by") === "day" ? "day" : "venue";
  const cPage = Math.max(1, Number(params.get("c_page") ?? "1") || 1);

  const filters: AdminFilters = {
    dateFrom: dateFrom || undefined, dateTo: dateTo || undefined, venueId: venueId || undefined,
  };
  const venues = useVenues();
  const summary = useAdminSummary(filters);
  const occupancy = useAdminOccupancy(filters, groupBy);
  const revenue = useAdminRevenue(filters, groupBy);
  const cancellations = useAdminCancellations(filters, cPage, PAGE_SIZE);

  const s = summary.data;
  const previous = s ? previousPeriod(s.window.date_from, s.window.date_to) : null;
  const previousSummary = useAdminSummary(
    { dateFrom: previous?.from, dateTo: previous?.to, venueId: filters.venueId },
    Boolean(previous),
  );
  const p = previousSummary.data;

  const [occSort, setOccSort] = useState<SortState<OccKey> | null>(null);
  const [revSort, setRevSort] = useState<SortState<RevKey> | null>(null);
  const occRows = useMemo(() => sortRows(occupancy.data ?? [], occSort, occAccessors), [occupancy.data, occSort]);
  const revRows = useMemo(() => sortRows(revenue.data ?? [], revSort, revAccessors), [revenue.data, revSort]);

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params);
    for (const [k, v] of Object.entries(next)) {
      if (v) merged.set(k, v);
      else merged.delete(k);
    }
    if (!("c_page" in next)) merged.delete("c_page");
    setParams(merged);
  }

  const c = cancellations.data;
  const error = summary.error ?? occupancy.error ?? revenue.error ?? cancellations.error;
  const dimension = groupBy === "day" ? "Day" : "Venue";
  const chartLabel = (label: string) => (groupBy === "day" ? shortDayLabel(label) : label);

  function exportOccupancy() {
    downloadCsv(`occupancy-by-${groupBy}.csv`, [
      [dimension, "Slots", "Seats booked", "Capacity", "Occupancy %"],
      ...occRows.map((r) => [r.label, r.slots, r.seats_booked, r.capacity, (r.occupancy_rate * 100).toFixed(1)]),
    ]);
  }

  function exportRevenue() {
    downloadCsv(`revenue-by-${groupBy}.csv`, [
      [dimension, "Bookings", `Gross (${CURRENCY})`, `Refunded (${CURRENCY})`, `Net (${CURRENCY})`],
      ...revRows.map((r) => [r.label, r.bookings, centsToDecimal(r.gross_cents), centsToDecimal(r.refunded_cents), centsToDecimal(r.net_cents)]),
    ]);
  }

  function exportCancellations() {
    if (!c) return;
    downloadCsv(`cancellations-page-${cPage}.csv`, [
      ["Booking", "User", "Slot start", "Seats", `Paid (${CURRENCY})`, `Refunded (${CURRENCY})`, "Cancelled at", "Cancelled by"],
      ...c.items.map((i) => [
        i.booking_id, i.user_id, i.slot_start, i.quantity, centsToDecimal(i.amount_cents),
        centsToDecimal(i.refunded_cents), i.cancelled_at, i.cancelled_by_role ?? "",
      ]),
    ]);
  }

  return (
    <section>
      <PageHeader title="Admin dashboard" description="Occupancy, revenue and cancellations for the selected period." />
      <AdminNav />

      <form
        className="mb-3 grid gap-4 rounded-xl border bg-card p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4"
        onSubmit={(e) => e.preventDefault()}
      >
        <div className="grid gap-2">
          <Label htmlFor="admin-from">From</Label>
          <Input id="admin-from" type="date" value={dateFrom} onChange={(e) => update({ date_from: e.target.value })} />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="admin-to">To</Label>
          <Input id="admin-to" type="date" value={dateTo} onChange={(e) => update({ date_to: e.target.value })} />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="admin-venue">Venue</Label>
          <Select id="admin-venue" value={venueId} onChange={(e) => update({ venue_id: e.target.value })}>
            <option value="">All venues</option>
            {venues.data?.items.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
          </Select>
        </div>
        <div className="grid gap-2">
          <Label htmlFor="admin-group">Group by</Label>
          <Select id="admin-group" value={groupBy} onChange={(e) => update({ group_by: e.target.value === "day" ? "day" : "" })}>
            <option value="venue">Venue</option>
            <option value="day">Day</option>
          </Select>
        </div>
      </form>

      <div role="group" aria-label="Date presets" className="mb-6 flex flex-wrap gap-2">
        {PRESETS.map((preset) => {
          const range = presetRange(preset.id);
          const active = dateFrom === range.from && dateTo === range.to;
          return (
            <Button
              key={preset.id}
              type="button"
              size="sm"
              variant={active ? "default" : "outline"}
              aria-pressed={active}
              onClick={() => update({ date_from: range.from, date_to: range.to })}
            >
              {preset.label}
            </Button>
          );
        })}
        <Button
          type="button" size="sm" variant="ghost" disabled={!dateFrom && !dateTo}
          onClick={() => update({ date_from: "", date_to: "" })}
        >
          Reset dates
        </Button>
      </div>

      <ErrorMessage error={error} />
      {summary.isPending ? (
        <div aria-busy="true" aria-label="Loading summary" className="grid gap-4 sm:grid-cols-3">
          {Array.from({ length: 3 }, (_, i) => <Skeleton key={i} className="h-36 w-full" />)}
        </div>
      ) : null}

      {s ? (
        <>
          <p className="mb-3 text-sm text-muted-foreground">{`Showing ${s.window.date_from} to ${s.window.date_to}`}</p>
          <div className="grid gap-4 sm:grid-cols-3">
            <Kpi
              title="Occupancy" icon={<Users className="size-4" aria-hidden="true" />}
              value={formatPercent(s.occupancy.occupancy_rate)}
              detail={`${s.occupancy.seats_booked} of ${s.occupancy.capacity} seats · ${s.occupancy.slots} slots`}
              delta={p ? describeDelta("points", s.occupancy.occupancy_rate * 100, p.occupancy.occupancy_rate * 100) : null}
            />
            <Kpi
              title="Bookings" icon={<Ticket className="size-4" aria-hidden="true" />}
              value={String(s.bookings.confirmed)}
              detail={`${s.bookings.cancelled} cancelled · ${formatPercent(s.bookings.cancellation_rate)} rate`}
              delta={p ? describeDelta("percent", s.bookings.confirmed, p.bookings.confirmed) : null}
            />
            <Kpi
              title="Net revenue" icon={<IndianRupee className="size-4" aria-hidden="true" />}
              value={formatMoney(s.revenue.net_cents, CURRENCY)}
              detail={`${formatMoney(s.revenue.gross_cents, CURRENCY)} gross · ${formatMoney(s.revenue.refunded_cents, CURRENCY)} refunded`}
              delta={p ? describeDelta("percent", s.revenue.net_cents, p.revenue.net_cents) : null}
            />
          </div>
        </>
      ) : null}

      <SectionHeader title="Occupancy">
        {occRows.length > 0 ? (
          <Button type="button" variant="outline" size="sm" onClick={exportOccupancy}>
            <Download aria-hidden="true" />
            Export occupancy CSV
          </Button>
        ) : null}
      </SectionHeader>
      {occupancy.data && occupancy.data.length === 0 ? <EmptyState title="No data in this range." /> : null}
      {occRows.length > 0 ? (
        <>
          <ColumnChart
            title={`Occupancy by ${dimension.toLowerCase()}`}
            maxValue={1}
            formatValue={formatPercent}
            columns={occRows.map((r) => ({
              key: r.key, label: chartLabel(r.label),
              segments: [{ name: "Occupancy", value: r.occupancy_rate, className: "bg-primary" }],
            }))}
          />
          <Table>
            <TableHeader>
              <TableRow>
                <SortableHead label={dimension} active={occSort?.key === "label"} dir={occSort?.dir ?? "asc"} onSort={() => setOccSort((cur) => nextSort(cur, "label"))} />
                <SortableHead label="Slots" active={occSort?.key === "slots"} dir={occSort?.dir ?? "asc"} onSort={() => setOccSort((cur) => nextSort(cur, "slots"))} />
                <SortableHead label="Seats booked" active={occSort?.key === "booked"} dir={occSort?.dir ?? "asc"} onSort={() => setOccSort((cur) => nextSort(cur, "booked"))} />
                <SortableHead label="Occupancy" active={occSort?.key === "rate"} dir={occSort?.dir ?? "asc"} onSort={() => setOccSort((cur) => nextSort(cur, "rate"))} />
              </TableRow>
            </TableHeader>
            <TableBody>
              {occRows.map((r) => (
                <TableRow key={r.key}>
                  <TableCell>{r.label}</TableCell><TableCell>{r.slots}</TableCell>
                  <TableCell>{`${r.seats_booked} / ${r.capacity}`}</TableCell><TableCell>{formatPercent(r.occupancy_rate)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      ) : null}

      <SectionHeader title="Revenue">
        {revRows.length > 0 ? (
          <Button type="button" variant="outline" size="sm" onClick={exportRevenue}>
            <Download aria-hidden="true" />
            Export revenue CSV
          </Button>
        ) : null}
      </SectionHeader>
      {revenue.data && revenue.data.length === 0 ? <EmptyState title="No data in this range." /> : null}
      {revRows.length > 0 ? (
        <>
          <ColumnChart
            title={`Revenue by ${dimension.toLowerCase()}`}
            formatValue={(cents) => formatMoney(cents, CURRENCY)}
            columns={revRows.map((r) => ({
              key: r.key, label: chartLabel(r.label),
              segments: [
                { name: "Net", value: r.net_cents, className: "bg-primary" },
                { name: "Refunded", value: r.refunded_cents, className: "bg-destructive/50" },
              ],
            }))}
          />
          <Table>
            <TableHeader>
              <TableRow>
                <SortableHead label={dimension} active={revSort?.key === "label"} dir={revSort?.dir ?? "asc"} onSort={() => setRevSort((cur) => nextSort(cur, "label"))} />
                <SortableHead label="Bookings" active={revSort?.key === "bookings"} dir={revSort?.dir ?? "asc"} onSort={() => setRevSort((cur) => nextSort(cur, "bookings"))} />
                <SortableHead label="Gross" active={revSort?.key === "gross"} dir={revSort?.dir ?? "asc"} onSort={() => setRevSort((cur) => nextSort(cur, "gross"))} />
                <SortableHead label="Refunded" active={revSort?.key === "refunded"} dir={revSort?.dir ?? "asc"} onSort={() => setRevSort((cur) => nextSort(cur, "refunded"))} />
                <SortableHead label="Net" active={revSort?.key === "net"} dir={revSort?.dir ?? "asc"} onSort={() => setRevSort((cur) => nextSort(cur, "net"))} />
              </TableRow>
            </TableHeader>
            <TableBody>
              {revRows.map((r) => (
                <TableRow key={r.key}>
                  <TableCell>{r.label}</TableCell><TableCell>{r.bookings}</TableCell>
                  <TableCell>{formatMoney(r.gross_cents, CURRENCY)}</TableCell>
                  <TableCell>{formatMoney(r.refunded_cents, CURRENCY)}</TableCell>
                  <TableCell className="font-medium">{formatMoney(r.net_cents, CURRENCY)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      ) : null}

      <SectionHeader title="Cancellations">
        {c && c.items.length > 0 ? (
          <Button type="button" variant="outline" size="sm" onClick={exportCancellations}>
            <Download aria-hidden="true" />
            Export this page as CSV
          </Button>
        ) : null}
      </SectionHeader>
      {c ? (
        <>
          <p className="mb-3 text-sm text-muted-foreground">
            {`Total ${c.total} · Refunded ${formatMoney(c.refunded_cents, CURRENCY)} · By users ${c.cancelled_by_user} · By admins ${c.cancelled_by_admin}`}
          </p>
          {c.items.length > 0 ? (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Booking</TableHead><TableHead>Slot start</TableHead><TableHead>Seats</TableHead>
                  <TableHead>Paid</TableHead><TableHead>Refunded</TableHead><TableHead>Cancelled</TableHead><TableHead>By</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {c.items.map((i) => (
                  <TableRow key={i.booking_id}>
                    <TableCell className="font-mono text-xs">{shortId(i.booking_id)}</TableCell>
                    <TableCell>{formatDateTime(i.slot_start)}</TableCell>
                    <TableCell>{i.quantity}</TableCell>
                    <TableCell>{formatMoney(i.amount_cents, CURRENCY)}</TableCell>
                    <TableCell>{formatMoney(i.refunded_cents, CURRENCY)}</TableCell>
                    <TableCell>{formatDateTime(i.cancelled_at)}</TableCell>
                    <TableCell>{i.cancelled_by_role ?? "-"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : <EmptyState title="No cancellations in this range." />}
          {c.total > 0 ? (
            <Pagination page={cPage} pageSize={PAGE_SIZE} total={c.total}
                        onChange={(pg) => update({ c_page: pg === 1 ? "" : String(pg) })} />
          ) : null}
        </>
      ) : null}
    </section>
  );
}
