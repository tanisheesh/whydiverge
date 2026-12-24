import type { ReactNode } from "react";

interface SectionProps {
  id: string;
  title: string;
  intro?: ReactNode;
  children: ReactNode;
}

export function Section({ id, title, intro, children }: SectionProps) {
  return (
    <section aria-labelledby={id} className="border-t border-line py-14 sm:py-20">
      <h2 id={id} className="text-2xl font-semibold tracking-tight sm:text-3xl">
        {title}
      </h2>
      {intro ? <p className="mt-4 max-w-2xl leading-7 text-quiet">{intro}</p> : null}
      <div className="mt-8">{children}</div>
    </section>
  );
}
