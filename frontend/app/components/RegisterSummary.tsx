import { decimal, percent } from "../lib/format";
import type { RegisterSummaryOut } from "../lib/types";

export function withInterval(value: number | null, interval: [number, number] | null): string {
  if (value === null) return "–";
  return interval ? `${percent(value)} (da ${percent(interval[0])} a ${percent(interval[1])})` : percent(value);
}

export function SummaryRow({
  label,
  className,
  summary,
}: {
  label: string;
  className?: string;
  summary: RegisterSummaryOut;
}) {
  return (
    <tr>
      <td className={className}>{label}</td>
      <td>{summary.count}</td>
      <td>{summary.settled}</td>
      <td>{summary.predicted !== null ? percent(summary.predicted) : "–"}</td>
      <td>{summary.observed !== null ? percent(summary.observed) : "–"}</td>
      <td>{decimal(summary.profit)}</td>
      <td>{withInterval(summary.roi, summary.roi_interval)}</td>
      <td>{withInterval(summary.clv, summary.clv_interval)}</td>
    </tr>
  );
}
