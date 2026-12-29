import { outcomeName, percent } from "../lib/format";
import { priceOf, type TypedOdds } from "../lib/odds";
import type { MatchDetailOut, SelectionOut } from "../lib/types";

export interface BetSlipItem {
  match: MatchDetailOut;
  riskLevel: number;
  selection: SelectionOut;
}

export default function BetSlip({ items, typed }: { items: BetSlipItem[]; typed: TypedOdds }) {
  // One selection per match, so the outcomes are independent: odds and
  // probabilities multiply. page.tsx leaves out selections without any price.
  const legs = items.map((item) => ({ ...item, price: priceOf(item.selection, typed) }));
  const totalOdds = legs.reduce((acc, leg) => acc * (leg.price.odds ?? 1), 1);
  const probability = legs.reduce((acc, leg) => acc * leg.selection.probability, 1);
  const verified = legs.every((leg) => leg.selection.market_probability !== null);
  const missing = legs.filter((leg) => !leg.price.isEplay24).length;
  const suspicious = legs.some((leg) => leg.price.checkOdds);
  return (
    <aside className="betslip">
      <h2>Schedina automatica</h2>
      {legs.length === 0 && <p className="muted">Nessuna selezione disponibile.</p>}
      {legs.map((leg) => (
        <div className="betslip-item" key={leg.match.id}>
          <div className="match-name">
            {leg.match.home_team} – {leg.match.away_team}
          </div>
          <div className="muted">
            Risk {leg.riskLevel} · {leg.selection.market_label} · {outcomeName(leg.selection.outcome_label)}
          </div>
          <div>
            Quota: {leg.price.odds !== null ? leg.price.odds.toFixed(2) : "n/d"}{" "}
            <span className="muted">({leg.price.isEplay24 ? "ePlay24" : leg.selection.bookmaker_name})</span>
            {leg.price.checkOdds && <span className="odds-error"> controlla la quota</span>}
          </div>
        </div>
      ))}
      {legs.length > 0 && (
        <>
          <div className="betslip-total">
            <span>Quota totale</span>
            <span>{totalOdds.toFixed(2)}</span>
          </div>
          <div className="betslip-row">
            <span>Probabilità</span>
            <span>{probability < 0.001 ? "meno dello 0.1%" : percent(probability)}</span>
          </div>
          <div className="betslip-row">
            <span>Value</span>
            <span>{verified ? percent(probability * totalOdds - 1) : "non verificato"}</span>
          </div>
          {missing > 0 && (
            <p className="muted">
              {missing === 1 ? "Una quota non è" : `${missing} quote non sono`} di ePlay24: inseriscile per
              avere il totale vero.
            </p>
          )}
          {suspicious && <p className="odds-error">Almeno una quota è da controllare.</p>}
        </>
      )}
    </aside>
  );
}
