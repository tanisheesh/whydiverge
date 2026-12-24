import type { RunPair } from "@/lib/demo";

interface RunComparisonProps {
  pair: RunPair;
  differsAt: number;
}

const GRID = "grid grid-cols-[1fr_2rem_1fr] items-stretch";

/** Two lanes that share one rail until the first line that differs. */
export function RunComparison({ pair, differsAt }: RunComparisonProps) {
  const rows = Array.from({ length: Math.max(pair.a.length, pair.b.length) }, (_, row) => row);
  return (
    <div role="table" aria-label="Output of two runs" className="font-mono text-[13px]">
      <div role="row" className={`${GRID} border-b border-line px-4 text-quiet`}>
        <span role="columnheader" className="py-2">
          Run A
        </span>
        <span role="columnheader" className="py-2 text-center">
          <span className="sr-only">Same or different</span>
        </span>
        <span role="columnheader" className="py-2 pl-3">
          Run B
        </span>
      </div>
      <div role="rowgroup" className="py-2">
        {rows.map((row) => {
          const same = pair.a[row] === pair.b[row];
          return (
            <div
              key={row}
              role="row"
              className={`${GRID} px-4 ${row === differsAt ? "bg-accent-wash" : ""}`}
            >
              <span role="cell" className="py-1.5">
                {pair.a[row]}
              </span>
              <span role="cell" className="relative">
                <Rail split={differsAt !== -1 && row >= differsAt} starts={row === differsAt} />
                <span className="sr-only">{same ? "same" : "different"}</span>
              </span>
              <span role="cell" className="py-1.5 pl-3">
                {pair.b[row]}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function Rail({ split, starts }: { split: boolean; starts: boolean }) {
  const left = starts ? "M16 0 C16 20 6 12 6 32" : "M6 0 V32";
  const right = starts ? "M16 0 C16 20 26 12 26 32" : "M26 0 V32";
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 32 32"
      preserveAspectRatio="none"
      className="absolute inset-0 size-full"
      fill="none"
      strokeWidth="2"
    >
      {split ? (
        <g className="stroke-accent">
          <path d={left} vectorEffect="non-scaling-stroke" />
          <path d={right} vectorEffect="non-scaling-stroke" />
        </g>
      ) : (
        <path d="M16 0 V32" className="stroke-quiet" vectorEffect="non-scaling-stroke" />
      )}
    </svg>
  );
}
