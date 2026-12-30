import { outcomeName, percent, sourceName } from "../lib/format";
import { priceOf, reachesMinimum, type TypedOdds } from "../lib/odds";
import { type Slip, type SlipItem, slipTotals } from "../lib/slip";
import MinOdds from "./MinOdds";
import SaveSlip from "./SaveSlip";

function matchName({ match }: SlipItem): string {
  return `${match.home_team} – ${match.away_team}`;
}

export default function BetSlip({
  slip,
  typed,
  stake,
  onStake,
}: {
  slip: Slip;
  typed: TypedOdds;
  stake: string;
  onStake: (text: string) => void;
}) {
  const legs = slip.items.map((item) => ({ ...item, price: priceOf(item.selection, typed) }));
  const { odds, probability, loss } = slipTotals(slip.items, typed);
  const missing = legs.filter((leg) => leg.price.source !== "ePlay24").length;
  const belowMinimum = legs.filter((leg) => reachesMinimum(leg.selection, typed) === false);
  const suspicious = legs.some((leg) => leg.price.checkOdds);
  const available = slip.items.length + slip.others.length;
  return (
    <aside className="betslip">
      <h2>Schedina</h2>
      <div className="betslip-row">
        <label htmlFor="slip-size">Numero di partite</label>
        <select id="slip-size" value={legs.length} onChange={(e) => slip.resize(Number(e.target.value))}>
          {Array.from({ length: available + 1 }, (_, n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
      </div>

      {legs.length === 0 && <p className="muted">Nessuna partita in schedina.</p>}
      {legs.map((leg) => (
        <div className="betslip-item" key={leg.match.id}>
          <div className="betslip-row">
            <span className="match-name">{matchName(leg)}</span>
            <button
              className="link-btn"
              onClick={() => slip.remove(leg.match.id)}
              aria-label={`Togli ${matchName(leg)}`}
            >
              togli
            </button>
          </div>
          <div className="muted">
            Risk {leg.riskLevel} · {leg.selection.market_label} · {outcomeName(leg.selection.outcome_label)}
          </div>
          <div>
            Quota: {leg.price.odds.toFixed(2)} <span className="muted">({sourceName(leg.price.source)})</span>
            {leg.price.checkOdds && <span className="odds-error"> controlla la quota</span>}
          </div>
          <MinOdds selection={leg.selection} typed={typed} />
        </div>
      ))}
      {slip.hidden > 0 && (
        <p className="muted">
          {slip.hidden === 1 ? "Una partita scelta non ha" : `${slip.hidden} partite scelte non hanno`} una
          selezione in questa fascia.
        </p>
      )}

      {slip.gone > 0 && (
        <p className="muted">
          {slip.gone === 1 ? "Una partita scelta non è" : `${slip.gone} partite scelte non sono`} più in tabella
          (iniziata o senza analisi).
        </p>
      )}

      {slip.others.length > 0 && (
        <select
          className="slip-add"
          aria-label="Aggiungi una partita"
          value=""
          onChange={(e) => slip.add(Number(e.target.value))}
        >
          <option value="" disabled>
            + Aggiungi una partita
          </option>
          {slip.others.map((item) => (
            <option key={item.match.id} value={item.match.id}>
              {matchName(item)}
            </option>
          ))}
        </select>
      )}
      {slip.picked && (
        <button className="link-btn" onClick={slip.reset}>
          Torna alla scelta automatica
        </button>
      )}

      {legs.length > 0 && (
        <>
          <div className="betslip-total">
            <span>Quota totale</span>
            <span>{odds.toFixed(2)}</span>
          </div>
          <div className="betslip-row">
            <span>Probabilità stimata che esca</span>
            <span>{probability < 0.001 ? "meno dello 0.1%" : percent(probability)}</span>
          </div>
          <div className="betslip-row">
            <span>Margine perso stimato</span>
            <span>
              {loss === null ? "non verificato" : loss > 0 ? percent(loss) : "nessuno"}
            </span>
          </div>
          {loss !== null && loss > 0 && (
            <p className="muted">
              È quello che trattiene il bookmaker rispetto al prezzo giusto di mercato: su 10 € ne tornano in
              media {(10 * (1 - loss)).toFixed(2)}. Di solito ogni partita in più lo aumenta.
            </p>
          )}
          {loss === null && (
            <p className="muted">
              Per almeno una quota inserita manca la media di mercato con cui confrontarla.
            </p>
          )}
          {loss !== null && loss <= 0 && (
            <p className="muted">Le quote inserite sono migliori del prezzo giusto di mercato.</p>
          )}
          {missing > 0 && (
            <p className="muted">
              {missing === 1
                ? "Una quota non è di ePlay24: inseriscila"
                : `${missing} quote non sono di ePlay24: inseriscile`}{" "}
              per avere il totale vero e sapere se raggiunge il minimo.
            </p>
          )}
          {suspicious && <p className="odds-error">Almeno una quota è da controllare.</p>}
          {belowMinimum.length > 0 && (
            <p className="slip-warning">
              ⚠ {belowMinimum.length === 1 ? "Una selezione è" : `${belowMinimum.length} selezioni sono`} sotto la
              quota minima: {belowMinimum.map(matchName).join(", ")}.
            </p>
          )}
          <SaveSlip items={slip.items} typed={typed} odds={odds} stakeText={stake} onStakeText={onStake} />
        </>
      )}
    </aside>
  );
}
