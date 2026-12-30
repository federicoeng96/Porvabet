"use client";

import Link from "next/link";
import { useState } from "react";
import AlertPopover from "./components/AlertPopover";
import BetSlip from "./components/BetSlip";
import DataStatus from "./components/DataStatus";
import MinOdds from "./components/MinOdds";
import OddsField from "./components/OddsField";
import RiskPill from "./components/RiskPill";
import TableControls from "./components/TableControls";
import ValueCell from "./components/ValueCell";
import { analyzeMatchesBatch, listFixtures } from "./lib/api";
import { choiceOf } from "./lib/choices";
import { EMPTY_BAND, outcomeName, percent, REASONS, sourceName } from "./lib/format";
import { useUpcomingMatches } from "./lib/matches";
import { useTypedOdds } from "./lib/odds";
import { slipOf } from "./lib/slip";
import { useTableState } from "./lib/stored";

export default function HomePage() {
  const { matches, loading, error, reload } = useUpcomingMatches();
  const { state, change, ready } = useTableState();
  const { family, groupRisk, perMatchRisk } = state;
  const [refreshing, setRefreshing] = useState(false);
  const [typedOdds, changeOdds] = useTypedOdds();
  const [openAlertFor, setOpenAlertFor] = useState<number | null>(null);

  function effectiveRisk(matchId: number): number {
    return perMatchRisk[matchId] ?? groupRisk;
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

  const available = matches.flatMap((match) => {
    const riskLevel = effectiveRisk(match.id);
    const selection = choiceOf(match, family, riskLevel).main;
    return selection ? [{ match, riskLevel, selection }] : [];
  });
  const slip = slipOf(matches, available, state, change);

  return (
    <div className="container">
      <div className="header">
        <h1>Porvabet — Analisi pre-match</h1>
        <div className="header-actions">
          <Link className="link-back" href="/inserimento">
            Inserimento veloce quote
          </Link>
          <Link className="link-back" href="/registro">
            Registro giocate simulate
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
        <div className="layout">
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Data/Ora</th>
                  <th>Partita</th>
                  <th>Risk</th>
                  <th>Selezione</th>
                  <th>Probabilità</th>
                  <th>Quota equa</th>
                  <th>Quota</th>
                  <th>Quota ePlay24</th>
                  <th>Value</th>
                  <th>🚨</th>
                </tr>
              </thead>
              <tbody>
                {matches.map((m) => {
                  const level = effectiveRisk(m.id);
                  const { band, main: sel, alternatives } = choiceOf(m, family, level);
                  return (
                    <tr key={m.id}>
                      <td>
                        <Link className="link-back" href={`/match/${m.id}`}>
                          {new Date(m.kickoff_utc).toLocaleString("it-IT", {
                            day: "2-digit",
                            month: "2-digit",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </Link>
                      </td>
                      <td>
                        <Link className="link-back" href={`/match/${m.id}`}>
                          {m.home_team} – {m.away_team}
                        </Link>
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="number"
                          min={1}
                          max={10}
                          className="risk-input-small"
                          value={level}
                          onChange={(e) => handleMatchRiskChange(m.id, Number(e.target.value))}
                        />
                        <div style={{ marginTop: 4 }}>
                          <RiskPill level={level} />
                        </div>
                      </td>
                      {sel === null ? (
                        <td className="muted" colSpan={7}>
                          {EMPTY_BAND}
                        </td>
                      ) : (
                        <>
                          <td>
                            {sel.market_label}
                            <br />
                            <strong>{outcomeName(sel.outcome_label)}</strong>
                            <MinOdds selection={sel} typed={typedOdds} />
                            <span className="reason">Perché: {REASONS[sel.reason]}</span>
                            {alternatives.map((alt) => (
                              <span className="alternative" key={alt.market_outcome_id}>
                                oppure {alt.market_label} · {outcomeName(alt.outcome_label)} ·{" "}
                                {percent(alt.probability)} · quota {alt.bookmaker_odds.toFixed(2)}
                                <MinOdds selection={alt} typed={typedOdds} />
                              </span>
                            ))}
                          </td>
                          <td>{percent(sel.probability)}</td>
                          <td>{sel.fair_odds.toFixed(2)}</td>
                          <td>
                            <span className="odds-cell">
                              {sel.bookmaker_odds.toFixed(2)}
                              <span className="odds-source">{sourceName(sel.bookmaker_name)}</span>
                            </span>
                          </td>
                          <td>
                            <OddsField
                              key={sel.market_outcome_id}
                              selection={sel}
                              typed={typedOdds}
                              onChange={changeOdds}
                              band={band}
                            />
                          </td>
                          <td>
                            <ValueCell selection={sel} typed={typedOdds} />
                          </td>
                          <td style={{ position: "relative" }} onClick={(e) => e.stopPropagation()}>
                            {sel.alert && sel.alert.level !== "NONE" && (
                              <>
                                <button
                                  className="alert-btn"
                                  onClick={() => setOpenAlertFor(openAlertFor === m.id ? null : m.id)}
                                >
                                  🚨
                                </button>
                                {openAlertFor === m.id && (
                                  <AlertPopover selection={sel} onClose={() => setOpenAlertFor(null)} />
                                )}
                              </>
                            )}
                          </td>
                        </>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <BetSlip
            slip={slip}
            typed={typedOdds}
            stake={state.stake}
            onStake={(text) => change({ stake: text })}
          />
        </div>
      )}
    </div>
  );
}
