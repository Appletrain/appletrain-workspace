package org.appletrain.verification.support;

import java.util.concurrent.Executor;

/** Only the generation token is shared with the thread delivering a disconnect. */
final class RoundTasks {
    private volatile Object generation = new Object();

    void enqueue(Executor server, Runnable cleanup) {
        Object observed = generation;
        server.execute(() -> {
            if (observed == generation) cleanup.run();
        });
    }

    void endRound() {
        generation = new Object();
    }
}
