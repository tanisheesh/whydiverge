import { type Control, demoSource } from "@/lib/demo";

const CAUSES: readonly { line: number; control: Control; what: string }[] = [
  { line: 10, control: "hashseed", what: "order of a set" },
  { line: 13, control: "clock", what: "clock read" },
];

export function SourceListing({ held }: { held: Record<Control, boolean> }) {
  const loose = new Set(CAUSES.filter(({ control }) => !held[control]).map(({ line }) => line));
  return (
    <div className="flex min-w-0 flex-col">
      <pre
        tabIndex={0}
        role="region"
        aria-label="Source of examples/orders.py"
        className="overflow-x-auto py-3 font-mono text-[13px] leading-6"
      >
        <code className="block w-max min-w-full">
          {demoSource.map((text, index) => {
            const line = index + 1;
            return (
              <span
                key={line}
                className={`block border-l-2 pr-4 ${
                  loose.has(line) ? "border-accent bg-accent-wash" : "border-transparent"
                }`}
              >
                <span
                  aria-hidden="true"
                  className="inline-block w-10 pr-3 text-right text-quiet select-none"
                >
                  {line}
                </span>
                {text}
                {"\n"}
              </span>
            );
          })}
        </code>
      </pre>
      <ul className="mt-auto border-t border-line px-4 py-3 text-sm leading-6 text-quiet">
        {CAUSES.map(({ line, control, what }) => (
          <li key={line}>
            Line {line}, {what}:{" "}
            <span className={held[control] ? "" : "font-medium text-accent"}>
              {held[control] ? "held fixed" : "changes between runs"}
            </span>
          </li>
        ))}
        <li>Lines 5 and 16 also read the clock, but no output depends on them</li>
      </ul>
    </div>
  );
}
