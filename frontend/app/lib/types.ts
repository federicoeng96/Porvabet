import type { Grade } from "./odds";

export interface DataStatusOut {
  results_updated_at: string | null;
  odds_updated_at: string | null;
  last_result_at: string | null;
  upcoming_matches: number;
  upcoming_with_odds: number;
  warnings: string[]; // ready to show, in Italian
}

export interface AlertOut {
  level: "NONE" | "INTERESTING" | "STRONG";
  discrepancy_pct: number;
  explanation: string;
}

export type Family = "RESULT" | "GOALS" | "CORNERS" | "CARDS" | "FOULS" | "SHOTS";

// A betting site whose prices the user types in or imports.
export interface BookmakerOut {
  id: number;
  name: string;
  active: boolean;
  used: boolean; // it has prices, so it can't be deleted
}

// What was understood of a text of prices, before saving it.
export interface ImportPreviewOut {
  recognized: number;
  to_save: number;
  already_there: number; // recognized too: same price, read at the same time
  rejected: { line: number; text: string; reason: string }[];
  unknown_bookmakers: string[];
  matches: {
    home_team: string;
    away_team: string;
    kickoff_utc: string;
    is_new: boolean; // not in Porvabet: the save creates it
    kickoff_in_text: string | null; // only when it is another one
    prices: number;
    bookmakers: number;
  }[];
  bookmakers: { name: string; prices: number; active: boolean }[];
  markets: { name: string; prices: number }[];
}

export interface ImportSavedOut extends ImportPreviewOut {
  analyzed: number; // matches
  not_analyzed: string[]; // too few past matches: prices but no probabilities
  signals: Record<SignalGrade, number>; // on the matches of the text
}

export interface PastImportOut {
  id: number;
  imported_at: string;
  saved: number;
  already_there: number;
  rejected: number;
  new_matches: number;
}

export interface ImportFormatOut {
  columns: string[];
  markets: string[];
}

// ERROR = more than 5% with both methods, INTERESTING = more than zero with both,
// OUT_OF_GROUP = only at least 8% above the average of the others.
export type SignalGrade = "ERROR" | "INTERESTING" | "OUT_OF_GROUP";

// A price out of line with the other bookmakers.
export interface PriceSignalOut {
  match_id: number;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  market_outcome_id: number;
  market_label: string;
  outcome_label: string;
  bookmaker_id: number;
  bookmaker: string;
  odds: number;
  read_at: string;
  grade: SignalGrade;
  out_of_group: boolean; // it can be true for the other two as well
  above_average: number;
  fair_odds: [number, number] | null; // lowest and highest of the two methods; null = can't be computed
  advantage: [number, number] | null;
  // complete = false: it doesn't have every outcome, so it is not in the fair price
  others: { bookmaker: string; odds: number; read_at: string; complete: boolean }[];
  our_probability: number | null; // null = the model doesn't price it
  in_register: boolean; // false: from a price typed by hand and not confirmed yet
}

// A price out of line as it was recorded: a simulated bet.
export interface SignalRowOut {
  match_id: number;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  market_label: string;
  outcome_label: string;
  bookmaker: string;
  grade: SignalGrade;
  status: "CONFIRMED" | "GONE" | null; // null = never checked on the site
  found_at: string;
  read_at: string; // on the site: it can be much earlier
  odds: number;
  advantage: [number, number] | null;
  our_probability: number | null;
  started: boolean;
  won: boolean | null;
  clv: number | null; // known only from kickoff on
  closing_at: string | null;
}

export interface SignalRegisterOut {
  rows: SignalRowOut[]; // latest matches first
  grades: Record<SignalGrade, RegisterSummaryOut>; // without the ones that were gone
  everything: RegisterSummaryOut; // each price once, even with two grades
  confirmed: RegisterSummaryOut;
  gone: RegisterSummaryOut;
}

export interface PriceSignalsOut {
  signals: PriceSignalOut[]; // the best ones first
  prices: number; // compared
  skipped: number; // on lines with too few bookmakers
  min_bookmakers: number;
}

// The kinds of bet the sites are compared on. ALL = every price together.
export type PriceFamily = Family | "TEAM_CORNERS" | "ALL";

export interface SitePricesOut {
  bookmaker_id: number;
  count: number; // prices typed in
  power: number | null; // it usually pays fair_odds ** power; null = too few prices
  typical_odds: number | null; // when the fair odds are the ones of the family
}

export interface FamilyComparisonOut {
  family: PriceFamily;
  fair_odds: number | null;
  sites: SitePricesOut[]; // the active ones
  best: number[]; // the sites that pay most; empty = too few prices to say
}

export interface ComparisonOut {
  min_prices: number;
  families: FamilyComparisonOut[];
}

// What the user last wrote or imported about a selection on one site.
export interface TypedPriceOut {
  bookmaker_id: number;
  odds: number | null; // null = the site doesn't have the selection
  entered_at: string;
}

