import { euros } from "../lib/format";
import { parseStake, type TypedOdds } from "../lib/odds";
import { allVerified, type SiteSlip, slipBySite, type SlipItem } from "../lib/slip";
import { SlipEdge } from "./EdgeText";

// One selection per match: the match is enough to tell which.
const matchesOf = (items: SlipItem[]) =>
  items.map(({ match }) => `${match.home_team} – ${match.away_team}`).join(", ");

function SiteRow({ slip, isBest, amount }: { slip: SiteSlip; isBest: boolean; amount: number | null }) {
  const { site, totals, prices, notThere, missing, toCheck } = slip;
  if (totals === null) {
    return (
      <li>
        <strong>{site.name}</strong>:{" "}
        <span className="muted">
          {missing.length === prices.length
            ? "nessuna quota inserita."
            : [
                notThere.length > 0 && `non ha la selezione di ${matchesOf(notThere)}.`,
                missing.length > 0 && `manca la quota di ${matchesOf(missing)}.`,
              ]
                .filter(Boolean)
                .join(" ")}
        </span>
      </li>
    );
  }
  const verified = allVerified(prices.flatMap((price) => price ?? []));
  return (
    <li className={isBest ? "site-best" : undefined}>
      <strong>{site.name}</strong>: incassi <strong>{amount === null ? "–" : euros(amount * totals.odds)}</strong>
      {isBest && <span className="badge">Il migliore</span>}
      <SlipEdge value={totals.value} verified={verified} />
      {toCheck && <div className="odds-error">Una quota è da controllare.</div>}
    </li>
  );
}

// The same slip on each site, with its own prices only. A site without all of them says what
// is missing and takes no part in the comparison.
export default function SiteComparison({
  items,
  typed,
  stake,
}: {
  items: SlipItem[];
  typed: TypedOdds;
  stake: string;
}) {
  if (items.length === 0 || typed.sites.length < 2) return null;
  const sites = slipBySite(items, typed);
  const compared = sites.filter(({ totals }) => totals !== null).length;
  return (
    <div className="site-comparison">
      <h3>La stessa schedina su ogni bookmaker</h3>
      <ul>
        {sites.map((slip, i) => (
          <SiteRow key={slip.site.id} slip={slip} isBest={i === 0 && compared > 1} amount={parseStake(stake)} />
        ))}
      </ul>
    </div>
  );
}
