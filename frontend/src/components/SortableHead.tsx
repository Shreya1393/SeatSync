import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { ReactNode } from "react";
import type { Direction } from "../lib/sort";
import { TableHead } from "./ui/table";

interface Props {
  label: ReactNode;
  active: boolean;
  dir: Direction;
  onSort: () => void;
}

/** Column header that is a real button, with aria-sort so screen readers announce the order. */
export default function SortableHead({ label, active, dir, onSort }: Props) {
  const Icon = !active ? ArrowUpDown : dir === "asc" ? ArrowUp : ArrowDown;
  return (
    <TableHead aria-sort={active ? (dir === "asc" ? "ascending" : "descending") : "none"}>
      <button type="button" onClick={onSort} className="inline-flex items-center gap-1 uppercase tracking-wide hover:text-foreground">
        <span>{label}</span>
        <Icon className="size-3.5" aria-hidden="true" />
      </button>
    </TableHead>
  );
}
