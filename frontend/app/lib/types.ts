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

export interface SelectionOut {
  market_outcome_id: number;
  eplay24_odds: number | null; // last price typed in by the user
  eplay24_entered_at: string | null;
  market_category: string;
  market_label: string;
  outcome_label: string;
  probability: number; // final: model and market blended
  model_probability: number | null;
  // Fair market probability. null = no reference odds: "non verificato", no value, no alert.
  market_probability: number | null;
  // null ("n/d") when no market anywhere has a real quote for this outcome —
  // the risk ladder still shows the row (probability/fair_odds always
  // present), it just never fabricates a price. See VERIFICATION_LOG.md.
  bookmaker_odds: number | null;
  bookmaker_name: string | null;
  fair_odds: number;
  value: number | null;
  uncertainty: number;
  confidence: number;
  rationale: string;
  alert: AlertOut | null;
}

export interface RiskLevelOut {
  risk_level: number;
  main: SelectionOut;
  alternatives: SelectionOut[];
}

export interface NoOddsEstimateOut {
  market_category: string;
  market_label: string;
  outcome_label: string;
  line: number | null;
  probability: number;
  fair_odds: number;
  note: string;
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
  risk_levels: RiskLevelOut[];
  additional_estimates: NoOddsEstimateOut[];
}

export interface MatchTableRowOut {
  id: number;
  kickoff_utc: string;
  home_team: string;
  away_team: string;
  risk_level: number;
  selection: SelectionOut;
  info: string;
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

export interface Eplay24OddsOut {
  odds: number | null;
  entered_at: string;
}

export interface RegisterRowOut {
  match_id: number;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  market_label: string;
  outcome_label: string;
  entered_at: string;
  odds: number;
  probability: number;
  value: number | null; // null = not verified
  check_odds: boolean;
  is_bet: boolean;
  won: boolean | null; // null = not played yet
  clv: number | null;
}

export interface RegisterSummaryOut {
  count: number;
  settled: number;
  profit: number;
  roi: number | null;
  roi_interval: [number, number] | null;
  clv: number | null;
  clv_interval: [number, number] | null;
}

export interface RegisterOut {
  rows: RegisterRowOut[];
  bets: RegisterSummaryOut;
  everything: RegisterSummaryOut;
}
