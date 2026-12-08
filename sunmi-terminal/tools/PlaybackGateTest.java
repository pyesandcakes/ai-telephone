import eu.brulab.telephone.PlaybackGate;

public final class PlaybackGateTest {
    private static void check(boolean value, String message) { if (!value) throw new AssertionError(message); }
    public static void main(String[] args) {
        PlaybackGate gate = new PlaybackGate();
        check(gate.allows("session:one",2,0),"first event");
        gate.played("session:one",2,0,224);
        check(!gate.allows("select:one",1,100),"selection cannot overlap session");
        check(!gate.allows("session:two",2,100),"same-priority cues cannot overlap");
        check(!gate.allows("session:one",2,1000),"same successful retrieval cannot replay");
        check(gate.allows("complete:one",3,100),"completion preempts lower-priority cue");
        gate.played("complete:one",3,100,516);
        check(!gate.allows("select:two",1,600),"completion cannot be interrupted by selection");
        check(gate.allows("select:two",1,635),"new selection after completion");
        gate.stop();
        check(gate.allows("select:two",1,150),"pause stops active stream");
        check(!gate.allows("complete:one",3,1000),"pause/resume cannot duplicate completion");
        System.out.println("Playback priority, overlap and duplicate checks passed");
    }
}
