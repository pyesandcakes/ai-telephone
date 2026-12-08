# Receipt design reference

[Current DEBRIS receipt preview](debris-readable-preview.png) uses procedurally
authored local demo artwork and scripted captions, not participant data. The
receipt number is DESIGN PREVIEW and the barcode encodes the synthetic value 1.
The preview illustrates the approved larger, bold typography and local clock
without a printed timezone suffix. It is not a live receipt or session ticket.

The current renderer is [exhibition/receipt.py](../../../exhibition/receipt.py),
with bundled fonts/license in [exhibition/fonts](../../../exhibition/fonts).
The PC produces immutable, hash-verified PNG pages at preview creation. Android
prints those same pages continuously. Date/time comes from the PC's local clock.
