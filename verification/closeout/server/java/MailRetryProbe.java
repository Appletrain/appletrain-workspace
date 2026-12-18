package com.kghua.npcai.mailbridge;

import com.habitrain.lottery.api.bridge.LotteryOperations;
import com.habitrain.lottery.api.player.HabiCardApi;
import com.habitrain.lottery.api.player.HabiCardKind;
import io.wifi.starrailexpress.SRE;
import java.io.IOException;
import java.util.UUID;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerPlayer;

public final class MailRetryProbe {
    public static Runnable verify(GameTestHelper helper, ServerPlayer player) {
        var id = player.getUUID();
        var key = "probe-" + UUID.randomUUID();
        var payload = new MailDeliveryStore.Payload(key, id, player.getGameProfile().getName(), "NPC", key,
                "retry", 0, 0, new int[]{1, 0, 0, 0}, 0, 0, "");
        var legacy = LotteryOperations.current();
        var before = HabiCardApi.get(id, HabiCardKind.KILLER);
        try {
            var store = MailBridge.deliveryStore();
            store.prepare(payload);
            boolean ok = store.process(key, id, p -> true, (p, k) -> {
                helper.assertTrue(k.equals(payload.key()) && LotteryMailSender.sendOnce(p, k), "Initial mail write");
                throw new IOException("lost acknowledgement");
            }, (name, k, amount) -> false);
            helper.assertTrue(!ok && legacy.inbox(id).stream().filter(m -> key.equals(m.title())).count() == 1,
                    "Expected one durable mail without acknowledgement");
            helper.assertTrue(store.process(key, id, p -> true, LotteryMailSender::sendOnce,
                    (name, k, amount) -> false), "Same-key retry");
            var mails = legacy.inbox(id).stream().filter(m -> key.equals(m.title())).toList();
            helper.assertTrue(mails.size() == 1 && legacy.claim(player, mails.getFirst().id()), "Claim failed");
            helper.assertTrue(LotteryMailSender.sendOnce(payload, payload.key())
                    && !legacy.claim(player, mails.getFirst().id()) && HabiCardApi.get(id, HabiCardKind.KILLER) == before + 1
                    && legacy.inbox(id).stream().filter(m -> key.equals(m.title())).count() == 1, "Duplicate grant");
            SRE.LOGGER.info("[acceptance] T27 lost acknowledgement, retry and single claim passed");
            return () -> {
                try {
                    helper.assertTrue(MailBridge.retry(key, id) && HabiCardApi.get(id, HabiCardKind.KILLER) == before + 1
                            && LotteryOperations.mail().inbox(id).stream().filter(m -> key.equals(m.title())).count() == 1,
                            "Bridge reconnect duplicated a reward");
                } catch (IOException failure) {
                    throw new AssertionError(failure);
                }
            };
        } catch (IOException failure) {
            throw new AssertionError(failure);
        }
    }
}
