import { euros, formatDateTime, outcomeName, percent, sourceName } from "../lib/format";
import type { SavedSlipOut, SavedSlipsOut, SlipLegOut } from "../lib/types";

function legResult({ won, played }: SlipLegOut): string {
  if (won === null) return played ? "dato mancante" : "in attesa";
  return won ? "vinta" : "persa";
}

function SlipCard({ slip }: { slip: SavedSlipOut }) {
  const low = slip.legs.filter((leg) => leg.odds_source === "ePlay24" && leg.below_minimum).length;
  const notTyped = slip.legs.filter((leg) => leg.odds_source !== "ePlay24").length;
  const result = slip.won === null ? "in attesa" : slip.won ? "vinta" : "persa";
  return (
    <div className="detail-card saved-slip">
      <div className="betslip-row">
        <strong>
          Schedina {slip.id} · {result}
        </strong>
        <span className="muted">salvata {formatDateTime(slip.saved_at)}</span>
      </div>
      <div className="betslip-row">
        <span>
          Importo finto {euros(slip.stake)} · quota totale <strong>{slip.odds.toFixed(2)}</strong> · probabilità
          stimata {slip.probability < 0.001 ? "meno dello 0.1%" : percent(slip.probability)}
        </span>
        <strong className={(slip.profit ?? 0) > 0 ? "value-positive" : "value-negative"}>
          {slip.profit === null
            ? `se esce, guadagno ${euros(slip.stake * slip.odds - slip.stake)}`
            : `${slip.profit > 0 ? "guadagno" : "perdita"} ${euros(Math.abs(slip.profit))}`}
        </strong>
      </div>
      <div className="table-scroll">
        <table>
          <tbody>
            {slip.legs.map((leg) => (
              <tr key={leg.match_id}>
                <td>
                  {leg.home_team} – {leg.away_team}
                  <span className="odds-source">{formatDateTime(leg.kickoff_utc)}</span>
                </td>
                <td>
                  {leg.market_label} · <strong>{outcomeName(leg.outcome_label)}</strong>
                </td>
                <td>
                  {leg.odds.toFixed(2)}
                  <span className="odds-source">
                    {sourceName(leg.odds_source)} · minimo {leg.min_odds.toFixed(2)}
                  </span>
                </td>
                <td>{legResult(leg)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {low > 0 && (
        <p className="slip-warning">
          ⚠ {low === 1 ? "Una selezione era" : `${low} selezioni erano`} sotto la quota minima.
        </p>
      )}
      {notTyped > 0 && (
        <p className="muted">
          {notTyped === 1 ? "Una quota non era" : `${notTyped} quote non erano`} di ePlay24: il risultato in euro è
          solo indicativo.
        </p>
      )}
    </div>
  );
}

export default function SavedSlips({ data }: { data: SavedSlipsOut }) {
  if (data.slips.length === 0) {
    return <p>Ancora nessuna schedina: salvane una con &quot;Salva come giocata simulata&quot;, accanto alla tabella.</p>;
  }
  const won = data.slips.filter((slip) => slip.won).length;
  return (
    <>
      <p>
        Salvate {data.slips.length}, concluse {data.settled}, vinte {won}.
        {data.settled > 0 && (
          <>
            {" "}
            Sulle concluse: importo finto {euros(data.staked)}, {data.profit < 0 ? "perdita" : "guadagno"}{" "}
            <strong className={data.profit > 0 ? "value-positive" : "value-negative"}>
              {euros(Math.abs(data.profit))}
            </strong>
            .
          </>
        )}
      </p>
      {data.slips.map((slip) => (
        <SlipCard key={slip.id} slip={slip} />
      ))}
    </>
  );
}
