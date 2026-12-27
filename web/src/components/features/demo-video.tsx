import { Section } from "@/components/ui/section";
import { VIDEO } from "@/data/video";

export function DemoVideo() {
  return (
    <Section id="video" title="Want the short version?" intro={VIDEO.description}>
      <video
        controls
        playsInline
        preload="none"
        poster={VIDEO.poster}
        aria-label={VIDEO.title}
        className="aspect-video w-full rounded-md border border-line"
      >
        <source src={VIDEO.src} type="video/mp4" />
      </video>
      <p className="mt-3 text-sm leading-6 text-quiet">
        No speech, only music: Sascha Ende, ende.app (CC BY 4.0).
      </p>
    </Section>
  );
}
