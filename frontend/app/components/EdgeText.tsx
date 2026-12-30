import { plusPercent } from "../lib/format";
import { type Grade, hasAdvantage, priceOf, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

const CLASS: Record<Grade, string> = { GREEN: "edge-green", YELLOW: "edge-yellow", GREY: "edge-grey" };

// null = not known whether there was a market average: only for some slips saved in the past.
type Verified = boolean | null;

function Edge({ grade, text, verified }: { grade: Grade; text: string; verified: Verified }) {
  return (
    <span className="edge">
      <span className={CLASS[grade]}>{text}</span>
      {verified === false && <span className="muted"> · non verificato</span>}
      {verified === null && <span className="muted"> · media dei bookmaker: dato non disponibile</span>}
    </span>
  );
}

// "Vantaggio +5%", "Quasi giusta" or "Nessun vantaggio".
export default function EdgeText({
  value,
  grade,
  verified,
  checkOdds = false,
}: {
  value: number;
  grade: Grade;
  verified: Verified;
  checkOdds?: boolean;
}) {
  if (checkOdds) return <span className="edge odds-error">Controlla la quota</span>;
  const text = grade === "GREEN" ? `Vantaggio ${plusPercent(value)}` : grade === "YELLOW" ? "Quasi giusta" : "Nessun vantaggio";
  return <Edge grade={grade} text={text} verified={verified} />;
}

// On the best price. Nothing until there is one.
export function SelectionEdge({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  const price = priceOf(selection, typed);
  return price.site ? <EdgeText {...price} /> : null;
}

// The whole slip: "Vantaggio +6%" above zero, "Nessun vantaggio" otherwise, whatever its
// selections are. "Controlla la quota" is only for single prices.
export function SlipEdge({ value, verified }: { value: number; verified: Verified }) {
  const good = hasAdvantage(value);
  return (
    <Edge
      grade={good ? "GREEN" : "GREY"}
      text={good ? `Vantaggio ${plusPercent(value)}` : "Nessun vantaggio"}
      verified={verified}
    />
  );
}
