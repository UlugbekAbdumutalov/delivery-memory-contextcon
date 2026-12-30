# Delivery Memory dark identity

The user requested a dark design informed by the [ContextCon themes page](https://www.hackerearth.com/lp/challenges/contextcon#themes). Its rendered appearance was inspected directly: near-black sections, charcoal cards, violet primary actions, mint section labels, bold headings, compact monospace details and numbered challenge cards.

Delivery Memory applies that visual direction to its existing operations workflow. The evidence-map illustration and document-plus-arrow brand mark are original SVGs. The source page's logo, artwork, proprietary typeface, marketing metrics and copy were not imported. The diagram is decorative and does not imply a live call or successful approval.

Inter Variable and Space Grotesk Variable are self-hosted from pinned OFL-1.1 npm packages. Font files do not load from a third-party browser endpoint. Monospace labels use system fonts. Collected license notices include both fonts.

The shared token palette lives in `apps/web/app/dark.css`. Components cover the investigation desk, review workspace, source anchors, knowledge, reconciliation, packet approval, settings, import forms and native dialogs. Light paper is reserved for source/packet representations so document text remains distinct from the dark application chrome.

The desk offers original numbered investigation cards and a dense table view, both using the same real case data, filters and navigation. Mint and amber distinguish supported outcomes and uncertainty, with text labels alongside color. Focus rings, reduced-motion behavior, responsive layouts and truthful fixture labels remain present.

The opening screen states the operator's task directly: compare dispatch records with delivery receipts, review any differences, then export the supporting evidence. The desk replaces large metric panels and a repeated marketing illustration with a short three-step guide. Case cards show recorded sent/receipt values without doing arithmetic or assuming unit conversions. Those values are explicitly labelled as reviewed or still needing field review.

Inside a case, the primary action starts with document upload or field review, then changes to Compare quantities when the fields are confirmed. Numbered Review / Compare / Export tabs and a factual next-step hint make the path visible. Comparison rules, human approval gates, unresolved findings and immutable exports remain authoritative on the server.

Quantity previews never add receipts or infer a conversion in the browser. Multiple receipts are shown as an event count until the deterministic comparison is opened. Outcome labels come from the saved finding type, including balanced exact-decimal results, and unresolved evidence stays amber in both card and table views.
