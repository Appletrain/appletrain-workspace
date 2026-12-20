package test.challenge;

import com.google.gson.JsonObject;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.api.registry.RolePacks;
import io.wifi.starrailexpress.cca.SREAbilityPlayerComponent;
import io.wifi.starrailexpress.cca.SREGameRoundEndComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent.GameStatus;
import io.wifi.starrailexpress.game.GameUtils;
import io.wifi.starrailexpress.game.ShopContent;
import com.habitrain.core.api.match.MatchStateApi;
import com.habitrain.core.api.role.v3.RoleChangeApi;
import com.habitrain.core.api.role.v3.RoleChangeCause;
import com.habitrain.core.api.role.v3.RoleKey;
import io.wifi.starrailexpress.contract.match.PlayerParticipation;
import org.agmas.noellesroles.init.ModEffects;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.storage.LevelResource;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import static test.challenge.ChallengeServer.*;

/** No probe classes on the verifier classpath. Public codecs and real server callbacks drive the assertions. */
final class ObserverTrial implements ChallengeServer.Trial {
    private static final ResourceLocation MARK = ResourceLocation.fromNamespaceAndPath(A.getNamespace(), "mark");
    private final ChallengeServer run;
    private long start, revision;
    private int stage;
    private int oldEntity;
    private UUID oldId;
    private List<String> original;
    private long offlineDeadline;

    ObserverTrial(ChallengeServer run) { this.run = run; }

    /** The disconnect is also a death. The target can leave and return before the original deadline. */
    boolean quickReturn(ServerPlayer owner, ServerPlayer target) {
        check(stage == 13 && run.now() < run.waitOfflineUntil && target != null, "No live travel window");
        if (offlineDeadline == 0) {
            offlineDeadline = run.waitOfflineUntil;
            ServerLevel nether = run.world.getServer().getLevel(Level.NETHER);
            check(nether != null && target.serverLevel() == run.world, "No target travel path");
            target.teleportTo(nether, .5, 81, .5, 0, 0);
            check(target.serverLevel() == nether, "Target did not leave");
            return false;
        }
        target.teleportTo(run.world, 2.5, 81, .5, 0, 0);
        check(target.serverLevel() == run.world && count(owner) == 1
                && view(owner).get("current").getAsString().isEmpty() && view(owner).get("until").getAsLong() == 0,
                "Stale offline mark after target travel");
        note("offlineTravel=true remaining=" + (offlineDeadline - run.now()));
        return true;
    }

