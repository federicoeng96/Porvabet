import { decimal, formatDayTime, outcomeName, withComma } from "../lib/format";
import type { BookmakerOut, OtherMarketOut } from "../lib/types";

// The imported prices on markets we have no probability for: the best one is in green, but
// nothing here says whether it is good.
export default function OtherMarkets({ markets, sites }: { markets: OtherMarketOut[]; sites: BookmakerOut[] }) {
  if (markets.length === 0) return null;
  return (
    <details className="market-family" open>
      <summary>
        Altre quote importate{" "}
        <span className="muted">({markets.length === 1 ? "1 mercato" : `${markets.length} mercati`})</span>
      </summary>
      <p className="muted">
        Per questi mercati Porvabet non ha una sua probabilità: vedi solo chi paga di più, non se conviene.
      </p>
      <div className="table-scroll">
        <table className="market-table">
          <tbody>
            {markets.map((market) => (
              <tr key={market.label}>
                <td>{withComma(market.label)}</td>
                {market.outcomes.map(({ outcome_label, prices }) => {
                  const best = Math.max(...prices.map((price) => price.odds ?? 0));
                  return (
                    <td key={outcome_label}>
                      <strong>{outcomeName(outcome_label)}</strong>
                      {prices.map(({ bookmaker_id, odds, entered_at }) => (
                        <span
                          key={bookmaker_id}
                          className={odds === best ? "other-price edge-green" : "other-price"}
                          title={`letta il ${formatDayTime(entered_at)}`}
                        >
                          {sites.find((site) => site.id === bookmaker_id)?.name} {odds === null ? "non c'è" : decimal(odds)}
                        </span>
                      ))}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
