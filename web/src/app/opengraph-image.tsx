import { ImageResponse } from "next/og";
import { SITE_NAME, SITE_URL, TAGLINE } from "@/lib/site";

export const alt = `${SITE_NAME}: ${TAGLINE}`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const ACCENT = "#F2A14A";
const ROWS = [
  { a: "pack coffee", b: "pack coffee", same: true },
  { a: "shift late", b: "shift early", same: false },
];

export default function OpengraphImage() {
  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: "64px 80px",
        backgroundColor: "#111417",
        color: "#E7EAEE",
      }}
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
        <div style={{ display: "flex", fontSize: 34, color: ACCENT }}>{SITE_NAME}</div>
        <div style={{ display: "flex", fontSize: 68, lineHeight: 1.1, letterSpacing: -2 }}>
          {TAGLINE}
        </div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", fontSize: 34 }}>
        {ROWS.map((row) => (
          <div
            key={row.a}
            style={{
              display: "flex",
              padding: "16px 24px",
              borderTop: "1px solid #30363D",
              backgroundColor: row.same ? "#191D21" : "#33240F",
            }}
          >
            <div style={{ display: "flex", width: 440 }}>{row.a}</div>
            <div style={{ display: "flex", width: 120, color: row.same ? "#A2AAB5" : ACCENT }}>
              {row.same ? "=" : "≠"}
            </div>
            <div style={{ display: "flex" }}>{row.b}</div>
          </div>
        ))}
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 26 }}>
        <div style={{ display: "flex", color: ACCENT }}>{new URL(SITE_URL).host}</div>
        <div style={{ display: "flex", color: "#A2AAB5" }}>by Tanish Poddar</div>
      </div>
    </div>,
    size,
  );
}
