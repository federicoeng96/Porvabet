import { euros, howOften, percent } from "../lib/format";
import { parseStake } from "../lib/odds";
import type { SlipTotals } from "../lib/slip";
import { SlipEdge } from "./EdgeText";

// The big box: what comes in if the slip wins, how likely it is, and its advantage. Always
// on screen, beside the table or at the bottom of a narrow window.
export default function SlipSummary({
  legs,
  totals,
  stake,
  onStake,
}: {
  legs: React.ComponentProps<typeof SlipEdge>["legs"];
  totals: SlipTotals;
  stake: string;
  onStake: (text: string) => void;
}) {
  const amount = parseStake(stake);
  const missing = legs.filter((leg) => !leg.typed).length;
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
          <SlipEdge legs={legs} value={totals.value} />
          {missing > 0 && (
            <div className="muted slip-missing">
              {missing === 1
                ? "Manca 1 quota ePlay24: inseriscila per vedere il vantaggio. Per ora l'incasso usa quella tipica."
                : `Mancano ${missing} quote ePlay24: inseriscile per vedere il vantaggio. Per ora l'incasso usa quelle tipiche.`}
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
