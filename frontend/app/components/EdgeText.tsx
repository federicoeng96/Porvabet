import { plusPercent } from "../lib/format";
import { type Grade, hasAdvantage, type Price } from "../lib/odds";

const CLASS: Record<Grade, string> = {
  GREEN: "edge-green",
  YELLOW: "edge-yellow",
  GREY: "edge-grey",
  MODEL: "edge-grey",
};

// null = not known what it was checked against: only for some slips saved in the past.
type Verified = boolean | null;

function Edge({ grade, text, verified }: { grade: Grade; text: string; verified: Verified }) {
  return (
    <span className="edge">
      <span className={CLASS[grade]}>{text}</span>
      {verified === false && grade !== "MODEL" && <span className="muted"> · non verificato</span>}
      {verified === null && <span className="muted"> · confronto con il mercato: dato non disponibile</span>}
    </span>
  );
}

// "Vantaggio +5%", "Quasi giusta" or "Nessun vantaggio". An advantage that only our model
// sees is never green, and has no number.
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
  const text = {
    GREEN: `Vantaggio ${plusPercent(value)}`,
    YELLOW: "Quasi giusta",
    GREY: "Nessun vantaggio",
    MODEL: "Solo secondo il modello, da confrontare con altri siti",
  }[grade];
  return <Edge grade={grade} text={text} verified={verified} />;
}

// Nothing until there is a price typed in.
export function PriceEdge({ price }: { price: Price }) {
  return price.site ? <EdgeText {...price} /> : null;
}

// The whole slip: "Vantaggio +6%" above zero, "Nessun vantaggio" otherwise, whatever its
// selections are. Green only if every selection was judged on the market. "Controlla la
// quota" is only for single prices.
export function SlipEdge({ value, verified }: { value: number; verified: Verified }) {
  if (!hasAdvantage(value)) return <Edge grade="GREY" text="Nessun vantaggio" verified={verified} />;
  const text = `Vantaggio ${plusPercent(value)}`;
  if (verified === false) {
    return <Edge grade="MODEL" text={`${text} solo secondo il modello, da confrontare con altri siti`} verified={false} />;
  }
  return <Edge grade={verified ? "GREEN" : "GREY"} text={text} verified={verified} />;
}
