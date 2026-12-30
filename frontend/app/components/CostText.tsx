import { perHundred } from "../lib/format";
import { type Grade, oddsEntry, priceOf, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

export const GRADES: { grade: Grade; name: string; className: string }[] = [
  { grade: "GREEN", name: "Buona", className: "cost-green" },
  { grade: "YELLOW", name: "Quasi giusta", className: "cost-yellow" },
  { grade: "RED", name: "Cara", className: "cost-red" },
];

// "Buona: in media +4,20 € ogni 100 €".
export default function CostText({
  value,
  grade,
  verified,
  checkOdds = false,
}: {
  value: number;
  grade: Grade;
  verified: boolean;
  checkOdds?: boolean;
}) {
  if (checkOdds) {
    return (
      <span className="cost odds-error">
        Controlla la quota: in media {perHundred(value)} ogni 100 € è troppo bello per essere vero
      </span>
    );
  }
  const { name, className } = GRADES.find((g) => g.grade === grade)!;
  return (
    <span className="cost">
      <span className={className}>
        {name}: in media {perHundred(value)} ogni 100 €
      </span>
      {!verified && <span className="muted"> · non verificato</span>}
    </span>
  );
}

// Nothing until there is an ePlay24 price.
export function SelectionCost({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  if (oddsEntry(selection, typed).odds === null) return null;
  return <CostText {...priceOf(selection, typed)} />;
}
