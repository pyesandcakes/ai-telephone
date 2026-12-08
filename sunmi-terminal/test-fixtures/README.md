# Synthetic scanner fixtures

- [Code 128 barcode](synthetic-barcode.svg)
- [QR fallback](synthetic-qr.svg)

Both encode `0000000000000000000000000000000000000001`, a deliberately synthetic
ticket for scanner decoding tests. They do not retrieve a live participant session.
Use a ticket from a fresh upload for the end-to-end gallery/print test.

Live collection tickets, terminal keys, Access credentials, pairing data and
participant archives belong in private runtime storage, outside Git. These test
fixtures contain no live session token or credentials.
