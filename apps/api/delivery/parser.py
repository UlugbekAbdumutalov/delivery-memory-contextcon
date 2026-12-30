"""Bounded, explicitly supported synthetic formats. Text is untrusted data."""
import csv
import io
from pathlib import Path
from pypdf import PdfReader
from PIL import Image
from .contracts import exact

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 10
Image.MAX_IMAGE_PIXELS = 20_000_000
CSV_COLUMNS = ['shipment_ref', 'destination', 'delivery_date', 'supplier_id', 'item_id', 'packaging_version', 'dispatched', 'unit']
UNITS = {'case', 'each', 'carton', 'pallet', 'kg'}

class FormatError(ValueError): pass

def sniff(name, raw):
    if len(raw) > MAX_BYTES or not raw: raise FormatError('File must be between 1 byte and 5 MiB.')
    ext = Path(name).suffix.lower()
    if ext == '.csv':
        if b'\x00' in raw: raise FormatError('Binary content is not CSV.')
        try: raw.decode('utf-8-sig')
        except UnicodeDecodeError: raise FormatError('CSV must be UTF-8.')
        return 'text/csv'
    if ext == '.pdf' and raw.startswith(b'%PDF-'): return 'application/pdf'
    if ext in ('.png', '.jpg', '.jpeg'):
        try:
            with Image.open(io.BytesIO(raw)) as im:
                if im.format not in ('PNG', 'JPEG'): raise FormatError('Unsupported image encoding.')
                if im.width * im.height > 20_000_000: raise FormatError('Image pixel limit exceeded.')
                im.verify()
        except FormatError: raise
        except Exception: raise FormatError('Invalid or oversized image.')
        return 'image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') and ext == '.png' else 'image/jpeg' if raw.startswith(b'\xff\xd8') and ext in ('.jpg', '.jpeg') else fail('Image extension does not match content.')
    raise FormatError('Supported files: dispatch CSV, DM-RECEIPT/1 PDF, PNG and JPEG attachments.')

def fail(message): raise FormatError(message)

def parse(name, raw):
    mime = sniff(name, raw)
    if mime == 'text/csv': return parse_csv(raw)
    if mime == 'application/pdf': return parse_pdf(raw)
    return dict(kind='attachment', fields={}, anchors=[], text='Supporting image. No automated item count or OCR.', pages=1)

def parse_csv(raw):
    text = raw.decode('utf-8-sig')
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=',;\t')
        reader = csv.DictReader(io.StringIO(text, newline=''), dialect=dialect)
        if reader.fieldnames != CSV_COLUMNS: raise FormatError('CSV columns must match the documented dispatch schema and order.')
        rows = list(reader)
        if len(rows) != 1: raise FormatError('MVP supports one shipment/item line per dispatch CSV. Split multi-line manifests first.')
        row = rows[0]
        if None in row or any(v is None or len(v) > 500 for v in row.values()): raise FormatError('Malformed CSV row.')
        row['dispatched'] = None if row['dispatched'] == '' else exact(row['dispatched'])
        if row['unit'] not in UNITS: raise FormatError('Unknown unit.')
        from .contracts import Scope
        scope = Scope(**{k: row[k] for k in CSV_COLUMNS[:6]}).model_dump(mode='json')
    except FormatError: raise
    except Exception: raise FormatError('Invalid dispatch CSV. Check dates, quantities and required fields.')
    anchors = [dict(anchor=f'CSV row 2 / {k}', row=2, field=k, quote=str(row[k] or ''), method='csv/1', coordinate_system='row-column') for k in CSV_COLUMNS]
    return dict(kind='dispatch', fields=dict(scope=scope, dispatched=row['dispatched'], dispatch_unit=row['unit']), anchors=anchors, text=text, pages=1)

def parse_pdf(raw):
    try:
        pdf = PdfReader(io.BytesIO(raw), strict=True)
        if pdf.is_encrypted: raise FormatError('Encrypted PDFs are unsupported.')
        if len(pdf.pages) > MAX_PAGES: raise FormatError('PDF page limit exceeded.')
        tokens = []; texts = []
        for i, page in enumerate(pdf.pages):
            def visitor(text, cm, tm, font, size):
                if text.strip(): tokens.append(dict(page=i+1, quote=text.strip()[:1000], bbox=[float(tm[4]), float(tm[5]), float(tm[4])+float(size)*len(text)/2, float(tm[5])+float(size)], coordinate_system='pdf-bottom-left-points', method='pypdf/1'))
            texts.append(page.extract_text(visitor_text=visitor) or '')
        text = '\n'.join(texts)
        if len(text) > 100_000: raise FormatError('PDF text limit exceeded.')
        if text.startswith('DM-SPEC/1'):
            return dict(kind='specification', fields={}, anchors=[dict(anchor=f"PDF page {t['page']}", **t) for t in tokens], text=text, pages=len(pdf.pages))
        if not text.startswith('DM-RECEIPT/1'): raise FormatError('Unsupported PDF layout. Use the DM-RECEIPT/1 digital template; scans require manual attachment review.')
        fields = {}
        for line in text.splitlines()[1:]:
            if ': ' in line:
                key, value = line.split(': ', 1)
                if key in fields: raise FormatError('Duplicate PDF field.')
                fields[key] = value
        required = {'event_id','shipment_ref','destination','item_id','quantity','unit','semantics','movement','accepted','rejected','granularity'}
        if set(fields) != required: raise FormatError('Receipt template fields are incomplete or unsupported.')
        for key in ('quantity', 'accepted', 'rejected'):
            fields[key] = None if fields[key] == 'unknown' else exact(fields[key])
        from .contracts import Receipt
        checked = Receipt(source_id='pending', reviewed=False, **fields).model_dump(mode='json')
        return dict(kind='receipt', fields=checked, anchors=[dict(anchor=f"PDF page {t['page']}", **t) for t in tokens], text=text, pages=len(pdf.pages))
    except FormatError: raise
    except Exception: raise FormatError('Unable to read supported PDF. Check file structure and template fields.')