    @Override public boolean advance() throws Exception {
        var a = run.first;
        var b = run.second;
        var c = run.third;
        var game = run.game;
        long elapsed = run.now() - start;
        switch (stage) {
            case 0 -> {
                run.start(TMMRoles.getRole(A), MIXED ? TMMRoles.getRole(B) : TMMRoles.CIVILIAN);
                check(tuning() == 200 && count(a) == 0, "Incorrect initial tuning or state");
                run.send("clean");
                if (MIXED) {
                    stage = 100;
                    return false;
                }
            }
            case 100 -> {
                // Both clients must have checked the empty state before B can notify its target.
                run.send("mixed_cast");
                stage = 0;
            }
            case 1 -> {
                if (MIXED && SupportTrial.value(b) != 1) return false;
                a.teleportTo(.5, 81, .5);
                a.removeEffect(ModEffects.SAFE_TIME);
                check(!skill(a, a), "Self targeting");
                b.teleportTo(9.5, 81, .5);
                check(!skill(a, b), "Out of range");
                b.setGameMode(GameType.SPECTATOR);
                b.teleportTo(2.5, 81, .5);
                check(!skill(a, b), "Spectator target");
                b.setGameMode(GameType.ADVENTURE);
                check(!skill(c, b) && count(c) == 0 && count(a) == 0 && cooldown(a) == 0,
                        "Invalid action changed state");
                b.teleportTo(8.5, 81, .5);
                run.buy(a, A, "extend", 500, 0);
                stage = 101;
                return false;
            }
            case 101 -> {
                a.teleportTo(.5, 81, .5);
                b.teleportTo(8.5, 81, .5);
                note("first=" + MatchStateApi.assignment(a) + " active=" + PlayerParticipation.isActive(a)
                        + " second=" + MatchStateApi.assignment(b) + " active=" + PlayerParticipation.isActive(b)
                        + " distance2=" + a.distanceToSqr(b) + " allowed=" + game.isSkillAvailable
                        + " safe=" + a.hasEffect(ModEffects.SAFE_TIME) + " effects=" + a.getActiveEffects());
                a.removeEffect(ModEffects.SAFE_TIME);
                start = run.now();
                check(skill(a, b), "Boundary target failed");
                check(!skill(a, c), "Repeated action accepted");
                check(count(a) == 1 && marked(a, b, start + 100) && cooldown(a) == 200, "Wrong first skill");
                if (MIXED) {
                    SupportTrial.crossCheck(run, b, a);
                    check(count(a) == 1 && cooldown(a) == 200, "Support action changed the observer");
                }
                note("t=0 distance=8 count=1 duration=100 cooldown=200");
                run.send("marked");
                stage = 1;
            }
            case 2 -> {
                if (elapsed < 99) return false;
                check(elapsed == 99 && marked(a, b, start + 100), "Incorrect t=99");
                note("t=99 target=active");
            }
            case 3 -> {
                check(elapsed == 100, "Missing expiry tick");
                run.buy(a, A, "extend", 500, 0);
                note("t=100 expired cannot extend");
            }
            case 4 -> {
                check(view(a).get("current").getAsString().isEmpty(), "Expired identity retained");
                run.send("expired");
            }
            case 5 -> {
                if (elapsed < 199) return false;
                check(elapsed == 199 && !skill(a, b) && count(a) == 1, "Incorrect t=199");
                note("t=199 rejected cooldown=" + cooldown(a));
            }
            case 6 -> {
                check(elapsed == 200 && skill(a, b) && count(a) == 1 && !RolePacks.wins(a, game.getRole(a)),
                        "Same player counted twice or blocked at t=200");
                note("t=200 repeated target count=1");
                run.send("again");
            }
            case 7 -> {
                revision = RolePacks.revision();
                overlay(true);
                check(tuning() == 200 && revision == RolePacks.revision(), "Live tuning changed");
                run.buy(a, A, "extend", 500, 500);
                check(marked(a, b, start + 350), "Extension did not add exactly 50 ticks");
                run.buy(a, A, "extend", 500, 0);
                check(marked(a, b, start + 350), "Extension applied twice");
                run.send("extended");
            }
            case 8 -> {
                run.buy(a, A, "refresh", 100, 100);
                check(cooldown(a) == 0 && marked(a, b, start + 350), "Refresh changed mark");
                if (MIXED) check(SupportTrial.value(b) == 2, "Observer purchase changed the support");
                run.send("refreshed");
            }
            case 9 -> {
                check(skill(a, c) && count(a) == 2 && RolePacks.wins(a, game.getRole(a)), "No personal proposal");
                if (MIXED) {
                    check(!RolePacks.wins(b, game.getRole(b)), "Personal win leaked to support");
                    SupportTrial.purchase(run, b);
                }
                run.buy(a, A, "refresh", 100, 0);
                check(cooldown(a) == 200, "Repeated refresh");
                run.deny = true;
                run.evaluate();
                var round = SREGameRoundEndComponent.KEY.get(run.world);
                check(game.getGameStatus() == GameStatus.ACTIVE && run.endings == 0 && run.proposals == 1
                        && A.toString().equals(run.proposed) && round.getWinStatus() == GameUtils.WinStatus.NONE,
                        "Personal veto published results or lost winner");
                run.send("veto");
            }
            case 10 -> {
                run.deny = false;
                run.evaluate();
                check(game.getGameStatus() == GameStatus.STOPPING && run.proposals == 2, "Legal result refused");
                run.finish();
                var replay = SRE.REPLAY_MANAGER.loadReplay();
                check(run.endings == 1 && replay != null && A.toString().equals(replay.getWinningTeam())
                        && Boolean.TRUE.equals(replay.getPlayerResults().get(a.getUUID()))
                        && Boolean.FALSE.equals(replay.getPlayerResults().get(b.getUUID())), "Wrong recorded winner");
                note("winner=" + A + " opponent=false endings=1");
                run.send("won");
            }
            case 11 -> {
                if (RolePacks.revision() == revision) return false;
                check(tuning() == 300 && ShopContent.getShopEntries(A).getFirst().offerId().equals("extend"),
                        "Deferred tuning or shop reorder missing");
                revision = RolePacks.revision();
                overlay(false);
                check(RolePacks.revision() == revision && tuning() == 300, "Invalid reload replaced active catalog");
                note("reordered=extend,refresh cooldown=300 bad_candidate=rejected revision=" + revision);
                run.start(TMMRoles.getRole(A), MIXED ? TMMRoles.getRole(B) : TMMRoles.CIVILIAN);
                check(count(a) == 0, "Round retained progress");
                if (MIXED) check(SupportTrial.value(b) == 0, "Support retained progress");
                run.send("cast");
            }
            case 12 -> {
                if (count(a) == 0) return false;
                long born = view(a).get("until").getAsLong() - 100;
                long age = run.now() - born;
                check(count(a) == 1 && Math.abs(cooldown(a) - (300 - age)) <= 1, "Wrong network skill or tuning");
                note("network=two inputs count=1 age=" + age + " cooldown=" + cooldown(a));
                run.buy(a, A, "extend", 500, 500);
                check(marked(a, b, born + 150), "Reordered extension");
                run.buy(a, A, "refresh", 100, 100);
                check(cooldown(a) == 0 && marked(a, b, born + 150), "Reordered refresh");
                oldEntity = a.getId();
                oldId = a.getUUID();
                run.waitOfflineUntil = born + 150;
                run.send("leave");
            }
            case 13 -> {
                if (oldEntity == a.getId() || !Files.exists(Path.of("../pair_one/reconnected"))) return false;
                if (VARIANT.equals("f_return")) {
                    check(run.now() < offlineDeadline, "Expected rejoin before original expiry");
                    note("earlyRejoin=true remaining=" + (offlineDeadline - run.now()));
                }
                check(oldId.equals(a.getUUID()) && count(a) == 1 && view(a).get("current").getAsString().isEmpty(),
                        "Bad reconnect " + view(a));
                run.send("rejoined");
            }
            case 14 -> {
                check(a.isSpectator() && !skill(a, b), "Rejoin granted live actions");
                check(game.isRole(a, TMMRoles.getRole(A)), "Rejoin lost round role");
                GameUtils.revivePlayer(a, .5, 81, .5);
                a.removeEffect(ModEffects.SAFE_TIME);
                b.teleportTo(2.5, 81, .5);
                stage = 140;
                return false;
            }
            case 140 -> {
                note("revive active=" + PlayerParticipation.isActive(a) + " distance2=" + a.distanceToSqr(b)
                        + " cooldown=" + cooldown(a) + " effects=" + a.getActiveEffects() + " count=" + count(a));
                check(skill(a, b), "Cannot act after re-entry");
                run.buy(a, A, "refresh", 100, 0);
                check(cooldown(a) > 0, "Re-entry reset limit");
                var change = RoleChangeApi.instance().transform(a, RoleKey.of(TMMRoles.CIVILIAN.identifier()),
                        RoleChangeCause.OTHER);
                check(change.success() && game.isRole(a, TMMRoles.CIVILIAN), "Failed conversion " + change);
                check(!skill(a, b), "Role loss retained action");
                check(count(a) == 0, "Role loss retained state " + view(a));
                run.send("lost");
                stage = 14;
            }
            case 15 -> {
                run.finish();
                run.start(TMMRoles.getRole(A), TMMRoles.CIVILIAN);
                stage = 150;
                return false;
            }
            case 150 -> {
                check(count(a) == 0 && skill(a, b), "New game after role loss");
                run.send("death");
                stage = 15;
            }
            case 16 -> {
                run.kill(a);
                check(!skill(a, b) && !RolePacks.wins(a, TMMRoles.getRole(A))
                        && view(a).get("current").getAsString().isEmpty(), "Post-death action or intent");
                run.send("dead");
            }
            case 17 -> {
                run.finish();
                run.start(TMMRoles.CIVILIAN, TMMRoles.getRole(A));
                stage = 170;
                return false;
            }
            case 170 -> {
                check(count(b) == 0 && skill(b, a), "Swapped observer");
                run.send("swap_marked");
                stage = 17;
            }
            case 18 -> {
                // Silent writes bypass the regular v3 conversion callback. Reject immediately
                // and require the next content tick to remove any previous mirror.
                game.addRole(b, TMMRoles.CIVILIAN);
                check(!skill(b, a) && !RolePacks.wins(b, TMMRoles.getRole(A)), "Native assignment left access");
            }
            case 19 -> {
                check(count(b) == 0, "Native role-table replacement retained progress");
                run.send("swap_lost");
            }
            case 20 -> {
                run.finish();
                check(count(a) == 0 && count(b) == 0 && run.endings == 4, "Uncleared state or duplicate settlement");
                run.send("swap_clean");
            }
            case 21 -> run.start(TMMRoles.getRole(A), TMMRoles.CIVILIAN);
            case 22 -> {
                check(count(a) == 0 && skill(a, b), "Expected observer before target travel");
                start = run.now();
                run.send("target_marked");
            }
            case 23 -> {
                var nether = run.world.getServer().getLevel(Level.NETHER);
                check(nether != null && marked(a, b, start + 100) && run.now() < start + 100,
                        "Expected live target before travel");
                b.teleportTo(nether, .5, 81, .5, 0, 0);
                check(b.serverLevel() == nether && count(a) == 1 && cooldown(a) > 0
                        && view(a).get("current").getAsString().isEmpty() && view(a).get("until").getAsLong() == 0,
                        "Travelling target retained mark or reset owner's progress");
                run.send("target_away");
            }
            case 24 -> b.teleportTo(run.world, 2.5, 81, .5, 0, 0);
            case 25 -> {
                check(b.serverLevel() == run.world && count(a) == 1 && cooldown(a) > 0 && run.now() < start + 100
                        && view(a).get("current").getAsString().isEmpty(), "Restored a stale mark on target return");
                run.send("target_back");
            }
            case 26 -> {
                run.finish();
                check(run.endings == 5 && count(a) == 0, "Uncleared progress after target travel");
                run.start(TMMRoles.getRole(A), TMMRoles.CIVILIAN);
            }
            case 27 -> {
                check(count(a) == 0 && count(b) == 0 && skill(a, b), "Expected fresh travelling observer");
                start = run.now();
                check(marked(a, b, start + 100), "Missing live mark before travel");
                run.send("world_marked");
            }
            case 28 -> {
                var nether = run.world.getServer().getLevel(Level.NETHER);
                check(nether != null && marked(a, b, start + 100) && cooldown(a) > 0 && run.now() < start + 100,
                        "Travel must interrupt a live mark");
                a.teleportTo(nether, .5, 81, .5, 0, 0);
                check(a.serverLevel() == nether && count(a) == 0 && cooldown(a) == 0 && !skill(a, b),
                        "World change retained observer state or accepted a cross-world action");
            }
            case 29 -> {
                check(a.serverLevel().dimension() == Level.NETHER && b.serverLevel() == run.world
                        && count(a) == 0 && run.now() < start + 100, "Observer progress survived world switch");
                run.send("world_away");
            }
            case 30 -> a.teleportTo(run.world, .5, 81, .5, 0, 0);
            case 31 -> {
                check(a.serverLevel() == run.world && count(a) == 0 && cooldown(a) == 0 && !RolePacks.wins(a, TMMRoles.getRole(A))
                        && run.now() < start + 100, "Stale observer state on return");
                run.send("world_back");
            }
            case 32 -> {
                run.finish();
                check(run.endings == 6 && count(a) == 0 && count(b) == 0, "World switch changed settlement");
                run.send("world_clean");
            }
            case 33 -> { return true; }
            default -> throw new AssertionError("Invalid challenge step");
        }
        stage++;
        return false;
    }

