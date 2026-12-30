"use client";

import { type ReactNode, useId } from "react";

// A button that opens a small box. The browser itself closes it with Esc or a click outside.
export default function Popover({
  label,
  name,
  className,
  children,
}: {
  label: string;
  name: string; // what the button does, for screen readers
  className: string;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <>
      <button type="button" className={className} aria-label={name} title={name} popoverTarget={id}>
        {label}
      </button>
      <div id={id} popover="auto" className="popover">
        {children}
        <button type="button" className="refresh-btn" popoverTarget={id} popoverTargetAction="hide">
          Chiudi
        </button>
      </div>
    </>
  );
}
