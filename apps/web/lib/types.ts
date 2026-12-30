export type Scope = {
  supplier_id: string;
  item_id: string;
  packaging_version: string;
  shipment_ref: string;
  destination: string;
  delivery_date: string;
};
export type Receipt = {
  event_id: string;
  source_id: string;
  quantity: string | null;
  unit: string;
  semantics: string;
  movement: string;
  accepted: string | null;
  rejected: string | null;
  granularity: string;
  shipment_ref: string;
  destination: string;
  item_id: string;
  reviewed: boolean;
};
export type Fields = {
  scope: Scope;
  dispatched: string | null;
  dispatch_unit: string;
  dispatch_source_id: string;
  receipts: Receipt[];
  fields_reviewed: boolean;
};
export type Doc = {
  id: string;
  version: string;
  filename: string;
  mime: string;
  kind: string;
  state: string;
  text: string;
  digest: string;
  fields: Record<string, unknown>;
  anchors: {
    anchor: string;
    quote: string;
    row?: number;
    page?: number;
    bbox?: number[];
  }[];
  warning?: string;
  error?: string;
};
export type Fact = {
  fact_id: string;
  canonical_revision: number;
  status: string;
  supplier_id: string;
  item_id: string;
  packaging_version: string;
  from_unit: string;
  to_unit: string;
  factor: string;
  valid_from: string;
  valid_until: string | null;
  source_document_version: string;
  source_anchor: string;
  scope_description: string;
  approved_by?: string;
  approved_at?: string;
  publication?: { mode: string; id: string };
  context_origin?: string;
  approval_id?: string;
};
export type Finding = {
  id: string;
  type: string;
  summary: string;
  source_ids: string[];
  rule_version: string;
};
export type Result = {
  status: string;
  base_unit: string;
  dispatched: string | null;
  received: string | null;
  difference: string | null;
  findings: Finding[];
  used_fact_ids: string[];
  memories: Fact[];
  unresolved: string[];
  rejected_memories: { fact_id: string; reason: string }[];
  context_state: string;
  session_id: string;
  agents: {
    role: string;
    status: string;
    output: { summary: string } | null;
    usage: { mode: string } | null;
  }[];
};
export type Case = {
  id: string;
  reference: string;
  title: string;
  revision: number;
  state: string;
  authority: string;
  fields: Fields;
  result: Result | null;
  approval: {
    snapshot_id: string;
    revision: number;
    approved_by: string;
  } | null;
  sources: Doc[];
  source_count?: number;
  snapshots: { id: string; revision: number; created_at: string }[];
  jobs: {
    id: string;
    kind: string;
    status: string;
    attempts: number;
    message?: string;
  }[];
};
export type User = {
  id: string;
  name: string;
  role: "reviewer" | "approver";
  workspace_id: string;
};
export type Session = {
  user: User | null;
  csrf: string | null;
  context_mode: string;
  agent_mode: string;
  timezone: string;
  currency: string;
  demo_only: boolean;
  hosted_demo?: boolean;
};
