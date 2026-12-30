import { euros, howOften, percent, plusPercent, selectionName } from "../lib/format";
import { hasAdvantage, parseStake, type TypedOdds } from "../lib/odds";
import { allVerified, loweringItem, type Play, type Slip, slipBySite } from "../lib/slip";
import { SlipEdge } from "./EdgeText";

// Which prices the count is made with.
function whereText(slip: Slip, play: Play, typed: TypedOdds): string {
  const sites = slipBySite(slip.items, typed);
  if (play.complete) {
    if (sites.length === 1) return `Su ${play.site?.name}`;
    const complete = sites.filter(({ totals }) => totals !== null).length;
    return complete > 1
      ? `Su ${play.site?.name}, il migliore dei ${complete} con tutte le quote`
      : `Su ${play.site?.name}, l'unico con tutte le quote`;
  }
  if (play.site) {
    const missing = play.prices.filter((price) => !price.site).length;
    return `Conto provvisorio su ${play.site.name}: ${
      missing === 1 ? "manca 1 quota, uso quella tipica" : `mancano ${missing} quote, uso quelle tipiche`
    }`;
  }
  return sites.length > 0 && sites.every(({ notThere }) => notThere.length > 0)
    ? "Nessun bookmaker ha tutte le selezioni: conto con le quote tipiche"
    : "Conto provvisorio con le quote tipiche: scrivi quelle di un bookmaker";
}

// The big box: what comes in if the slip wins, how likely it is, and its advantage. Always
// on screen, beside the table or at the bottom of a narrow window.
export default function SlipSummary({
  slip,
  typed,
  play,
  stake,
  onStake,
}: {
  slip: Slip;
  typed: TypedOdds;
  play: Play;
  stake: string;
  onStake: (text: string) => void;
}) {
  const amount = parseStake(stake);
  const { totals } = play;
  const legs = slip.items.map(({ match }, i) => ({ ...play.prices[i], match }));
  const toCheck = legs.filter((leg) => leg.site && leg.checkOdds);
  const lowering = loweringItem(slip.items, typed);
  return (
    <div className="slip-summary">
      {legs.length > 0 && <div className="slip-where">{whereText(slip, play, typed)}</div>}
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
        </>
      )}
      <a className="link-back slip-jump" href="#schedina">
        Vedi la schedina
      </a>
    </div>
  );
}
