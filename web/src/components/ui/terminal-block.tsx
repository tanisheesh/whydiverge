import { CopyButton } from "@/components/ui/copy-button";

interface TerminalBlockProps {
  label: string;
  commands: readonly string[];
  output?: readonly string[];
}

export function TerminalBlock({ label, commands, output = [] }: TerminalBlockProps) {
  return (
    <div className="overflow-hidden rounded-md border border-line bg-panel">
      <div className="flex items-center justify-between gap-4 border-b border-line py-1 pr-1 pl-4">
        <span className="text-sm text-quiet">{label}</span>
        <CopyButton text={commands.join("\n")} />
      </div>
      <pre
        tabIndex={0}
        role="region"
        aria-label={label}
        className="overflow-x-auto p-4 font-mono text-[13px] leading-6"
      >
        {commands.map((command) => (
          <span key={command} className="block font-medium">
            <span aria-hidden="true" className="text-accent select-none">
              ${" "}
            </span>
            {command}
          </span>
        ))}
        {output.length > 0 ? (
          <span className="mt-3 block text-quiet">{output.join("\n")}</span>
        ) : null}
      </pre>
    </div>
  );
}
