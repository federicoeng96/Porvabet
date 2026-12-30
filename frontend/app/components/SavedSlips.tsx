import { decimal, euros, formatDateTime, outcomeName, percent, sourceName, withComma } from "../lib/format";
import { CHECK_ODDS_ABOVE } from "../lib/odds";
import { allVerified } from "../lib/slip";
import EdgeText, { SlipEdge } from "./EdgeText";
import type { SavedSlipOut, SavedSlipsOut, SlipLegOut } from "../lib/types";

function legResult({ won, played }: SlipLegOut): string {
  if (won === null) return played ? "dato mancante" : "in attesa";
  return won ? "vinta" : "persa";
}

function SlipCard({ slip }: { slip: SavedSlipOut }) {
  const legs = slip.legs.map((leg) => ({
    ...leg,
    typed: leg.odds_source !== "Market Average" && leg.odds_source !== "stimata",
    checkOdds: leg.value > CHECK_ODDS_ABOVE,
  }));
  const notTyped = legs.filter((leg) => !leg.typed).length;
  const result = slip.won === null ? "in attesa" : slip.won ? "vinta" : "persa";
  return (
    <div className="detail-card saved-slip">
      <div className="betslip-row">
        <strong>
          Schedina {slip.id} · {slip.bookmaker ?? "nessun bookmaker"} · {result}
        </strong>
        <span className="muted">salvata {formatDateTime(slip.saved_at)}</span>
      </div>
      <div className="betslip-row">
        <span>
          Importo finto {euros(slip.stake)} · quota totale <strong>{decimal(slip.odds)}</strong> · probabilità
          stimata {slip.probability < 0.001 ? "meno dello 0,1%" : percent(slip.probability)}
        </span>
        <strong className={(slip.profit ?? 0) > 0 ? "value-positive" : "value-negative"}>
          {slip.profit === null
            ? `se esce, incassi ${euros(slip.stake * slip.odds)}`
            : `${slip.profit > 0 ? "guadagno" : "perdita"} ${euros(Math.abs(slip.profit))}`}
        </strong>
      </div>
      <SlipEdge value={slip.value} verified={allVerified(slip.legs)} />
      <div className="table-scroll">
        <table>
          <tbody>
            {legs.map((leg) => (
              <tr key={leg.match_id}>
                <td>
                  {leg.home_team} – {leg.away_team}
                  <span className="odds-source">{formatDateTime(leg.kickoff_utc)}</span>
                </td>
                <td>
                  {withComma(leg.market_label)} · <strong>{outcomeName(leg.outcome_label)}</strong>
                </td>
                <td>
                  {decimal(leg.odds)}
                  <span className="odds-source">
                    {sourceName(leg.odds_source)}
                  </span>
                  {leg.typed && <EdgeText {...leg} />}
                </td>
                <td>{legResult(leg)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {notTyped > 0 && (
        <p className="muted">
          {notTyped === 1 ? "Una quota è tipica" : `${notTyped} quote sono tipiche`}, non {slip.bookmaker ? `di ${slip.bookmaker}` : "di un bookmaker"}:
          il risultato in euro è solo indicativo.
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
