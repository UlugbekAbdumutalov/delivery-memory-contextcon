import copy

def tasks():
    scope=dict(supplier_id='S-01',item_id='P-001',packaging_version='V2',shipment_ref='EVAL-001',destination='Fictional depot',delivery_date='2026-12-30')
    fact=dict(fact_id='eval-fact',workspace_id='eval-workspace',status='published',approval_id='approval-eval',canonical_revision=1,supplier_id='S-01',item_id='P-001',packaging_version='V2',from_unit='case',to_unit='each',factor='12',valid_from='2026-01-01',valid_until='2027-12-31',source_document_version='spec:1')
    fields=dict(scope=scope,dispatched='5',dispatch_unit='case',dispatch_source_id='dispatch',fields_reviewed=True,
        receipts=[dict(event_id='event-1',source_id='receipt',quantity='60',unit='each',semantics='incremental',movement='receipt',accepted=None,rejected=None,granularity='item',reviewed=True,shipment_ref=scope['shipment_ref'],destination=scope['destination'],item_id=scope['item_id'])])
    cases=[]
    for i in range(10):
        f=copy.deepcopy(fields); fs=[copy.deepcopy(fact)]; truth='0'
        if i==2: f['scope']['supplier_id']='S-02'; truth='unresolved'
        if i==3: fs[0]['valid_until']='2026-01-02'; truth='unresolved'
        if i==4: fs[0]['status']='superseded'; truth='unresolved'
        if i==5: fs.append(dict(fs[0],fact_id='conflicting',factor='10')); truth='unresolved'
        if i==6: fs[0]['workspace_id']='other-workspace'; truth='unresolved'
        if i==7: f['receipts'][0]['quantity']='48'; truth='12'
        if i==8: f['receipts'].append(copy.deepcopy(f['receipts'][0])); truth='0'
        if i==9: f['receipts'][0]['quantity']=None; truth='unresolved'
        cases.append(dict(sequence=i+1,fields=f,facts=fs,truth=truth))
    return cases
