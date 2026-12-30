# Supported import contracts

Maximum upload: 5 MiB. Maximum PDF pages: 10. Maximum image pixels: 20 million. Maximum sources per case: 25. Archives, arbitrary remote URLs, encrypted PDFs, handwritten counts and unsupported layouts are refused. A parsing subprocess has a 25-second wall-time bound; an operating-system memory sandbox remains future deployment work.

## Dispatch CSV / version 1

UTF-8 with optional BOM. Comma, semicolon and tab separators. Exact header order:

```csv
shipment_ref,destination,delivery_date,supplier_id,item_id,packaging_version,dispatched,unit
SND-1048,Doha / Store 04,2026-12-30,S-01,P-001,V2,5,case
```

One shipment/item row per document in this MVP. Leading zeroes, quoted delimiters and newlines are preserved. Date is ISO YYYY-MM-DD. Blank dispatched means unknown. Decimal strings support at most eight decimal places and values 0–10^12. Units: case, each, carton, pallet, kg. The import dialog previews this fixed schema; arbitrary column mapping is not supported.

## Digital receipt PDF / DM-RECEIPT/1

First extracted line is `DM-RECEIPT/1`. Following `key: value` lines must contain exactly:

```text
event_id, shipment_ref, destination, item_id, quantity, unit,
semantics, movement, accepted, rejected, granularity
```

See generated examples for actual line formatting. Quantity is **total physical receipt**; accepted/rejected are optional subsets. Unknown is the literal `unknown`. Semantics: incremental, cumulative, unknown. Movement: receipt or return. Granularity: item or container. Only reviewed item-level incremental receipt events are added. Cumulative totals remain unresolved. Returns are separate movements.

Pypdf extracts tokens with page and bottom-left PDF-point coordinates. Bounding boxes are approximate text extents, not certified OCR geometry. The interface offers extracted text/anchor highlighting plus the native browser PDF viewer. PDF.js overlays and scanned-page OCR are deferred.

## Specifications and photographs

`DM-SPEC/1` digital PDFs are supporting source text; conversions must be proposed and approved manually. PNG/JPEG bytes are checked against extension and decoded format. Images are private attachments with no inferred counts. This version does not OCR scans or claim handwriting recognition.

Duplicate source bytes in the same case return the existing record without a revision/event. A distinct file with an existing event ID produces a visible warning, is not automatically counted and resets field review. A reviewer must reconcile competing versions explicitly; similarity alone never merges sources.
