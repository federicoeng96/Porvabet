import type {
  BatchRefreshResultOut,
  BookmakerOut,
  ComparisonOut,
  DataStatusOut,
  ImportFormatOut,
  ImportPreviewOut,
  ImportSavedOut,
  MatchDetailOut,
  MatchSummaryOut,
  OddsOut,
  PastImportOut,
  PriceSignalsOut,
  RefreshResultOut,
  RegisterOut,
  SavedSlipOut,
  SavedSlipsOut,
  SignalRegisterOut,
} from "./types";
import type { Quote } from "./odds";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { cache: "no-store", ...init });
  if (!res.ok) {
    // Errors meant for the user arrive as {"detail": "..."}.
    const body = await res.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `errore ${res.status} su ${path}`);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

function send<T>(method: string, path: string, body: unknown): Promise<T> {
  return getJson(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function getDataStatus(): Promise<DataStatusOut> {
  return getJson("/data-status");
}

// Every match not played yet, analyzed or not (see has_current_analysis).
export function listFixtures(): Promise<MatchSummaryOut[]> {
  return getJson(`/matches/fixtures`);
}

export function getMatchDetail(matchId: number): Promise<MatchDetailOut> {
  return getJson(`/matches/${matchId}`);
}

export function analyzeMatch(matchId: number): Promise<RefreshResultOut> {
  return getJson(`/matches/${matchId}/analyze`, { method: "POST" });
}

export function analyzeMatchesBatch(matchIds: number[]): Promise<BatchRefreshResultOut> {
  return send("POST", "/matches/analyze-batch", { match_ids: matchIds });
}

// The list of the settings, with the ones turned off too.
export function getBookmakers(): Promise<BookmakerOut[]> {
  return getJson("/bookmakers");
}

// What each site usually pays, from the prices typed in.
export function getComparison(): Promise<ComparisonOut> {
  return getJson("/bookmakers/comparison");
}

export function addBookmaker(name: string): Promise<BookmakerOut> {
  return send("POST", "/bookmakers", { name });
}

export function setBookmakerActive(id: number, active: boolean): Promise<BookmakerOut> {
  return send("PATCH", `/bookmakers/${id}`, { active });
}

export function deleteBookmaker(id: number): Promise<void> {
  return getJson(`/bookmakers/${id}`, { method: "DELETE" });
}

// `null` removes what was written.
export function saveOdds(marketOutcomeId: number, bookmakerId: number, quote: Quote): Promise<OddsOut> {
  return send("POST", "/register/odds", {
    market_outcome_id: marketOutcomeId,
    bookmaker_id: bookmakerId,
    odds: quote === "NO" ? null : quote,
    offered: quote !== "NO",
  });
}

export function getImportFormat(): Promise<ImportFormatOut> {
  return getJson("/price-import/format");
}

export function previewImport(text: string): Promise<ImportPreviewOut> {
  return send("POST", "/price-import/preview", { text });
}

export function saveImport(text: string): Promise<ImportSavedOut> {
  return send("POST", "/price-import", { text });
}

// The last ones, latest first.
export function getImports(): Promise<PastImportOut[]> {
  return getJson("/price-import");
}

export function getPriceSignals(): Promise<PriceSignalsOut> {
  return getJson("/price-errors");
}

// What was found going back to the site: the price is still there, or it is gone.
export function checkPrice(outcomeId: number, bookmakerId: number, stillThere: boolean): Promise<{ read_at: string }> {
  return send("POST", "/price-errors/check", {
    market_outcome_id: outcomeId,
    bookmaker_id: bookmakerId,
    still_there: stillThere,
  });
}

export function getSignalRegister(): Promise<SignalRegisterOut> {
  return getJson("/register/signals");
}

export function getRegister(): Promise<RegisterOut> {
  return getJson("/register");
}

export interface SlipLegIn {
  market_outcome_id: number;
  odds: number;
  typed: boolean; // false = the typical price, in place of the one of the site
  probability: number;
}

export function saveSlip(stake: number, bookmakerId: number | null, legs: SlipLegIn[]): Promise<SavedSlipOut> {
  return send("POST", "/register/slips", { stake, bookmaker_id: bookmakerId, legs });
}

export function getSavedSlips(): Promise<SavedSlipsOut> {
  return getJson("/register/slips");
}
