import { cn } from "../lib/utils";

export interface ChartSegment {
  name: string;
  value: number;
  className: string;
}

export interface ChartColumn {
  key: string;
  label: string;
  segments: ChartSegment[];
}

interface Props {
  title: string;
  columns: ChartColumn[];
  formatValue: (value: number) => string;
  /** Fixed scale (for example 1 for rates); defaults to the tallest column. */
  maxValue?: number;
  height?: number;
}

/** Dependency-free stacked column chart. Decorative to assistive tech: the table beside it has the data. */
export default function ColumnChart({ title, columns, formatValue, maxValue, height = 180 }: Props) {
  const totals = columns.map((c) => c.segments.reduce((sum, s) => sum + Math.max(0, s.value), 0));
  const tallest = Math.max(0, ...totals);
  const scale = (maxValue ?? tallest) > 0 ? (maxValue ?? tallest) : 1;
  const legend = columns[0]?.segments ?? [];
  const showValues = columns.length <= 12;
  const pct = (value: number) => Math.round(Math.min(100, (value / scale) * 100) * 100) / 100;

  return (
    <figure className="mb-4 rounded-xl border bg-card p-4">
      <figcaption className="mb-3 flex flex-wrap items-center justify-between gap-2 text-sm font-medium">
        <span>{title}</span>
        {legend.length > 1 ? (
          <span className="flex gap-3 text-xs font-normal text-muted-foreground">
            {legend.map((s) => (
              <span key={s.name} className="flex items-center gap-1">
                <span className={cn("inline-block size-2.5 rounded-sm", s.className)} aria-hidden="true" />
                {s.name}
              </span>
            ))}
          </span>
        ) : null}
      </figcaption>

      <div
        role="img"
        aria-label={`${title}: ${columns.length} ${columns.length === 1 ? "bar" : "bars"}, highest ${formatValue(tallest)}`}
        className="overflow-x-auto pb-1"
      >
        <div className="flex gap-2 pt-5" style={{ height: height + 20 }}>
          {columns.map((c, i) => {
            const barHeight = pct(totals[i]);
            const description = c.segments.map((s) => `${s.name} ${formatValue(s.value)}`).join(", ");
            return (
              <div key={c.key} className="relative h-full min-w-12 flex-1" title={`${c.label}: ${description}`}>
                {showValues ? (
                  <span
                    className="absolute inset-x-0 text-center text-xs text-muted-foreground"
                    style={{ bottom: `calc(${barHeight}% + 2px)` }}
                  >
                    {formatValue(totals[i])}
                  </span>
                ) : null}
                <div
                  data-bar={c.key}
                  className="absolute inset-x-1 bottom-0 flex flex-col-reverse overflow-hidden rounded-t-md"
                  style={{ height: `${barHeight}%` }}
                >
                  {c.segments.map((s) => (
                    <div
                      key={s.name}
                      className={s.className}
                      style={{ height: totals[i] > 0 ? `${(Math.max(0, s.value) / totals[i]) * 100}%` : "0%" }}
                    />
                  ))}
                </div>
              </div>
            );
          })}
        </div>
        <div className="mt-1 flex gap-2">
          {columns.map((c) => (
            <span key={c.key} className="min-w-12 flex-1 truncate text-center text-xs text-muted-foreground" title={c.label}>
              {c.label}
            </span>
          ))}
        </div>
      </div>
    </figure>
  );
}
