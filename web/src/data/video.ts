/** The demo video. Its files are in web/public, and it starts to load only when someone plays it. */
export const VIDEO = {
  page: "/video",
  src: "/whydiverge-demo.mp4",
  poster: "/whydiverge-demo.jpg",
  title: "whydiverge in 23 seconds",
  description:
    "Two runs of the same program print different lines. One command names the two causes, a clock read and the order of a set, with their lines in the code. The measured results follow.",
  uploaded: "2026-12-27",
  duration: "PT23S",
} as const;

/** What the video shows, for people and crawlers that cannot watch it. */
export const VIDEO_SCENES = [
  "The same program, examples/orders.py, runs twice. The first line and the last line of its output differ.",
  "One command, whydiverge attribute, compares pairs of runs without controls. Then it holds inputs such as the clock and the hash seed fixed.",
  "It names two causes with their lines: a clock read in line 13, and the order of a set, which follows the hash seed, in line 10.",
  "The measured results on 52 benchmark programs and six real projects follow.",
] as const;
