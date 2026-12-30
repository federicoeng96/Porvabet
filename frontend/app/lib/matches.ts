import { useCallback, useEffect, useState } from "react";
import { getMatchDetail, listFixtures } from "./api";
import type { MatchDetailOut } from "./types";

// The analyzed matches that have not started, by kickoff.
export function useUpcomingMatches() {
  const [matches, setMatches] = useState<MatchDetailOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const fixtures = await listFixtures();
      const analyzed = fixtures.filter((f) => f.has_current_analysis);
      const details = await Promise.all(analyzed.map((f) => getMatchDetail(f.id)));
      details.sort((a, b) => a.kickoff_utc.localeCompare(b.kickoff_utc) || a.id - b.id);
      // Pre-match only: a match under way is no longer something to bet on.
      setMatches(details.filter((d) => new Date(d.kickoff_utc).getTime() > Date.now()));
    } catch (e) {
      setError(
        `Il motore di Porvabet non risponde (${(e as Error).message}). Chiudi il sito e riavvialo ` +
          "con un doppio clic su Porvabet.cmd."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  return { matches, loading, error, reload };
}
