import { ArrowUpRight, FileText, GitBranch, ShieldCheck } from "lucide-react";

export function MemoryGlyph() {
  return (
    <svg viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <path
        d="M6 8h12l8 8-8 8H6V8Z"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <path
        d="M11 13h8M11 18h5M22 5v6M19 8h6"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="square"
      />
    </svg>
  );
}

export function EvidenceGraph() {
  return (
    <div className="evidence-graph" aria-hidden="true">
      <div className="graph-coordinate">DM / CONTEXT MAP</div>
      <svg className="graph-wires" viewBox="0 0 360 224" fill="none">
        <path d="M62 70H144Q160 70 160 86V110H240" />
        <path d="M62 167H144Q160 167 160 151V126H240" />
        <path d="M271 110V47H322" />
        <path d="M271 126V187H322" />
        <path className="graph-wire-active" d="M160 118H240" />
        <circle cx="160" cy="118" r="4" />
        <path
          className="graph-register"
          d="M9 18h8M13 14v8M334 210h8M338 206v8"
        />
      </svg>
      <div className="graph-source graph-dispatch">
        <FileText size={17} />
        <span>DISPATCH</span>
      </div>
      <div className="graph-source graph-receipt">
        <FileText size={17} />
        <span>RECEIPT</span>
      </div>
      <div className="graph-core">
        <MemoryGlyph />
        <span>CONTEXT</span>
      </div>
      <span className="graph-label graph-approve">
        <ShieldCheck size={12} /> Human approval
      </span>
      <span className="graph-label graph-reuse">
        <GitBranch size={12} /> Scoped reuse
      </span>
      <div className="graph-caption">
        <span /> Evidence becomes context.
        <ArrowUpRight size={13} />
      </div>
    </div>
  );
}
