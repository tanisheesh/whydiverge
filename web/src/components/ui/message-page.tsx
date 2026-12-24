import type { ReactNode } from "react";

interface MessagePageProps {
  label: string;
  title: string;
  text: string;
  children: ReactNode;
}

export function MessagePage({ label, title, text, children }: MessagePageProps) {
  return (
    <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-5 py-20">
      <p className="font-mono text-sm text-accent">{label}</p>
      <h1 className="mt-3 text-3xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-4 max-w-xl leading-7 text-quiet">{text}</p>
      <div className="mt-8 flex flex-wrap gap-3">{children}</div>
    </main>
  );
}
