package eu.brulab.telephone;

import java.util.LinkedHashSet;

/** Main-thread timing and idempotency policy, independent of Android/audio hardware. */
public final class PlaybackGate {
    private final LinkedHashSet<String> recent = new LinkedHashSet<>();
    private long busyUntil = 0;
    private int priority = 0;

    public boolean allows(String event, int incomingPriority, long now) {
        return !recent.contains(event) && (now >= busyUntil || incomingPriority > priority);
    }

    public void played(String event, int incomingPriority, long now, long duration) {
        recent.add(event);
        while (recent.size() > 128) recent.remove(recent.iterator().next());
        busyUntil = now + duration + 18;
        priority = incomingPriority;
    }

    public void stop() { busyUntil = 0; priority = 0; }
}
