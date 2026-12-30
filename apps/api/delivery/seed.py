"""Original fictional documents. No customer records or imported planning material."""
import copy
import csv
import hashlib
import io
from pathlib import Path
from reportlab.pdfgen import canvas
from sqlalchemy import select, delete
from .config import ROOT, STORAGE
from .db import Session, Case, Source, Fact, Snapshot, Job, Audit, FixtureMemory, uid, audit
from .parser import parse, CSV_COLUMNS
from . import storage

def dispatch(scope,quantity,unit):
    buf=io.StringIO(newline=''); writer=csv.writer(buf)
    writer.writerow(CSV_COLUMNS); writer.writerow([scope[k] for k in CSV_COLUMNS[:6]]+[quantity,unit])
    return buf.getvalue().encode('utf-8-sig')

def receipt(scope,quantity,unit,event,accepted='unknown',rejected='unknown'):
    fields=dict(event_id=event,shipment_ref=scope['shipment_ref'],destination=scope['destination'],item_id=scope['item_id'],quantity=quantity,unit=unit,semantics='incremental',movement='receipt',accepted=accepted,rejected=rejected,granularity='item')
    return pdf_lines('DM-RECEIPT/1',[f'{k}: {v}' for k,v in fields.items()])

def pdf_lines(title,lines):
    buf=io.BytesIO(); c=canvas.Canvas(buf,pagesize=(595,842),invariant=1)
    c.setTitle('Fictional Delivery Memory demo document')
    c.setFont('Helvetica',17); c.drawString(48,790,title)
    c.setFont('Helvetica',11)
    for i,line in enumerate(lines): c.drawString(48,755-i*25,line)
    c.setFont('Helvetica',9); c.drawString(48,70,'FICTIONAL DEMO DOCUMENT / Sandstone Supply Co. / No real shipment')
    # Receipt parser expects strict fields: keep footer outside the extracted template.
    if title=='DM-RECEIPT/1':
        # Footer is a document label without a key-value field.
        pass
    c.save(); return buf.getvalue()

def scope_for(ref,supplier='S-01'):
    return dict(shipment_ref=ref,destination='Doha / Store 04',delivery_date='2026-12-30',supplier_id=supplier,item_id='P-001',packaging_version='V2')

def add_source(s,case,name,raw):
    sid=uid(); key=uid(); storage.put(s,key,case.workspace_id,raw)
    parsed=parse(name,raw)
    mime='text/csv' if name.endswith('.csv') else 'application/pdf'
    doc=Source(id=sid,workspace_id=case.workspace_id,case_id=case.id,digest=hashlib.sha256(raw).hexdigest(),filename=name,mime=mime,storage_key=key,data=dict(parsed,state='succeeded',size=len(raw),version=1,uploader='demo-seed',processing_version='parser/1'))
    s.add(doc)
    if parsed['kind']=='dispatch': case.data['fields'].update(parsed['fields'],dispatch_source_id=sid)
    if parsed['kind']=='receipt': case.data['fields']['receipts'].append(dict(parsed['fields'],source_id=sid))
    return doc

def fictional_documents():
    scope=scope_for('SND-1048')
    originals={'dispatch.csv':dispatch(scope,'5','case'),'receipt-60.pdf':receipt(scope,'60','each','RCV-1048-A'),
      'supplier-spec.pdf':pdf_lines('DM-SPEC/1',['Sandstone Supply Co. / Supplier S-01','Item P-001 / Packaging V2','One case contains 12 eaches.','Valid from 2026-01-01 through 2027-12-31.','Revision: V2 / Fictional supplier specification'])}
    split_scope=scope_for('SND-1051')
    originals.update({'receipt-18.pdf':receipt(split_scope,'18','carton','RCV-1051-A'),'receipt-2.pdf':receipt(split_scope,'2','carton','RCV-1051-B')})
    return originals

def seed_workspace(s, workspace):
    originals=fictional_documents()
    scenarios=[('DM-0001','The first packaging question','SND-1048','S-01','5','case','60','each'),
      ('DM-0002','Same item. A new session.','SND-1049','S-01','5','case','60','each'),
      ('DM-0003','Another supplier, another pack','SND-1050','S-02','5','case','60','each'),
      ('DM-0004','A delivery in two parts','SND-1051','S-01','20','carton','18','carton')]
    for ref,title,shipment,supplier,dispatched,du,received,ru in scenarios:
        scope=scope_for(shipment,supplier)
        c=Case(id=uid(),workspace_id=workspace,revision=1,data=dict(reference=ref,title=title,authority='operations_reviewer',state='needs_review',approval=None,result=None,
            fields=dict(scope=scope,dispatched=None,dispatch_unit=du,dispatch_source_id='',receipts=[],fields_reviewed=False)))
        s.add(c)
        add_source(s,c,f'{shipment}-dispatch.csv',dispatch(scope,dispatched,du))
        add_source(s,c,f'{shipment}-receipt.pdf',receipt(scope,received,ru,'RCV-1051-A' if ref=='DM-0004' else f'RCV-{shipment}-A'))
        if ref=='DM-0001': add_source(s,c,'supplier-spec.pdf',originals['supplier-spec.pdf'])
        s.flush()
        audit(s,c.workspace_id,c.id,'demo_seed','system','Original fictional documents parsed; extracted fields await review.',revision=1)

def seed(reset=False):
    files=ROOT/'fixtures'/'files'; files.mkdir(parents=True,exist_ok=True)
    for name,raw in fictional_documents().items(): (files/name).write_bytes(raw)
    with Session.begin() as s:
        if reset:
            for cls in (Job,Audit,Snapshot,Fact,FixtureMemory,Source,Case):
                s.execute(delete(cls).where(cls.workspace_id.in_(['demo-north','demo-south'])))
        if s.scalar(select(Case).where(Case.workspace_id=='demo-north')): return
        seed_workspace(s,'demo-north')
    print('Seeded four fictional cases. All quantity fields require review.')
