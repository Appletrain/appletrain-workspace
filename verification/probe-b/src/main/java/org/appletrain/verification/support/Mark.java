package org.appletrain.verification.support;

import com.habitrain.core.api.match.MatchAssignment;

import java.lang.ref.WeakReference;

/** Per-player server state. Keep only weak identity witnesses for the two play sessions. */
record Mark(MatchAssignment owner, MatchAssignment target, int startTick,
            WeakReference<?> ownerConnection, WeakReference<?> targetConnection) {
    static final Mark EMPTY = new Mark(null, null, 0, null, null);
    private static final int DURATION = 80;

    static Mark bind(MatchAssignment owner, MatchAssignment target, int tick, Object from, Object to) {
        return new Mark(owner, target, tick, new WeakReference<>(from), new WeakReference<>(to));
    }

    static boolean canPair(MatchAssignment owner, MatchAssignment target) {
        return owner != null && target != null && !owner.playerId().equals(target.playerId())
                && owner.round().equals(target.round());
    }

    static boolean successfulHit(float damage, boolean blocked) {
        return !blocked && damage > 0 && Float.isFinite(damage);
    }

    boolean active() {
        return owner != null;
    }

    boolean involves(Object connection) {
        return active() && connection != null
                && (ownerConnection.get() == connection || targetConnection.get() == connection);
    }

    boolean current(int now, MatchAssignment currentOwner, MatchAssignment currentTarget, Object from, Object to) {
        // The server's int tick counter may wrap during the window.
        return active() && Integer.compareUnsigned(now - startTick, DURATION) < 0
                && owner.equals(currentOwner) && target.equals(currentTarget)
                && from != null && to != null && ownerConnection.get() == from && targetConnection.get() == to;
    }
}
