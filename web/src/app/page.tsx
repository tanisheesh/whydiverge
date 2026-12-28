import type { Metadata } from "next";
import { DemoVideo } from "@/components/features/demo-video";
import { ProjectPosts } from "@/components/features/project-posts";
import { ResultsTable } from "@/components/features/results-table";
import { RunDemo } from "@/components/features/run-demo";
import { ButtonLink } from "@/components/ui/button-link";
import { Section } from "@/components/ui/section";
import { TerminalBlock } from "@/components/ui/terminal-block";
import {
  ATTRIBUTE_COMMAND,
  ATTRIBUTE_OUTPUT,
  CONTROLS,
  INSTALL_COMMANDS,
  LIMITS,
  PYSYNCOBJ,
  REAL_PROJECTS,
  STEPS,
} from "@/data/content";
import { REPO_URL, TAGLINE, docUrl } from "@/lib/site";
import { homeJsonLd } from "@/lib/structured-data";

export const metadata: Metadata = { alternates: { canonical: "/" } };

const TEXT_LINK = "text-ink underline decoration-accent decoration-1 underline-offset-4";

export default function HomePage() {
  return (
    <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-5">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(homeJsonLd).replace(/</g, "\\u003c") }}
      />

      <div className="pt-14 pb-10 sm:pt-20">
        <h1 className="max-w-3xl text-4xl leading-[1.1] font-semibold tracking-tight sm:text-5xl">
          {TAGLINE}
        </h1>
        <p className="mt-6 max-w-2xl text-lg leading-8 text-quiet">
          A test passes, fails, and passes again. whydiverge runs your program many times, holds the
          clock, random numbers, hash seeds and threads fixed, and names the ones that matter, down
          to the line where it can. You do not change your code.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <ButtonLink href="#install">Install it</ButtonLink>
          <ButtonLink href={REPO_URL} variant="secondary">
            Source on GitHub
          </ButtonLink>
        </div>
      </div>

      <section aria-labelledby="demo" className="pb-14 sm:pb-20">
        <h2 id="demo" className="text-lg font-semibold">
          Which lines make these runs differ?
        </h2>
        <p className="mt-1 mb-5 max-w-2xl leading-7 text-quiet">
          Hold one source, then the other. Only with both held do all recorded pairs agree.
        </p>
        <RunDemo />
      </section>

      <Section
        id="output"
        title="What does whydiverge print?"
        intro="A set of causes in which each one is needed, the lines behind each cause, and one example of what changed. This is the output for the program above, shortened."
      >
        <TerminalBlock
          label="Output of attribute"
          commands={[ATTRIBUTE_COMMAND]}
          output={ATTRIBUTE_OUTPUT}
        />
      </Section>

      <Section id="method" title="How does it find the cause?">
        <ol className="grid gap-x-12 gap-y-8 sm:grid-cols-2">
          {STEPS.map(({ title, text }, index) => (
            <li key={title}>
              <h3 className="font-semibold">
                <span className="mr-2 font-mono text-accent">{index + 1}</span>
                {title}
              </h3>
              <p className="mt-2 leading-7 text-quiet">{text}</p>
            </li>
          ))}
        </ol>
      </Section>

      <Section
        id="controls"
        title="Which sources can it hold fixed?"
        intro="Seven. Each one is a thin patch on what your program already calls, so real threads and sockets stay in use."
      >
        <dl className="border-t border-line">
          {CONTROLS.map(({ name, effect }) => (
            <div key={name} className="grid border-b border-line py-3 sm:grid-cols-[10rem_1fr]">
              <dt className="font-mono font-medium">{name}</dt>
              <dd className="leading-7 text-quiet">{effect}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section
        id="results"
        title="How well does it work?"
        intro="A scan of the code also reports many harmless lines. Testing them by experiment removes nearly all of those."
      >
        <ResultsTable />
        <p className="mt-6 max-w-2xl leading-7 text-quiet">
          The benchmark was written together with the tool, so these numbers are not a forecast for
          other programs. It was also run on {REAL_PROJECTS.length} real projects:{" "}
          {REAL_PROJECTS.join(", ")}. With all controls on, the output of none of them differed in
          29 pairs of runs. On PySyncObj, a Raft library, the output differed in{" "}
          {PYSYNCOBJ.outputUntraced} pairs of runs on Windows. With all controls on, it differed in{" "}
          {PYSYNCOBJ.outputControlled}. The control flow still differed in{" "}
          {PYSYNCOBJ.flowControlled} pairs, and the tool reports that part as unexplained.{" "}
          <a href={docUrl("docs/RESULTS.md")} className={TEXT_LINK}>
            All tables
          </a>
        </p>
      </Section>

      <Section id="limits" title="What can it not do?">
        <ul className="max-w-3xl border-t border-line">
          {LIMITS.map((limit) => (
            <li key={limit} className="border-b border-line py-3 leading-7">
              {limit}
            </li>
          ))}
        </ul>
      </Section>

      <Section
        id="install"
        title="How do I run it?"
        intro={
          <>
            You need Python 3.12 or newer and{" "}
            <a href="https://docs.astral.sh/uv/" className={TEXT_LINK}>
              uv
            </a>
            . The first line installs whydiverge from GitHub, once. The second one runs your
            program. There are no accounts or keys.
          </>
        }
      >
        <TerminalBlock label="Install and run" commands={INSTALL_COMMANDS} />
        <p className="mt-6 leading-7 text-quiet">
          Put the command that starts your program after{" "}
          <code className="font-mono text-ink">--</code>. If it needs other packages, activate its
          environment first. The{" "}
          <a href={docUrl("docs/USAGE.md")} className={TEXT_LINK}>
            usage guide
          </a>{" "}
          lists every option, and the program above is in the repository as{" "}
          <a href={docUrl("examples/orders.py")} className={TEXT_LINK}>
            examples/orders.py
          </a>
          .
        </p>
      </Section>

      <DemoVideo />
      <ProjectPosts />
    </main>
  );
}
