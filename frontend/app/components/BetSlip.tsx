import { decimal, outcomeName, percent, perHundred, withComma } from "../lib/format";
import { gradeOf, priceOf, type TypedOdds } from "../lib/odds";
import { type Slip, type SlipItem, slipTotals } from "../lib/slip";
import CostText, { SelectionCost } from "./CostText";
import NumbersHelp from "./NumbersHelp";
import PriceLine from "./PriceLine";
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
  const { odds, probability, value } = slipTotals(slip.items, typed);
  const missing = legs.filter((leg) => leg.price.source !== "ePlay24").length;
  const verified = legs.every((leg) => leg.price.verified);
  // The selection to take out first: only among several, and only if it loses.
  const [cheapest, ...others] = [...legs].sort((a, b) => a.price.value - b.price.value);
  const dearest = others.length > 0 && cheapest.price.value < 0 ? cheapest : null;
  const suspicious = legs.some((leg) => leg.price.checkOdds);
  const available = slip.items.length + slip.others.length;
  return (
    <aside className="betslip">
      <h2>
        Schedina <NumbersHelp />
      </h2>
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
            Risk {leg.riskLevel} · {withComma(leg.selection.market_label)} · {outcomeName(leg.selection.outcome_label)}
          </div>
          <PriceLine selection={leg.selection} typed={typed} />
          <SelectionCost selection={leg.selection} typed={typed} />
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
            <span>{decimal(odds)}</span>
          </div>
          <div className="betslip-row">
            <span>Probabilità stimata che esca</span>
            <span>{probability < 0.001 ? "meno dello 0,1%" : percent(probability)}</span>
          </div>
          <div className="slip-cost">
            <span>Costo medio totale</span>
            <CostText value={value} grade={gradeOf(value, legs[0].selection.yellow_max_loss)} verified={verified} />
          </div>
          {dearest && (
            <div className="slip-cost">
              La più cara: <strong>{matchName(dearest)}</strong>, {perHundred(dearest.price.value)}
              {dearest.price.source !== "ePlay24" && " (con la quota tipica)"}.{" "}
              <button className="link-btn" onClick={() => slip.remove(dearest.match.id)}>
                Togli la più cara
              </button>
            </div>
          )}
          {missing > 0 && (
            <p className="muted">
              {missing === 1
                ? "Una quota non è di ePlay24: inseriscila"
                : `${missing} quote non sono di ePlay24: inseriscile`}{" "}
              per avere il costo vero.
            </p>
          )}
          {suspicious && <p className="odds-error">Almeno una quota è da controllare.</p>}
          <SaveSlip items={slip.items} typed={typed} odds={odds} stakeText={stake} onStakeText={onStake} />
        </>
      )}
    </aside>
  );
}
