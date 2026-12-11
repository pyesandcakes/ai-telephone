import eu.brulab.telephone.PrintSectionGate;

public final class PrintSectionGateTest {
    private static void mustWait(PrintSectionGate gate) throws Exception {
        try { gate.awaitSuccess(1); throw new AssertionError("Advanced without all callbacks"); }
        catch (IllegalStateException expected) { }
    }
    private static void mustFail(PrintSectionGate gate) throws Exception {
        try { gate.awaitSuccess(20); throw new AssertionError("Failed section accepted"); }
        catch (IllegalStateException expected) { }
    }
    public static void main(String[] args) throws Exception {
        PrintSectionGate acceptanceOnly = new PrintSectionGate(1);
        acceptanceOnly.commandAccepted();mustWait(acceptanceOnly);
        acceptanceOnly.transactionResult(0);acceptanceOnly.awaitSuccess(20);
        PrintSectionGate outputOnly = new PrintSectionGate(1);
        outputOnly.transactionResult(0);mustWait(outputOnly);
        outputOnly.transactionResult(0);mustWait(outputOnly);
        outputOnly.commandAccepted();outputOnly.awaitSuccess(20);
        PrintSectionGate finalFeed = new PrintSectionGate(2);
        finalFeed.commandAccepted();finalFeed.transactionResult(0);mustWait(finalFeed);
        finalFeed.commandAccepted();finalFeed.awaitSuccess(20);
        PrintSectionGate rejected = new PrintSectionGate(1);
        rejected.failed("Queue full");rejected.transactionResult(0);mustFail(rejected);
        PrintSectionGate failed = new PrintSectionGate(1);
        failed.commandAccepted();failed.transactionResult(1);mustFail(failed);
        System.out.println("Passed: acceptance is not paper completion, all commands required, duplicate result, failure and timeout.");
    }
}
