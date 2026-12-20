package com.habitrain.core.game.sre.replay;

import java.util.Set;
import java.util.UUID;

/** Read only the installed board's clock in the test JVM. Never change the server clock or the archive. */
public final class PairReplay {
    private PairReplay() {}

    public static long anchor(Set<String> matchIds) {
        for (String id : matchIds) {
            var replay = ReplayBoardService.latestReplay(UUID.fromString(id));
            if (replay != null) return replay.playbackAnchorTick();
        }
        return -1;
    }
}
