import { Link, useSearchParams } from "react-router-dom";
import { useSlotSearch, useVenues } from "../api/queries";
import ErrorMessage from "../components/ErrorMessage";
import Pagination from "../components/Pagination";
import { formatMoney, formatSlotTime } from "../lib/format";

const PAGE_SIZE = 12;

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const venueId = params.get("venue_id") ?? "";
  const date = params.get("date") ?? "";
  const minCapacity = Number(params.get("min_capacity") ?? "1") || 1;
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);

  const venues = useVenues();
  const search = useSlotSearch({
    venueId: venueId || undefined,
    date: date || undefined,
    minCapacity,
    page,
    pageSize: PAGE_SIZE,
  });

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params);
    for (const [key, value] of Object.entries(next)) {
      if (value) merged.set(key, value);
      else merged.delete(key);
    }
    if (!("page" in next)) merged.delete("page"); // changing a filter resets paging
    setParams(merged);
  }

  const data = search.data;
  return (
    <section>
      <h1>Find a seat</h1>
      <form className="filters" onSubmit={(e) => e.preventDefault()}>
        <label>
          Venue
          <select value={venueId} onChange={(e) => update({ venue_id: e.target.value })}>
            <option value="">All venues</option>
            {venues.data?.items.map((v) => (
              <option key={v.id} value={v.id}>{v.name} ({v.city})</option>
            ))}
          </select>
        </label>
        <label>
          Date
          <input type="date" value={date} onChange={(e) => update({ date: e.target.value })} />
        </label>
        <label>
          Minimum seats
          <input
            type="number" min={1} max={1000} value={minCapacity}
            onChange={(e) => update({ min_capacity: e.target.value === "1" ? "" : e.target.value })}
          />
        </label>
      </form>

      <ErrorMessage error={search.error} />
      {search.isPending ? <p className="muted">Loading…</p> : null}
      {data && data.items.length === 0 ? <p className="muted">No slots match your filters.</p> : null}

      <div className="grid">
        {data?.items.map((slot) => (
          <article className="card" key={slot.slot_id}>
            <h3>{slot.venue.name}</h3>
            <p className="muted">{slot.room.name} · {slot.venue.city}</p>
            <p>{formatSlotTime(slot.start_time, slot.end_time, slot.venue.timezone)}</p>
            <p>
              <strong>{`${slot.seats_left} seat${slot.seats_left === 1 ? "" : "s"} left`}</strong>
              {` · ${formatMoney(slot.price_cents, slot.currency)}`}
            </p>
            <Link className="button" to={`/slots/${slot.slot_id}`}>View seats</Link>
          </article>
        ))}
      </div>

      {data && data.total > 0 ? (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total}
                    onChange={(p) => update({ page: p === 1 ? "" : String(p) })} />
      ) : null}
    </section>
  );
}
