import { riskLevelOf } from "../lib/choices";
import { decimal, outcomeName, withComma } from "../lib/format";
import type { TypedOdds } from "../lib/odds";
import { type BestChoice, playOf, type Slip, type SlipItem } from "../lib/slip";
import type { SelectionOut } from "../lib/types";
import BestSlip from "./BestSlip";
import { PriceEdge } from "./EdgeText";
import NumbersHelp from "./NumbersHelp";
import PriceLine from "./PriceLine";
import SaveSlip from "./SaveSlip";
import SiteComparison from "./SiteComparison";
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
  const play = playOf(slip.items, typed);
  const available = Math.max(size, slip.items.length + slip.others.length);
  return (
    <aside className="betslip" id="schedina">
      <h2>
        Schedina <NumbersHelp />
      </h2>
      <SlipSummary slip={slip} typed={typed} play={play} stake={stake} onStake={onStake} />
      <div className="betslip-body">
        <SiteComparison items={slip.items} typed={typed} stake={stake} />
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

        {slip.items.map((leg, i) => (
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
              Risk {riskLevelOf(leg.match, play.prices[i].odds)} · {withComma(leg.selection.market_label)} · {outcomeName(leg.selection.outcome_label)}
            </div>
            <PriceLine selection={leg.selection} price={play.prices[i]} typed={typed} />
            <PriceEdge price={play.prices[i]} />
          </div>
        ))}
        {slip.gone > 0 && (
          <p className="muted">
            {slip.gone === 1
              ? "Una partita scelta non è più in tabella (iniziata o senza analisi)."
              : `${slip.gone} partite scelte non sono più in tabella (iniziate o senza analisi).`}
          </p>
        )}

        <WeakestLeg slip={slip} play={play} typed={typed} proposalsOf={proposalsOf} />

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
              <span>Quota totale{play.complete && ` su ${play.site?.name}`}</span>
              <span>{decimal(play.totals.odds)}</span>
            </div>
            <SaveSlip items={slip.items} play={play} stakeText={stake} />
          </>
        )}
      </div>
    </aside>
  );
}
