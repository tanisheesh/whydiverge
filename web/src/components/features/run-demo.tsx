"use client";

import { useState } from "react";
import { RunComparison } from "@/components/features/run-comparison";
import { SourceListing } from "@/components/features/source-listing";
import {
  type Control,
  countDiffering,
  demoOrigin,
  firstDifference,
  pairsFor,
  settingKey,
} from "@/lib/demo";

const SWITCHES: readonly { control: Control; effect: string }[] = [
  { control: "clock", effect: "time moves by fixed steps" },
  { control: "hashseed", effect: "PYTHONHASHSEED=0" },
];

export function RunDemo() {
  const [held, setHeld] = useState<Record<Control, boolean>>({ clock: false, hashseed: false });
  const [index, setIndex] = useState(0);

  const pairs = pairsFor(settingKey(held));
  const pair = pairs[index] ?? { a: [], b: [] };
  const differsAt = firstDifference(pair);
  const differing = countDiffering(pairs);

  return (
    <div className="overflow-hidden rounded-md border border-line">
      <fieldset className="flex flex-wrap gap-x-8 border-b border-line bg-panel px-4 py-2">
        <legend className="sr-only">Sources to hold fixed</legend>
        {SWITCHES.map(({ control, effect }) => (
          <label key={control} className="inline-flex min-h-11 cursor-pointer items-center gap-3">
            <input
              type="checkbox"
              checked={held[control]}
              onChange={(event) => setHeld({ ...held, [control]: event.target.checked })}
              className="size-4 accent-accent"
            />
            <span className="text-sm">
              Hold <span className="font-mono font-medium">{control}</span>{" "}
              <span className="text-quiet">({effect})</span>
            </span>
          </label>
        ))}
      </fieldset>

      <div className="grid md:grid-cols-2">
        <SourceListing held={held} />
        <div className="flex min-w-0 flex-col border-t border-line md:border-t-0 md:border-l">
          <RunComparison pair={pair} differsAt={differsAt} />
          <div className="mt-auto border-t border-line px-4 py-3">
            <p aria-live="polite" className="text-sm leading-6">
              <span className="font-medium">
                {differsAt === -1
                  ? "These two runs agree."
                  : `The runs part at output line ${differsAt + 1}.`}
              </span>{" "}
              <span className="text-quiet tabular-nums">
                With this setting, {differing} of {pairs.length} recorded pairs differ.
              </span>
            </p>
            <button
              type="button"
              onClick={() => setIndex((index + 1) % pairs.length)}
              className="mt-2 inline-flex min-h-10 items-center rounded-md border border-line px-3 text-sm font-medium tabular-nums transition-colors hover:bg-panel"
            >
              Show next pair ({index + 1} of {pairs.length})
            </button>
          </div>
        </div>
      </div>

      <p className="border-t border-line bg-panel px-4 py-3 text-[13px] leading-5 text-quiet">
        Recorded from real runs on {demoOrigin.system} with Python {demoOrigin.python}. Nothing runs
        in your browser.
      </p>
    </div>
  );
}
