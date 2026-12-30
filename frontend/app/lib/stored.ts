import { useCallback, useEffect, useState } from "react";
import type { FamilyFilter } from "./choices";

// One selection of a match, as put in the slip.
export interface SlipPick {
  matchId: number;
  outcomeId: number; // market_outcome_id
}

// What the user has set on the table and in the slip. The browser keeps it, so it is
// still there after a reload, a visit to another page or a restart of the program.
export interface TableState {
  family: FamilyFilter;
  groupRisk: number;
  perMatchRisk: Record<number, number>;
  slipSize: number;
  slipPicks: SlipPick[] | null; // what the user has picked; null = automatic choice
  slipRemoved: number[];
  stake: string; // as typed
}

export const DEFAULT_SLIP_SIZE = 3;

const KEY = "porvabet.table";
const INITIAL: TableState = {
  family: "ALL",
  groupRisk: 5,
  perMatchRisk: {},
  slipSize: DEFAULT_SLIP_SIZE,
  slipPicks: null,
  slipRemoved: [],
  stake: "10",
};

export type ChangeTable = (change: Partial<TableState>) => void;

// `ready` is false until the browser's copy has been read.
export function useTableState(): { state: TableState; change: ChangeTable; ready: boolean } {
  const [state, setState] = useState(INITIAL);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    try {
      setState({ ...INITIAL, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") });
    } catch {
      // Unreadable copy: start again from the initial values.
    }
    setReady(true);
  }, []);

  useEffect(() => {
    if (ready) localStorage.setItem(KEY, JSON.stringify(state));
  }, [ready, state]);

  const change = useCallback<ChangeTable>((part) => setState((prev) => ({ ...prev, ...part })), []);
  return { state, change, ready };
}
