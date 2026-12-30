import { advantage } from "../lib/format";
import { type Grade, priceOf, type TypedOdds } from "../lib/odds";
import { type LegPrice, slipVerdict } from "../lib/slip";
import type { SelectionOut } from "../lib/types";

const CLASS: Record<Grade, string> = { GREEN: "edge-green", YELLOW: "edge-yellow", GREY: "edge-grey" };

function Edge({ grade, text, verified }: { grade: Grade; text: string; verified: boolean }) {
  return (
    <span className="edge">
      <span className={CLASS[grade]}>{text}</span>
      {!verified && <span className="muted"> · non verificato</span>}
    </span>
  );
}

const CHECK_ODDS = <span className="edge odds-error">Controlla la quota</span>;

// "Vantaggio +5%", "Quasi giusta" or "Nessun vantaggio".
export default function EdgeText({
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
  if (checkOdds) return CHECK_ODDS;
  const text = grade === "GREEN" ? advantage(value) : grade === "YELLOW" ? "Quasi giusta" : "Nessun vantaggio";
  return <Edge grade={grade} text={text} verified={verified} />;
}

// Nothing until there is an ePlay24 price.
export function SelectionEdge({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  const price = priceOf(selection, typed);
  return price.typed ? <EdgeText {...price} /> : null;
}

// Nothing when some ePlay24 prices are missing: it cannot be said.
export function SlipEdge({ legs, value }: { legs: (LegPrice & { verified: boolean })[]; value: number }) {
  const verified = legs.every((leg) => leg.verified);
  switch (slipVerdict(legs)) {
    case "CHECK_ODDS":
      return CHECK_ODDS;
    case "NONE":
      return <Edge grade="GREY" text="Nessun vantaggio" verified={verified} />;
    case "ADVANTAGE":
      return <Edge grade="GREEN" text={advantage(value)} verified={verified} />;
    case "UNKNOWN":
      return null;
  }
}
