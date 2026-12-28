import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/button-link";
import { VIDEO, VIDEO_SCENES } from "@/data/video";
import { videoJsonLd } from "@/lib/structured-data";

export const metadata: Metadata = {
  title: "Demo video: why two runs differ",
  description:
    "Watch whydiverge in 23 seconds: two runs of one Python program print different lines, and one command names the clock read and the set order that cause it.",
  alternates: { canonical: VIDEO.page },
};

export default function VideoPage() {
  return (
    <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-5 py-10">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(videoJsonLd).replace(/</g, "\\u003c") }}
      />
      <h1 className="text-3xl font-semibold tracking-tight">{VIDEO.title}</h1>
      <video
        controls
        playsInline
        preload="none"
        poster={VIDEO.poster}
        aria-label={VIDEO.title}
        className="mt-6 aspect-video w-full rounded-md border border-line"
      >
        <source src={VIDEO.src} type="video/mp4" />
      </video>
      <p className="mt-3 text-sm leading-6 text-quiet">
        No speech, only music: Sascha Ende, ende.app (CC BY 4.0).
      </p>
      <section className="mt-10 max-w-2xl">
        <h2 className="text-lg font-semibold">What the video shows</h2>
        <ol className="mt-3 list-decimal space-y-2 pl-5 leading-7 text-quiet">
          {VIDEO_SCENES.map((scene) => (
            <li key={scene}>{scene}</li>
          ))}
        </ol>
      </section>
      <div className="mt-8 flex flex-wrap gap-3">
        <ButtonLink href="/#install">Install whydiverge</ButtonLink>
        <ButtonLink href="/#results" variant="secondary">
          See the results
        </ButtonLink>
      </div>
    </main>
  );
}
