import { euros, howOften, percent, plusPercent, selectionName } from "../lib/format";
import { hasAdvantage, parseStake, priceOf, type TypedOdds } from "../lib/odds";
import { allVerified, loweringItem, type Slip, type SlipTotals } from "../lib/slip";
import { SlipEdge } from "./EdgeText";

// The big box: what comes in if the slip wins, how likely it is, and its advantage. Always
// on screen, beside the table or at the bottom of a narrow window.
export default function SlipSummary({
  slip,
  typed,
  totals,
  stake,
  onStake,
}: {
  slip: Slip;
  typed: TypedOdds;
  totals: SlipTotals;
  stake: string;
  onStake: (text: string) => void;
}) {
  const amount = parseStake(stake);
  const legs = slip.items.map((item) => ({ ...priceOf(item.selection, typed), match: item.match }));
  const missing = legs.filter((leg) => !leg.site).length;
  const toCheck = legs.filter((leg) => leg.site && leg.checkOdds);
  const lowering = loweringItem(slip.items, typed);
  return (
    <div className="slip-summary">
      <div className="slip-win">
        <label htmlFor="slip-stake">Giochi</label>{" "}
        <input
          id="slip-stake"
          className="odds-input"
          type="text"
          inputMode="decimal"
          aria-label="Importo in euro"
          value={stake}
          onChange={(e) => onStake(e.target.value)}
        />{" "}
        € → incassi{" "}
        <strong>{amount === null || legs.length === 0 ? "–" : euros(amount * totals.odds)}</strong> se esce
      </div>
      {amount === null && <div className="odds-error">Scrivi un importo, per esempio 10.</div>}
      {legs.length === 0 ? (
        <div className="muted">Nessuna partita in schedina.</div>
      ) : (
        <>
          <div className="slip-probability">
            Probabilità {totals.probability < 0.001 ? "meno dello 0,1%" : percent(totals.probability)} (
            {howOften(totals.probability)})
          </div>
          <SlipEdge value={totals.value} verified={allVerified(legs)} />
          {lowering && (
            <div className="slip-lowering">
              <span>
                Senza{" "}
                <strong>
                  {lowering.item.match.home_team} – {lowering.item.match.away_team}
                </strong>
                , {selectionName(lowering.item.selection)},{" "}
                {hasAdvantage(lowering.without)
                  ? `sarebbe ${plusPercent(lowering.without)}`
                  : "resterebbe senza vantaggio"}
              </span>
              <button type="button" className="pick-btn" onClick={() => slip.remove(lowering.item.match.id)}>
                Togli
              </button>
            </div>
          )}
          {toCheck.map(({ match }) => (
            <div key={match.id} className="odds-error slip-note">
              Il conto usa una quota da controllare: {match.home_team} – {match.away_team}.
            </div>
          ))}
          {missing > 0 && (
            <div className="muted slip-note">
              {missing === 1
                ? "Manca la quota di 1 selezione: per ora il conto usa quella tipica."
                : `Mancano le quote di ${missing} selezioni: per ora il conto usa quelle tipiche.`}
            </div>
          )}
        </>
      )}
      <a className="link-back slip-jump" href="#schedina">
        Vedi la schedina
      </a>
    </div>
  );
}
