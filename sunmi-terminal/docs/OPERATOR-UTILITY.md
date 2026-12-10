# Operator session history and blank paper feed

Open **Operator → Session history & paper**. The visitor scan screen and normal
scanner/gallery/receipt flow retain their existing controls and appearance.
This is a discreet operator utility, not a new password/security boundary.
Network history still requires the existing encrypted collection-only key and
Cloudflare Access service credentials.

## Recent sessions and intentional reprints

The utility requests the five newest non-cancelled sessions with locally
available committed generated images, ordered by upload submission time. Rows
show session identifiers, local date/time and generated-image counts. Refresh
reloads the list; no visitor identity, prompt or thumbnail is included in it.
The private API supplies the collection ticket only to the authenticated app.
No public session-list route or new database is introduced.

Selecting an identifier uses the same session lookup and image gallery as a scan.
Choose image(s), preview, then Print. Every new preview allocates a fresh print
job. Completed/uncertain jobs cannot be restarted; the existing exactly-once
attempt guard and uncertain-paper recovery remain unchanged. Back/Cancel from
this gallery returns to the operator list; a successful print returns to scan as
before. The session retrieval and selection sounds still follow the normal
success events, and the print chime still follows the native success callback.

On an older PC host, the utility explains that a host update is required; normal
barcode scanning remains available. Apply the [small PC update](../pc-updates/operator-utility/APPLY.txt),
preserving newer local Windows HTTP and vision recovery fixes. Android does not
perform inference, create archives, or alter the active visitor reservation.

## Blank paper feed

Tap **Feed paper** for a short one-line blank advance. Hold for repeated small
advances; release to stop. This is paper movement only, not a receipt/test image,
and it does not play the print-complete chime or create a backend print record.

Feed starts only on pointer/touch/mouse/key **down**. A synthetic click generated
after release cannot restart it. Pointer release/cancel/leave, keyboard key-up,
page exit, window blur, backgrounding and printer error stop future commands.
A native 650 ms heartbeat lease covers missing UI stop events. Every hold also
has an eight-second hard cap; release and press again to feed more paper.

The native worker accepts at most one feed task at a time and rechecks its lease
immediately before submitting one line. Old queued tasks cannot replay after a
release or become part of a later hold. The normal receipt printing flag and
persisted unresolved-print warning both block feed. A line already handed to the
printer can finish after release; the API does not cancel submitted mechanics.
No long feed command or unbounded queue is used.

## Build and verification

Version 0.4.0 / versionCode 4, minimum Android API 25. No new dependency or
permission. Four focused backend tests verify private-only access, latest-five
filtering/order, restart persistence, and fresh jobs for intentional reprints.
The utility JS harness checks gallery reuse and release/cancel/blur/leave/timeout,
stale replies, busy-state rejection and synthetic click/key-up duplication.
The dependency-free Java lease test covers release, stale work, heartbeat expiry
and the hard cap. Existing selection/preview/printing-animation harness still passes.

Hardware: APK installed preserving pairing; a 1.2-second hold emitted five small
feed commands, and the command count remained stable after release. Physical
paper observation and live history after the Windows patch are recorded in the
[release validation](../releases/0.4.0/VALIDATION.txt).
