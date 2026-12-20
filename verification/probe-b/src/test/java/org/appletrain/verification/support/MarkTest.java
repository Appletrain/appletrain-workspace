package org.appletrain.verification.support;

import com.habitrain.core.api.match.MatchAssignment;
import com.habitrain.core.api.match.MatchRoundId;
import org.junit.jupiter.api.Test;

import java.util.ArrayDeque;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class MarkTest {
    private record Session(UUID playerId) {}

    private final MatchRoundId round = new MatchRoundId(UUID.randomUUID(), 1, "minecraft:overworld");
    private final MatchAssignment owner = new MatchAssignment(round, UUID.randomUUID(), 1);
    private final MatchAssignment target = new MatchAssignment(round, UUID.randomUUID(), 2);
    private final Session from = new Session(owner.playerId());
    private final Session to = new Session(target.playerId());
    private final Mark mark = Mark.bind(owner, target, 10, from, to);

    @Test
    void onlyDistinctAssignmentsInOneRoundCanBind() {
        assertTrue(Mark.canPair(owner, target));
        assertFalse(Mark.canPair(owner, owner));
        assertFalse(Mark.canPair(null, target));
        assertFalse(Mark.canPair(owner, null));
        assertFalse(Mark.canPair(owner, new MatchAssignment(round, owner.playerId(), 3)));
        MatchRoundId next = new MatchRoundId(round.serverId(), 2, round.dimension());
        assertFalse(Mark.canPair(owner, new MatchAssignment(next, target.playerId(), 2)));
        MatchRoundId otherServer = new MatchRoundId(UUID.randomUUID(), 1, round.dimension());
        assertFalse(Mark.canPair(owner, new MatchAssignment(otherServer, target.playerId(), 2)));
    }

    @Test
    void assignmentChangesAndLeavingInvalidateTheLink() {
        assertTrue(mark.involves(from));
        assertTrue(mark.involves(to));
        assertFalse(mark.involves(new Object()));
        assertFalse(mark.current(11, new MatchAssignment(round, owner.playerId(), 3), target, from, to));
        assertFalse(mark.current(11, owner, new MatchAssignment(round, target.playerId(), 4), from, to));
        assertFalse(mark.current(11, null, target, from, to));
        assertFalse(mark.current(11, owner, null, from, to));
        assertFalse(Mark.EMPTY.current(11, owner, target, from, to));
        assertFalse(Mark.EMPTY.involves(to));
    }

    @Test
    void expiryIsExclusiveEvenIfServerTicksWrap() {
        assertFalse(mark.current(9, owner, target, from, to));
        assertTrue(mark.current(10, owner, target, from, to));
        assertTrue(mark.current(89, owner, target, from, to));
        assertFalse(mark.current(90, owner, target, from, to));
        Mark wrapping = Mark.bind(owner, target, Integer.MAX_VALUE, from, to);
        assertTrue(wrapping.current(Integer.MIN_VALUE, owner, target, from, to));
        assertFalse(wrapping.current(Integer.MIN_VALUE + 79, owner, target, from, to));
    }

    @Test
    void eitherDisconnectRunsOnlyOnServerAndTheFirstOneClearsTheMark() throws InterruptedException {
        for (Object connection : new Object[] { from, to }) {
            var tasks = new RoundTasks();
            var queue = new ArrayDeque<Runnable>();
            var active = new AtomicReference<>(mark);
            Thread io = Thread.startVirtualThread(() -> tasks.enqueue(queue::add,
                    () -> active.updateAndGet(value -> value.involves(connection) ? Mark.EMPTY : value)));
            io.join();
            assertSame(mark, active.get());
            queue.remove().run();
            assertSame(Mark.EMPTY, active.get());
        }
    }

    @Test
    void delayedDisconnectCannotClearAReconnectedPlayerWithTheSameAssignment() {
        var tasks = new RoundTasks();
        var queue = new ArrayDeque<Runnable>();
        for (Object departed : new Object[] { from, to }) {
            var active = new AtomicReference<>(mark);
            tasks.enqueue(queue::add, () -> active.updateAndGet(value -> value.involves(departed) ? Mark.EMPTY : value));
            // Equal values, distinct connection identities.
            Session newOwner = departed == from ? new Session(owner.playerId()) : from;
            Session newTarget = departed == to ? new Session(target.playerId()) : to;
            assertFalse(mark.current(11, owner, target, newOwner, newTarget));
            Mark replacement = Mark.bind(owner, target, 11, newOwner, newTarget);
            active.set(replacement);
            queue.remove().run();
            assertSame(replacement, active.get());
        }
    }

    @Test
    void pendingDisconnectExpiresAtRoundEndEvenWithTheSameConnections() {
        var tasks = new RoundTasks();
        var queue = new ArrayDeque<Runnable>();
        var active = new AtomicReference<>(mark);
        tasks.enqueue(queue::add, () -> active.set(Mark.EMPTY));
        tasks.endRound();
        var next = new MatchRoundId(round.serverId(), 2, round.dimension());
        var replacement = Mark.bind(new MatchAssignment(next, owner.playerId(), 1),
                new MatchAssignment(next, target.playerId(), 2), 11, from, to);
        active.set(replacement);
        queue.remove().run();
        assertSame(replacement, active.get());
        tasks.enqueue(queue::add, () -> active.set(Mark.EMPTY));
        queue.remove().run();
        assertSame(Mark.EMPTY, active.get());
    }

    @Test
    void onlyUnblockedPositiveFiniteDamageQualifies() {
        assertTrue(Mark.successfulHit(0.1F, false));
        assertFalse(Mark.successfulHit(1, true));
        assertFalse(Mark.successfulHit(0, false));
        assertFalse(Mark.successfulHit(-1, false));
        assertFalse(Mark.successfulHit(Float.NaN, false));
        assertFalse(Mark.successfulHit(Float.POSITIVE_INFINITY, false));
    }
}
