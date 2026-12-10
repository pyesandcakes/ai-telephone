package eu.brulab.telephone;

/** A short-lived hold lease. No background queue, catch-up or automatic restart. */
public final class PaperFeedLease {
    public static final long HEARTBEAT_MS = 650;
    public static final long MAX_HOLD_MS = 8000;
    private long generation = 0, startedAt = 0, expiresAt = 0;
    private boolean active = false;

    public synchronized long start(long now) {
        if (!active) { generation++; startedAt = now; active = true; }
        keepAlive(now);
        return generation;
    }
    public synchronized void keepAlive(long now) {
        if (active && now-startedAt < MAX_HOLD_MS) expiresAt = now+HEARTBEAT_MS;
    }
    public synchronized long generation() { return generation; }
    public synchronized boolean allows(long token, long now) {
        if (active && (now >= expiresAt || now-startedAt >= MAX_HOLD_MS)) stop();
        return active && token == generation;
    }
    public synchronized void stop() { active = false; generation++; }
}
