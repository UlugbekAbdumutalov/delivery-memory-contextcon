import Link from "next/link";

export const metadata = {
  title: "Delivery Memory | Recorded walkthrough",
  description:
    "A 90-second recorded walkthrough of source review, scoped fixture memory and packet approval.",
};

export default function DemoVideo() {
  return (
    <main style={{ maxWidth: 1120, margin: "0 auto", padding: "48px 24px" }}>
      <span className="eyebrow">DELIVERY MEMORY / RECORDED WALKTHROUGH</span>
      <h1 style={{ fontSize: "clamp(30px, 5vw, 48px)", margin: "20px 0 16px" }}>
        Check what was sent. See what arrived.
      </h1>
      <p style={{ color: "#b9b2c9", maxWidth: 840, lineHeight: 1.7 }}>
        A 90-second silent recording of the real hosted app, with explanatory
        captions. Follow a packaging question from source review to an approved
        packet, then see a different supplier&apos;s rule rejected.
      </p>
      <video
        controls
        preload="metadata"
        poster="/demo-poster.png"
        width="1440"
        height="1000"
        style={{
          width: "100%",
          height: "auto",
          margin: "24px 0",
          borderRadius: 12,
          border: "1px solid #353040",
          background: "#0a090e",
        }}
      >
        <source src="/demo.webm" type="video/webm" />
        <track kind="captions" src="/demo.vtt" srcLang="en" label="English" />
        Your browser can{" "}
        <a href="/demo.webm">download the recorded walkthrough</a>.
      </video>
      <p style={{ color: "#f4ca80", lineHeight: 1.7 }}>
        Fictional data and persistent fixture memory. Live Meko integration and
        live model behavior remain unverified.
      </p>
      <div
        style={{ display: "flex", gap: 16, flexWrap: "wrap", marginTop: 24 }}
      >
        <Link className="btn primary" href="/">
          Open the interactive demo
        </Link>
        <a
          className="btn"
          href="https://github.com/UlugbekAbdumutalov/delivery-memory-contextcon"
        >
          View the source
        </a>
      </div>
    </main>
  );
}
