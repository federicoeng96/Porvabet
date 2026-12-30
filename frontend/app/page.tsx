"use client";

import Link from "next/link";
import { useState } from "react";
import BetSlip from "./components/BetSlip";
import DataStatus from "./components/DataStatus";
import Proposal from "./components/Proposal";
import RiskPill from "./components/RiskPill";
import TableControls from "./components/TableControls";
import { TooFewPrices } from "./components/WhereToStart";
import { analyzeMatchesBatch, listFixtures } from "./lib/api";
import { choiceOf } from "./lib/choices";
import { EMPTY_BAND, formatDayTime } from "./lib/format";
import { useUpcomingMatches } from "./lib/matches";
import { bestOf, useTypedOdds } from "./lib/odds";
import { bestItems, slipOf } from "./lib/slip";
import { useTableState } from "./lib/stored";
import type { MatchDetailOut, SelectionOut } from "./lib/types";

export default function HomePage() {
  const { matches, loading, error, reload } = useUpcomingMatches();
  const { state, change, ready } = useTableState();
  const { family, groupRisk, perMatchRisk } = state;
  const [refreshing, setRefreshing] = useState(false);
  const [typedOdds, changeOdds] = useTypedOdds(matches);

  function effectiveRisk(matchId: number): number {
    return perMatchRisk[matchId] ?? groupRisk;
  }

  function proposalsOf(match: MatchDetailOut): SelectionOut[] {
    const { main, alternatives } = choiceOf(match, family, effectiveRisk(match.id));
    return main ? [main, ...alternatives] : [];
  }

  function handleMatchRiskChange(matchId: number, value: number) {
    if (value < 1 || value > 10) return;
    slip.keep();
    change({ perMatchRisk: { ...perMatchRisk, [matchId]: value } });
  }

  async function handleRefreshAll() {
    setRefreshing(true);
    try {
      const fixtures = await listFixtures();
      // One batch request instead of N parallel /analyze calls (ROADMAP.md item 10).
      await analyzeMatchesBatch(fixtures.map((f) => f.id));
      await reload();
    } finally {
      setRefreshing(false);
    }
  }

  const mains = matches.flatMap((match) => {
    const [selection] = proposalsOf(match);
    return selection ? [{ match, selection }] : [];
  });
  const slip = slipOf(matches, mains, state, change);

  return (
    <div className="container">
      <div className="header">
        <h1>Porvabet — Analisi pre-match</h1>
        <div className="header-actions">
          <Link className="link-back" href="/inserimento">
            Inserimento veloce quote
          </Link>
          <Link className="link-back" href="/importa">
            Importa quote
          </Link>
          <Link className="link-back" href="/errori">
            Errori di quota
          </Link>
          <Link className="link-back" href="/registro">
            Registro giocate simulate
          </Link>
          <Link className="link-back" href="/confronto">
            Confronto bookmaker
          </Link>
          <Link className="link-back" href="/impostazioni">
            Impostazioni
          </Link>
          <button className="refresh-btn" onClick={handleRefreshAll} disabled={refreshing}>
            {refreshing ? "Aggiornamento in corso…" : "AGGIORNA ANALISI"}
          </button>
        </div>
      </div>

      <DataStatus />

      <TableControls matches={matches} state={state} change={change} />

      {(loading || !ready) && <p>Caricamento…</p>}
      {error && <p style={{ color: "#ef4444" }}>{error}</p>}

      {ready && !loading && !error && matches.length === 0 && (
        <p>Nessuna partita analizzata: premi AGGIORNA ANALISI.</p>
      )}
      {ready && !loading && !error && matches.length > 0 && (
        <TooFewPrices typed={typedOdds} />
      )}
      {ready && !loading && !error && matches.length > 0 && (
        <div className="layout">
          <div className="table-scroll">
            <table className="match-table">
              <thead>
                <tr>
                  <th>Partita</th>
                  <th>Proposte e quote</th>
                </tr>
              </thead>
              <tbody className="odds-list">
                {matches.map((m) => {
                  const level = effectiveRisk(m.id);
                  const proposals = proposalsOf(m);
                  const best = bestOf(proposals, typedOdds);
                  const inSlip = slip.items.find((item) => item.match.id === m.id)?.selection.market_outcome_id;
                  return (
                    <tr key={m.id}>
                      <td>
                        <span className="muted">{formatDayTime(m.kickoff_utc)}</span>
                        <br />
                        <Link className="link-back" href={`/match/${m.id}`}>
                          {m.home_team} – {m.away_team}
                        </Link>
                        <label className="match-risk">
                          Risk
                          <input
                            type="number"
                            min={1}
                            max={10}
                            className="risk-input-small"
                            aria-label={`Rischio di ${m.home_team} – ${m.away_team}`}
                            value={level}
                            onChange={(e) => handleMatchRiskChange(m.id, Number(e.target.value))}
                          />
                          <RiskPill level={level} />
                        </label>
                      </td>
                      <td className="proposals">
                        {proposals.length === 0 && <span className="muted">{EMPTY_BAND}</span>}
                        {proposals.map((sel, i) => (
                          <Proposal
                            key={sel.market_outcome_id}
                            selection={sel}
                            isMain={i === 0}
                            isBest={sel === best}
                            count={proposals.length}
                            isPicked={sel.market_outcome_id === inSlip}
                            onPick={() => slip.pick(m.id, sel.market_outcome_id)}
                            typed={typedOdds}
                            onChange={changeOdds}
                            band={m.bands[level - 1]}
                          />
                        ))}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <BetSlip
            slip={slip}
            size={state.slipSize}
            typed={typedOdds}
            stake={state.stake}
            onStake={(text) => change({ stake: text })}
            proposalsOf={({ match }) => proposalsOf(match)}
            findBest={() => bestItems(matches, family, effectiveRisk, typedOdds, state.slipSize)}
          />
        </div>
      )}
    </div>
  );
}
