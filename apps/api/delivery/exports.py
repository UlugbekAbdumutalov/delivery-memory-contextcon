import io
import json
from html import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

def json_packet(snapshot): return json.dumps(snapshot, indent=2, ensure_ascii=False).encode('utf-8')

def redacted_snapshot(snapshot, terms):
    """Remove exact selected strings from derivative data, not a visual overlay."""
    def clean(value):
        if isinstance(value,str):
            for term in sorted(set(terms), key=len, reverse=True): value=value.replace(term,'[REDACTED]')
            return value
        if isinstance(value,list): return [clean(v) for v in value]
        if isinstance(value,dict): return {k:clean(v) for k,v in value.items()}
        return value
    result=clean(snapshot)
    result['redaction_notice']='Redacted derivative: exact selected strings removed from packet data and generated text. Private originals remain separate. No original document bytes are embedded.'
    return result

def pdf_packet(snapshot):
    buffer=io.BytesIO(); styles=getSampleStyleSheet()
    styles['BodyText'].fontSize=9; styles['BodyText'].leading=13
    story=[]
    def p(value,style='BodyText'):
        story.append(Paragraph(escape(str(value)),styles[style])); story.append(Spacer(1,7))
    p('DELIVERY MEMORY','Title'); p('Evidence review packet','Heading2')
    p(f"{snapshot['case_reference']} · Revision {snapshot['revision']} · {snapshot['prepared_at']}")
    p(snapshot['purpose']); fields=snapshot['fields']; result=snapshot['result']
    if snapshot.get('redaction_notice'): p(snapshot['redaction_notice'])
    p('Shipment','Heading2')
    for key,value in fields['scope'].items(): p(f'{key}: {value}')
    p('Reviewed quantities','Heading2')
    rows=[['Record','Quantity','Unit','Source']]
    rows.append(['Dispatched',fields['dispatched'] if fields['dispatched'] is not None else 'Unknown',fields['dispatch_unit'],fields['dispatch_source_id'][:12]])
    for r in fields['receipts']: rows.append([r['event_id'][:24],r['quantity'] if r['quantity'] is not None else 'Unknown',r['unit'],r['source_id'][:12]])
    table=Table(rows,colWidths=[145,85,70,170],repeatRows=1)
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e2ece8')),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8),('LINEBELOW',(0,0),(-1,-1),0.5,colors.HexColor('#d8d8d2'))]))
    story += [table,Spacer(1,14)]
    p('Deterministic findings','Heading2')
    for f in result['findings']:
        p(f"{f['id']} / {f['type']}: {f['summary']}")
        p('Sources: '+(', '.join(f['source_ids']) or 'Prerequisite check; no source quantity asserted.'))
    p('Approved facts actually used','Heading2')
    if not result['memories']: p('None.')
    for fact in result['memories']:
        p(f"{fact['fact_id']} · revision {fact['canonical_revision']} · {fact['context_origin']}")
        p(f"1 {fact['from_unit']} = {fact['factor']} {fact['to_unit']}. Supplier {fact['supplier_id']}, item {fact['item_id']}, packaging {fact['packaging_version']}.")
        p(f"Source {fact['source_document_version']} / {fact['source_anchor']}. Approved by {fact['approved_by']}. Valid {fact['valid_from']} to {fact.get('valid_until') or 'open end'}.")
    p('Unresolved facts','Heading2')
    for unknown in result['unresolved'] or ['No unresolved comparison prerequisites recorded.']: p(unknown)
    p('Document index and anchors','Heading2')
    for doc in snapshot['documents']:
        p(f"{doc['id']} · version 1 · {doc['filename']} · SHA-256 {doc['digest']}")
        for anchor in doc.get('anchors',[])[:30]: p(f"{anchor['anchor']}: {anchor.get('quote','')}")
    p('Human decision','Heading2'); p(json.dumps(snapshot['human_decision']))
    p('Software versions','Heading2'); p(json.dumps(snapshot['versions']))
    p('Source IDs refer to private originals. This packet does not authenticate signatures or certify admissibility.')
    def footer(canvas,doc):
        canvas.setFont('Helvetica',8); canvas.drawString(40,25,f"{snapshot['case_reference']} · revision {snapshot['revision']} · {doc.page}")
    SimpleDocTemplate(buffer,pagesize=A4,rightMargin=40,leftMargin=40,topMargin=40,bottomMargin=40).build(story,onFirstPage=footer,onLaterPages=footer)
    return buffer.getvalue()