// What the market says about a selection (market_check.py).
export interface MarketViewOut {
  // The probability to judge a price with, from at least two other sites. The one without a
  // bookmaker is for a typical price.
  checks: { bookmaker_id: number | null; probability: number; others: number }[];
  probability: number | null; // to compare the model with: one site is enough
  model_is_far: boolean; // more than 5 points
}

export interface SelectionOut {
  market_outcome_id: number;
  market: MarketViewOut;
  prices: TypedPriceOut[]; // only the active sites
  price_family: PriceFamily; // never "ALL"
  family: Family;
  market_category: string;
  market_label: string;
  outcome_label: string;
  probability: number; // final: model and market blended
  usual_probability: number | null; // average in the matches of the league
  model_probability: number | null;
  // Fair market probability. null = no reference odds: "non verificato", no value, no alert.
  market_probability: number | null;
  // The odds that decided the risk level. bookmaker_name is the site of the best price
  // typed in, "Market Average" or "stimata" (no real price, so no value).
  bookmaker_odds: number;
  bookmaker_name: string;
  typical_odds: number; // what bookmakers usually pay
  typical_source: string; // "Market Average" or "stimata"
  fair_odds: number;
  yellow_max_loss: number; // the same for every selection
  reason: "VALUE" | "UNUSUAL" | "ORDINARY"; // why it was chosen, when it was
  value: number | null;
  uncertainty: number;
  confidence: number;
  alert: AlertOut | null;
}

// Odds from min_odds up to, but not including, max_odds (null = no limit).
export interface RiskBandOut {
  risk_level: number;
  min_odds: number;
  max_odds: number | null;
}

export interface MarketOut {
  family: Family;
  label: string;
  reliable: boolean; // false = never chosen automatically
  outcomes: SelectionOut[];
}

// A market with imported prices but no probability of ours.
export interface OtherMarketOut {
  label: string;
  outcomes: { outcome_label: string; prices: TypedPriceOut[] }[];
}

export interface MatchSummaryOut {
  id: number;
  competition_code: string;
  kickoff_utc: string;
  home_team: string;
  away_team: string;
  status: string;
  has_current_analysis: boolean;
}

export interface MatchDetailOut extends MatchSummaryOut {
  analysis_version_id: number | null;
  computed_at: string | null;
  bands: RiskBandOut[];
  markets: MarketOut[];
  other_markets: OtherMarketOut[];
  // market_outcome_ids chosen at each level (first the main selection, then the
  // alternatives), among all the families or inside one.
  choices: Partial<Record<Family | "ALL", number[][]>>;
}

export interface RefreshResultOut {
  match_id: number;
  analysis_version_id: number;
  risk_levels_computed: number;
}

export interface BatchRefreshItemOut {
  match_id: number;
  status: "ok" | "insufficient_data" | "error";
  analysis_version_id: number | null;
  risk_levels_computed: number | null;
  error: string | null;
}

export interface BatchRefreshResultOut {
  total: number;
  succeeded: number;
  insufficient_data: number;
  failed: number;
  results: BatchRefreshItemOut[];
}

export interface OddsOut {
  odds: number | null;
  offered: boolean;
  entered_at: string;
  line: Record<number, MarketViewOut>; // the selections of the same market, which it may have changed
}

export interface RegisterRowOut {
  match_id: number;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  family: Family;
  market_label: string;
  outcome_label: string;
  entered_at: string;
  bookmaker: string; // the one that paid best
  odds: number;
  probability: number;
  value: number;
  grade: Grade;
  verified: boolean; // false = no market average to check the probability against
  check_odds: boolean; // too good to be true: left out of every total
  won: boolean | null; // null = result not known yet
  clv: number | null;
}

export interface RegisterSummaryOut {
  count: number;
  settled: number;
  predicted: number | null; // average probability of the settled ones
  observed: number | null; // share of them that won
  profit: number;
  roi: number | null;
  roi_interval: [number, number] | null;
  clv: number | null;
  clv_interval: [number, number] | null;
}

export interface FamilySummaryOut {
  family: Family;
  everything: RegisterSummaryOut;
  with_advantage: RegisterSummaryOut; // seen by the market or by the model only
}

// A slip saved as a simulated bet: it never changes, only its result is read again.
export interface SlipLegOut {
  match_id: number;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  family: Family;
  market_label: string;
  outcome_label: string;
  odds: number;
  odds_source: string; // the name of a site, or as in SelectionOut.typical_source
  probability: number;
  value: number;
  grade: Grade;
  verified: boolean | null; // null = not known
  played: boolean;
  won: boolean | null; // null = result not known
}

export interface SavedSlipOut {
  id: number;
  saved_at: string;
  stake: number;
  bookmaker: string | null; // null = all its prices were the typical ones
  odds: number;
  probability: number;
  value: number;
  legs: SlipLegOut[];
  won: boolean | null; // null = waiting for results
  profit: number | null;
}

export interface SavedSlipsOut {
  slips: SavedSlipOut[];
  settled: number;
  staked: number; // on the settled ones
  profit: number;
}

export interface RegisterOut {
  rows: RegisterRowOut[];
  grades: Record<Grade, RegisterSummaryOut>;
  everything: RegisterSummaryOut;
  families: FamilySummaryOut[];
}