    private void overlay(boolean valid) throws Exception {
        var server = run.world.getServer();
        var repo = server.getPackRepository();
        if (original == null) original = List.copyOf(repo.getSelectedIds());
        String name = valid ? "observer_300" : "observer_invalid";
        var path = Files.createDirectories(server.getWorldPath(LevelResource.DATAPACK_DIR).resolve(name));
        Files.writeString(path.resolve("pack.mcmeta"), """
                {"pack":{"pack_format":48,"description":"Observer verification data"}}
                """);
        var data = Files.createDirectories(path.resolve("data").resolve(A.getNamespace()).resolve("sre_roles"));
        Files.writeString(data.resolve("watch.json"), """
                {"load_mode":"merge","skills":[{"slot":"primary_g","handler":"%s:%s","cooldown_ticks":300,"initial_charges":-1}],
                 "components":{"starrailexpress:shop_catalog":{"entries":[
                    {"item":"minecraft:clock","offer_id":"extend","cost":500,"max_purchases":1},
                    {"item":"minecraft:clock","offer_id":"refresh","cost":100,"max_purchases":1}
                 ]}}}
                """.formatted(A.getNamespace(), valid ? "mark" : "missing"));
        repo.reload();
        var packs = new ArrayList<>(original);
        packs.add("file/" + name);
        var future = server.reloadResources(packs);
        server.managedBlock(future::isDone);
        future.join();
        note("loaded=" + name + " revision=" + RolePacks.revision());
    }

    private int tuning() { return RoleSkill.getDefinitions(TMMRoles.getRole(A)).getFirst().cooldownTicks(); }
    private int cooldown(ServerPlayer p) { return SREAbilityPlayerComponent.KEY.get(p).getSkillState(MARK).cooldown; }
    private JsonObject view(ServerPlayer p) { return slot(p, A.getNamespace() + ":progress").getAsJsonObject(); }
    private int count(ServerPlayer p) { return view(p).get("count").getAsInt(); }
    private boolean marked(ServerPlayer p, ServerPlayer target, long until) {
        return view(p).get("current").getAsString().equals(target.getUUID().toString())
                && view(p).get("until").getAsLong() == until;
    }
}
