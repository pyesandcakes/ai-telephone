package eu.brulab.telephone;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

/** A section is complete only after every command is accepted AND paper output succeeds. */
public final class PrintSectionGate {
    private final CountDownLatch remaining;
    private final AtomicBoolean transactionSettled = new AtomicBoolean(false);
    private final AtomicReference<String> error = new AtomicReference<>();

    public PrintSectionGate(int commands) {
        if (commands < 1) throw new IllegalArgumentException("No print commands");
        remaining = new CountDownLatch(commands + 1);
    }
    public void commandAccepted() { remaining.countDown(); }
    public void failed(String reason) {
        error.compareAndSet(null, reason);
        while (remaining.getCount() > 0) remaining.countDown();
    }
    public void transactionResult(int code) {
        if (!transactionSettled.compareAndSet(false, true)) return;
        if (code == 0) remaining.countDown();
        else failed("Printer transaction failed (code " + code + ").");
    }
    public void awaitSuccess(long timeoutMillis) throws InterruptedException {
        if (!remaining.await(timeoutMillis, TimeUnit.MILLISECONDS))
            throw new IllegalStateException("No section completion response. Check the paper before retrying.");
        if (error.get() != null) throw new IllegalStateException(error.get());
    }
}
