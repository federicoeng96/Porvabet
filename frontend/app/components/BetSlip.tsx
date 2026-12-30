import { riskLevelOf } from "../lib/choices";
import { decimal, outcomeName, withComma } from "../lib/format";
import { priceOf, type TypedOdds } from "../lib/odds";
import { type BestChoice, type Slip, type SlipItem, slipTotals } from "../lib/slip";
import type { SelectionOut } from "../lib/types";
import BestSlip from "./BestSlip";
import { SelectionEdge } from "./EdgeText";
import NumbersHelp from "./NumbersHelp";
import PriceLine from "./PriceLine";
import SaveSlip from "./SaveSlip";
import SlipSummary from "./SlipSummary";
import WeakestLeg from "./WeakestLeg";

function matchName({ match }: SlipItem): string {
  return `${match.home_team} – ${match.away_team}`;
}

export default function BetSlip({
  slip,
  size,
  typed,
  stake,
  onStake,
  proposalsOf,
  findBest,
}: {
  slip: Slip;
  size: number; // how many matches the user wants
  typed: TypedOdds;
  stake: string;
  onStake: (text: string) => void;
  proposalsOf: (item: SlipItem) => SelectionOut[]; // the ones of the table for that match
  findBest: () => BestChoice;
}) {
  const totals = slipTotals(slip.items, typed);
  const available = Math.max(size, slip.items.length + slip.others.length);
  return (
    <aside className="betslip" id="schedina">
      <h2>
        Schedina <NumbersHelp />
      </h2>
      <SlipSummary
        legs={slip.items.map(({ selection }) => priceOf(selection, typed))}
        totals={totals}
        stake={stake}
        onStake={onStake}
      />
      <div className="betslip-body">
        <div className="betslip-row">
          <label htmlFor="slip-size">Numero di partite</label>
          <select id="slip-size" value={size} onChange={(e) => slip.resize(Number(e.target.value))}>
            {Array.from({ length: available + 1 }, (_, n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </div>
        <BestSlip slip={slip} typed={typed} size={size} findBest={findBest} />

        {slip.items.map((leg) => (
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
              Risk {riskLevelOf(leg.match, leg.selection)} · {withComma(leg.selection.market_label)} · {outcomeName(leg.selection.outcome_label)}
            </div>
            <PriceLine selection={leg.selection} typed={typed} />
            <SelectionEdge selection={leg.selection} typed={typed} />
          </div>
        ))}
        {slip.gone > 0 && (
          <p className="muted">
            {slip.gone === 1
              ? "Una partita scelta non è più in tabella (iniziata o senza analisi)."
              : `${slip.gone} partite scelte non sono più in tabella (iniziate o senza analisi).`}
          </p>
        )}

        <WeakestLeg slip={slip} typed={typed} proposalsOf={proposalsOf} />

        {slip.others.length > 0 && (
          <select
            className="slip-add"
            aria-label="Aggiungi una partita"
            value=""
            onChange={(e) => {
              const item = slip.others.find(({ match }) => match.id === Number(e.target.value));
              if (item) slip.pick(item.match.id, item.selection.market_outcome_id);
            }}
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
        {slip.picked ? (
          <p className="muted">
            L&apos;hai composta tu: non cambia da sola.{" "}
            <button className="link-btn" onClick={slip.reset}>
              Torna alla scelta automatica
            </button>
          </p>
        ) : (
          <p className="muted">
            Scelta automatica: segue rischio e filtro della tabella. Premi &quot;In schedina&quot; accanto a una
            proposta per decidere tu.
          </p>
        )}

        {slip.items.length > 0 && (
          <>
            <div className="betslip-total">
              <span>Quota totale</span>
              <span>{decimal(totals.odds)}</span>
            </div>
            <SaveSlip items={slip.items} typed={typed} stakeText={stake} />
          </>
        )}
      </div>
    </aside>
  );
}
