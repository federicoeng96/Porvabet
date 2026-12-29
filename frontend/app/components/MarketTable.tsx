import { outcomeName, percent } from "../lib/format";
import type { ChangeOdds, TypedOdds } from "../lib/odds";
import type { MarketOut } from "../lib/types";
import OddsField from "./OddsField";
import ValueCell from "./ValueCell";

// Every market of one family: one row per market, one cell per outcome.
export default function MarketTable({
  name,
  markets,
  open,
  typed,
  onChange,
}: {
  name: string;
  markets: MarketOut[];
  open: boolean;
  typed: TypedOdds;
  onChange: ChangeOdds;
}) {
  return (
    <details className="market-family" open={open}>
      <summary>
        {name} <span className="muted">({markets.length} mercati)</span>
      </summary>
      {markets.length === 0 && <p className="muted">Mancano i dati di una delle due squadre.</p>}
      <div className="table-scroll">
        <table className="market-table">
          <tbody>
            {markets.map((market) => (
              <tr key={market.label}>
                <td>
                  {market.label}
                  {!market.reliable && (
                    <span className="odds-source">poco affidabile: esclusa dalla scelta automatica</span>
                  )}
                </td>
                {market.outcomes.map((outcome) => (
                  <td key={outcome.market_outcome_id}>
                    <strong>{outcomeName(outcome.outcome_label)}</strong> {percent(outcome.probability)}
                    <span className="odds-source">quota equa {outcome.fair_odds.toFixed(2)}</span>
                    <OddsField selection={outcome} typed={typed} onChange={onChange} />
                    <ValueCell selection={outcome} typed={typed} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
