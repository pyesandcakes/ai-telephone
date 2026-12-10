import eu.brulab.telephone.PaperFeedLease;

public final class PaperFeedLeaseTest {
    private static void check(boolean value, String message) { if (!value) throw new AssertionError(message); }
    public static void main(String[] args) {
        PaperFeedLease lease = new PaperFeedLease();
        long first = lease.start(0);
        check(lease.allows(first,0),"tap starts a short feed");
        lease.stop();check(!lease.allows(first,10),"release cancels queued feed token");
        long second = lease.start(100);
        check(!lease.allows(first,101),"stale work cannot join a new hold");
        lease.keepAlive(500);check(lease.allows(second,900),"heartbeat sustains hold");
        check(!lease.allows(second,1150),"lost release expires without heartbeat");
        lease.keepAlive(1200);check(!lease.allows(second,1201),"heartbeat cannot restart expired hold");
        long third = lease.start(2000);
        for (long now=2200;now<10000;now+=200) {lease.keepAlive(now);check(lease.allows(third,now),"bounded hold remains active");}
        lease.keepAlive(10000);check(!lease.allows(third,10000),"hard eight-second cap requires release/repress");
        System.out.println("Paper feed release, stale work, heartbeat expiry and hard-cap checks passed");
    }
}
