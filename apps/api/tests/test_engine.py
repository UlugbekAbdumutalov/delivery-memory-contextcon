import copy
import pytest
from delivery.benchmark import tasks
from delivery.engine import reconcile
from delivery.contracts import EditCase
from delivery.agents import validate_references
from delivery.contracts import AgentOutput, exact

def base():
    t=tasks()[0];return copy.deepcopy(t['fields']),copy.deepcopy(t['facts'])
def run(fields,facts): return reconcile(fields,facts,'eval-workspace',{'spec:1'})
def kinds(result): return {f['type'] for f in result['findings']}

def test_unknown_conversion_is_not_a_shortfall():
    f,_=base();r=run(f,[]);assert r['difference'] is None and 'unknown_unit_conversion' in kinds(r)

@pytest.mark.parametrize('task',tasks(),ids=lambda x:f"controlled-sequence-{x['sequence']}")
def test_ground_truth_controls(task):
    r=run(task['fields'],task['facts']);assert (r['difference'] if r['status']=='resolved' else 'unresolved')==task['truth']

@pytest.mark.parametrize('amount,expected,kind',[('60','0','balanced'),('48','12','quantity_difference'),('72','-12','overage'),('0','60','quantity_difference')])
def test_comparable_differences(amount,expected,kind):
    f,fs=base();f['receipts'][0]['quantity']=amount;r=run(f,fs);assert r['difference']==expected and kind in kinds(r)

def test_split_receipts_and_duplicate_event():
    f,_=base();f['dispatch_unit']='carton';f['dispatched']='20';f['receipts'][0].update(quantity='18',unit='carton')
    f['receipts'].append(dict(f['receipts'][0],event_id='second',quantity='2'));f['receipts'].append(copy.deepcopy(f['receipts'][0]))
    r=run(f,[]);assert r['difference']=='0' and r['received']=='20' and 'duplicate_receipt' in kinds(r)

def test_rejected_subset_not_added_twice():
    f,_=base();f['dispatch_unit']='each';f['dispatched']='60';f['receipts'][0].update(accepted='58',rejected='2')
    r=run(f,[]);assert r['difference']=='0' and 'documented_rejection' in kinds(r)

@pytest.mark.parametrize('change,kind',[({'destination':'Wrong depot'},'ambiguous_document_match'),({'shipment_ref':'Shared-PO-is-not-shipment'},'ambiguous_document_match'),({'item_id':'Wrong SKU'},'ambiguous_document_match'),({'granularity':'container'},'unmatched_line'),({'semantics':'cumulative'},'ambiguous_receipt_semantics'),({'semantics':'unknown'},'ambiguous_receipt_semantics'),({'quantity':None},'unknown_received'),({'reviewed':False},'unreviewed_fields'),({'accepted':'59','rejected':'2'},'ambiguous_receipt_semantics')])
def test_unresolved_prerequisites(change,kind):
    f,fs=base();f['receipts'][0].update(change);r=run(f,fs);assert r['difference'] is None and kind in kinds(r)

def test_missing_is_unknown_not_zero():
    f,fs=base();f['dispatched']=None;r=run(f,fs);assert r['difference'] is None and 'unknown_dispatched' in kinds(r)

def test_missing_receipt():
    f,fs=base();f['receipts']=[];r=run(f,fs);assert r['difference'] is None and 'missing_receipt' in kinds(r)

def test_returns_are_separate_movements():
    f,fs=base();f['receipts'].append(dict(f['receipts'][0],event_id='return',quantity='2',movement='return'))
    r=run(f,fs);assert r['difference']=='0' and r['returns'][0]['quantity']=='2'

def test_exact_decimal_multiplication():
    f,fs=base();f['dispatched']='0.1';fs[0]['factor']='0.2';f['receipts'][0]['quantity']='0.02';assert run(f,fs)['difference']=='0.00'

@pytest.mark.parametrize('value',[0.1,'NaN','Infinity','-1','1e-10','9999999999999999999999999999999999'])
def test_invalid_decimal_rejected(value):
    with pytest.raises(ValueError): exact(value)

def test_fabricated_report_citation_is_rejected():
    output=AgentOutput(summary='Unsupported source',source_ids=['invented'],fact_ids=[],finding_ids=[],unknowns=[])
    with pytest.raises(ValueError,match='Unknown source'): validate_references(output,['source-1'],[],[])

def test_unreviewed_dispatch_blocks_comparison():
    f,fs=base();f['fields_reviewed']=False;assert run(f,fs)['status']=='insufficient_evidence'

def test_stale_source_version_rejected():
    f,fs=base();fs[0]['source_document_version']='spec:old';r=run(f,fs);assert r['difference'] is None and r['rejected_memories'][0]['reason']=='source revision unavailable'

def test_approval_missing_rejected():
    f,fs=base();fs[0].pop('approval_id');assert run(f,fs)['difference'] is None

def test_packaging_version_is_exact():
    f,fs=base();f['scope']['packaging_version']='V3';assert run(f,fs)['difference'] is None
