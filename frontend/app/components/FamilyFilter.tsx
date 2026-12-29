import { FAMILIES, type FamilyFilter as Filter } from "../lib/choices";

export default function FamilyFilter({ value, onChange }: { value: Filter; onChange: (value: Filter) => void }) {
  return (
    <div className="family-filter" role="group" aria-label="Tipo di mercato">
      {[{ family: "ALL" as Filter, name: "Tutti" }, ...FAMILIES].map(({ family, name }) => (
        <button key={family} aria-pressed={value === family} onClick={() => onChange(family)}>
          {name}
        </button>
      ))}
    </div>
  );
}
