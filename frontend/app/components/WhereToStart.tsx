import Link from "next/link";
import { PRICE_FAMILIES } from "../lib/choices";
import { decimal } from "../lib/format";
import { startingSite, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

// "Parti da Sisal: di solito qui paga circa 1,12 (Betsson 1,10 · ePlay24 1,04)". Gone as soon
// as there is a price.
export default function WhereToStart({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  const start = startingSite(selection, typed);
  if (!start) return null;
  const [first, ...others] = start.usual;
  const kind = PRICE_FAMILIES.find(({ family }) => family === selection.price_family)?.name.toLowerCase();
  return (
    <span className="where-to-start">
      Parti da <strong>{first.site.name}</strong>:{" "}
      {start.fromAll
        ? `in generale paga di più (pochi dati su ${kind}).`
        : `di solito qui paga circa ${decimal(first.odds)}${
            others.length > 0 ? ` (${others.map(({ site, odds }) => `${site.name} ${decimal(odds)}`).join(" · ")})` : ""
          }.`}
    </span>
  );
}

// Above the table, while the prices are too few to suggest anything.
export function TooFewPrices({ typed }: { typed: TypedOdds }) {
  const { comparison, sites } = typed;
  if (!comparison || sites.length < 2 || comparison.families.some(({ best }) => best.length > 0)) return null;
  return (
    <p className="muted">
      Da quale bookmaker partire? Ancora pochi dati: servono almeno {comparison.min_prices} quote per due bookmaker.{" "}
      <Link className="link-back" href="/confronto">
        A che punto siamo
      </Link>
    </p>
  );
}
