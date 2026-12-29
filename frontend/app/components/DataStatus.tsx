"use client";

import { useEffect, useState } from "react";
import { getDataStatus } from "../lib/api";
import { formatDateTime } from "../lib/format";
import type { DataStatusOut } from "../lib/types";

export default function DataStatus() {
  const [status, setStatus] = useState<DataStatusOut | null>(null);

  useEffect(() => {
    // An unreachable backend is already reported by the page itself.
    getDataStatus().then(setStatus, () => setStatus(null));
  }, []);

  if (!status) return null;
  return (
    <div className={status.warnings.length > 0 ? "data-status data-status-old" : "data-status"}>
      <div>
        Risultati aggiornati: <strong>{formatDateTime(status.results_updated_at)}</strong> · Quote
        aggiornate: <strong>{formatDateTime(status.odds_updated_at)}</strong> · Prossime partite con
        quote: {status.upcoming_with_odds} su {status.upcoming_matches}
      </div>
      {status.warnings.map((warning) => (
        <div key={warning}>⚠️ {warning}</div>
      ))}
    </div>
  );
}
