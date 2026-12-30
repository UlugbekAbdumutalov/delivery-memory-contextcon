"""Pure deterministic rules. No model arithmetic or semantic matching."""
from datetime import date
from decimal import Decimal, localcontext

RULE_VERSION = 'quantity/1.0'

def fmt(n): return format(n, 'f')

def eligible(fact, scope, workspace, source_versions):
    if fact.get('workspace_id') != workspace: return 'workspace mismatch'
    if fact.get('status') not in ('approved_local', 'published'): return 'not currently approved'
    if not fact.get('approval_id'): return 'approval missing'
    for key in ('supplier_id', 'item_id', 'packaging_version'):
        if fact.get(key) != scope.get(key): return f'{key} mismatch'
    day = date.fromisoformat(str(scope['delivery_date']))
    if day < date.fromisoformat(fact['valid_from']): return 'not yet valid'
    if fact.get('valid_until') and day > date.fromisoformat(fact['valid_until']): return 'expired'
    if fact.get('source_document_version') not in source_versions: return 'source revision unavailable'
    return None

def reconcile(fields, facts, workspace, source_versions):
    with localcontext() as ctx:
        ctx.prec = 60
        return _reconcile(fields, facts, workspace, source_versions)

def _reconcile(fields, facts, workspace, source_versions):
    scope = fields['scope']; findings = []; used = []; rejected = []
    def finding(kind, message, sources=None, **extra):
        findings.append(dict(id=f'F{len(findings)+1:02}', type=kind, summary=message,
                             source_ids=sources or [], rule_version=RULE_VERSION, **extra))
    usable = []
    for fact in facts:
        reason = eligible(fact, scope, workspace, source_versions)
        if reason: rejected.append(dict(fact_id=fact['fact_id'], reason=reason))
        else: usable.append(fact)
    base = fields['dispatch_unit']
    def convert(value, unit):
        if value is None: return None
        quantity = Decimal(value)
        if unit == base: return quantity
        choices = []
        for f in usable:
            if f['from_unit'] == unit and f['to_unit'] == base:
                choices.append((quantity * Decimal(f['factor']), f))
            elif f['to_unit'] == unit and f['from_unit'] == base:
                # Compare in the finer unit instead to avoid recurring decimal division.
                choices.append((quantity / Decimal(f['factor']), f))
        if not choices:
            finding('unknown_unit_conversion', f'No approved {unit}-to-{base} mapping for this supplier, item, packaging and date.')
            return None
        if len(choices) > 1:
            finding('conflicting_approved_fact', 'Multiple approved mappings apply. A reviewer must resolve the conflict.')
            return None
        result, f = choices[0]
        if f['fact_id'] not in used: used.append(f['fact_id'])
        return result
    # Prefer the conversion destination for exact multiplication of case -> each.
    applicable = [f for f in usable if f['from_unit'] == base]
    if len(applicable) == 1: base = applicable[0]['to_unit']
    if not fields.get('fields_reviewed'):
        finding('unreviewed_fields', 'Confirm extracted fields, shipment links and receipt semantics before comparing.')
    dispatched = convert(fields.get('dispatched'), fields['dispatch_unit'])
    if fields.get('dispatched') is None: finding('unknown_dispatched', 'Dispatched quantity is unknown.')
    receipts = fields.get('receipts', [])
    if not receipts: finding('missing_receipt', 'No physical receipt evidence is linked.')
    total = Decimal(0); seen = set(); counted = 0; returns = []
    for r in receipts:
        sources = [r['source_id']]
        if r['event_id'] in seen:
            finding('duplicate_receipt', 'Repeated receipt event excluded from totals.', sources); continue
        seen.add(r['event_id'])
        if not r.get('reviewed'):
            finding('unreviewed_fields', 'Receipt fields require human confirmation.', sources)
        if any(r.get(k) != scope[k] for k in ('shipment_ref', 'destination', 'item_id')):
            finding('ambiguous_document_match', 'Receipt shipment, destination or item does not match.', sources); continue
        if r.get('granularity') != 'item':
            finding('unmatched_line', 'Container-level signature does not establish SKU quantities.', sources); continue
        if r.get('semantics') != 'incremental':
            finding('ambiguous_receipt_semantics', 'Only verified incremental receipt events can be added.', sources); continue
        value = convert(r.get('quantity'), r['unit'])
        if value is None:
            if r.get('quantity') is None: finding('unknown_received', 'Physical receipt quantity is unknown.', sources)
            continue
        if r.get('movement') == 'return':
            returns.append(dict(event_id=r['event_id'], quantity=fmt(value), unit=base))
            finding('documented_return', 'Return movement is separate from physical receipt totals.', sources); continue
        # Quantity is total physical receipt; accepted/rejected are subsets, never added.
        if r.get('rejected') is not None and Decimal(r['rejected']) > 0:
            finding('documented_rejection', f"{r['rejected']} {r['unit']} recorded as rejected, within physical receipt.", sources)
        if r.get('accepted') is not None and r.get('rejected') is not None:
            if Decimal(r['accepted']) + Decimal(r['rejected']) != Decimal(r['quantity']):
                finding('ambiguous_receipt_semantics', 'Accepted plus rejected does not equal physical receipt.', sources); continue
        elif r.get('rejected') is not None and Decimal(r['rejected']) > Decimal(r['quantity']):
            finding('ambiguous_receipt_semantics', 'Rejected subset exceeds physical receipt.', sources); continue
        total += value; counted += 1
    informational = {'duplicate_receipt', 'documented_rejection', 'documented_return'}
    unresolved = [f for f in findings if f['type'] not in informational]
    comparable = not unresolved and dispatched is not None and counted > 0
    difference = dispatched - total if comparable else None
    if comparable:
        kind = 'quantity_difference' if difference > 0 else 'overage' if difference < 0 else 'balanced'
        finding(kind, f'{fmt(dispatched)} − {fmt(total)} = {fmt(difference)} {base}. Recorded quantities only; no liability determination.',
                [fields['dispatch_source_id']] + [r['source_id'] for r in receipts],
                dispatched=fmt(dispatched), received=fmt(total), difference=fmt(difference), unit=base)
    return dict(status='resolved' if comparable else 'insufficient_evidence', base_unit=base,
                dispatched=fmt(dispatched) if dispatched is not None else None,
                received=fmt(total) if counted else None, difference=fmt(difference) if difference is not None else None,
                finding_ids=[f['id'] for f in findings], findings=findings,
                used_fact_ids=used if comparable else [], rejected_memories=rejected,
                unresolved=[f['summary'] for f in unresolved], returns=returns, rule_version=RULE_VERSION)
