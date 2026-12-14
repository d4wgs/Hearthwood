import java.io.*;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.function.BooleanSupplier;

import com.mojang.authlib.GameProfile;
import io.netty.channel.ChannelHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import net.minecraft.SharedConstants;
import net.minecraft.commands.CommandSource;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTestServer;
import net.minecraft.network.Connection;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.packs.repository.PackRepository;
import net.minecraft.server.packs.repository.ServerPacksSource;
import net.minecraft.world.level.storage.LevelStorageSource;

/**
 * Headless driver for the real 26.3 server engine (the built-in GameTestServer).
 * Reads one request per stdin line, answers with lines prefixed "@@".
 *   C <command>          run a command as the server
 *   T <n>                run n server ticks
 *   P <name>             add a fake player
 *   B <name> x y z       fake player breaks a block (real ServerPlayerGameMode path)
 *   L x y z              report sky/block light at a position
 *   S <name> x y z       block-breaking progress per tick for that player
 *   K <name> 0|1         release / hold sneak
 *   U <name> x y z       player uses the held item on the top face of that block
 *   D <name> 0|1         the player presses Q (1 = drop the whole stack), the real toss path
 *   A <name> <tag>       player attacks the nearest entity carrying that scoreboard tag
 *   I <name> <tag>       player right-clicks the nearest entity carrying that tag; answers "consumed menu"
 *   R <name>             player right-clicks the air with the held item; answers "consumed using"
 *   M <name>             the menu the player has open ("inventory" when none)
 *   X <name>             close the player's menu and stop using the item
 *   Q                    quit
 */
public class Harness {
    static PrintStream out;
    static MinecraftServer server;
    static final Map<String, ServerPlayer> players = new HashMap<>();
    static Method tickServer;
    static Method pollTask;

    public static void main(String[] args) throws Exception {
        out = new PrintStream(new FileOutputStream(FileDescriptor.out), true, "UTF-8");
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        Path universe = Paths.get(args[0]);
        LevelStorageSource source = LevelStorageSource.createDefault(universe);
        LevelStorageSource.LevelStorageAccess access = source.createAccess("w");
        PackRepository repo = ServerPacksSource.createPackRepository(access);
        server = GameTestServer.create(Thread.currentThread(), access, repo, Optional.empty(), false, 1);
        Field thread = find(MinecraftServer.class, "serverThread");
        thread.set(server, Thread.currentThread());
        Method init = server.getClass().getDeclaredMethod("initServer");
        init.setAccessible(true);
        if (!(Boolean) init.invoke(server)) throw new IllegalStateException("init failed");
        tickServer = server.getClass().getDeclaredMethod("tickServer", BooleanSupplier.class);
        tickServer.setAccessible(true);
        pollTask = MinecraftServer.class.getDeclaredMethod("pollTask");
        pollTask.setAccessible(true);
        tick(100);
        out.println("@@READY");
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        String line;
        while ((line = in.readLine()) != null) {
            try {
                if (line.equals("Q")) break;
                String arg = line.length() > 2 ? line.substring(2) : "";
                switch (line.charAt(0)) {
                    case 'C' -> command(arg);
                    case 'T' -> { tick(Integer.parseInt(arg.trim())); out.println("@@OK"); }
                    case 'P' -> { addPlayer(arg.trim()); out.println("@@OK"); }
                    case 'B' -> {
                        String[] p = arg.trim().split(" ");
                        ServerPlayer sp = players.get(p[0]);
                        boolean ok = sp.gameMode.destroyBlock(new BlockPos(Integer.parseInt(p[1]), Integer.parseInt(p[2]), Integer.parseInt(p[3])));
                        out.println("@@OK " + ok);
                    }
                    case 'L' -> {
                        String[] p = arg.trim().split(" ");
                        BlockPos pos = new BlockPos(Integer.parseInt(p[0]), Integer.parseInt(p[1]), Integer.parseInt(p[2]));
                        var level = server.overworld();
                        out.println("@@OK " + level.getBrightness(net.minecraft.world.level.LightLayer.SKY, pos) + " "
                            + level.getBrightness(net.minecraft.world.level.LightLayer.BLOCK, pos));
                    }
                    case 'S' -> {
                        String[] p = arg.trim().split(" ");
                        ServerPlayer sp = players.get(p[0]);
                        BlockPos pos = new BlockPos(Integer.parseInt(p[1]), Integer.parseInt(p[2]), Integer.parseInt(p[3]));
                        var level = sp.level();
                        out.println("@@OK " + level.getBlockState(pos).getDestroyProgress(sp, level, pos));
                    }
                    case 'K' -> {
                        String[] p = arg.trim().split(" ");
                        players.get(p[0]).setShiftKeyDown(p[1].equals("1"));
                        out.println("@@OK");
                    }
                    case 'U' -> {
                        String[] p = arg.trim().split(" ");
                        ServerPlayer sp = players.get(p[0]);
                        BlockPos pos = new BlockPos(Integer.parseInt(p[1]), Integer.parseInt(p[2]), Integer.parseInt(p[3]));
                        var hit = new net.minecraft.world.phys.BlockHitResult(
                            new net.minecraft.world.phys.Vec3(pos.getX() + 0.5, pos.getY() + 1, pos.getZ() + 0.5),
                            net.minecraft.core.Direction.UP, pos, false);
                        var hand = net.minecraft.world.InteractionHand.MAIN_HAND;
                        var result = sp.gameMode.useItemOn(sp, sp.level(), sp.getItemInHand(hand), hand, hit);
                        out.println("@@OK " + result.consumesAction());
                    }
                    case 'A' -> {
                        String[] p = arg.trim().split(" ");
                        ServerPlayer sp = players.get(p[0]);
                        var target = nearest(sp, p[1]);
                        if (target != null) sp.attack(target);
                        out.println("@@OK " + (target != null));
                    }
                    case 'I' -> {
                        // right-click the nearest entity carrying this tag; reports the result and the open menu
                        String[] p = arg.trim().split(" ");
                        ServerPlayer sp = players.get(p[0]);
                        var target = nearest(sp, p[1]);
                        if (target == null) { out.println("@@OK none none"); continue; }
                        var hand = net.minecraft.world.InteractionHand.MAIN_HAND;
                        var held = sp.getItemInHand(hand).copy();
                        var result = sp.interactOn(target, hand, target.position());
                        // what the game's packet handler does next: the advancement trigger
                        if (result instanceof net.minecraft.world.InteractionResult.Success ok)
                            net.minecraft.advancements.triggers.CriteriaTriggers.PLAYER_INTERACTED_WITH_ENTITY.trigger(
                                sp, ok.wasItemInteraction() ? held : net.minecraft.world.item.ItemStack.EMPTY, target);
                        out.println("@@OK " + result.consumesAction() + " " + menu(sp));
                    }
                    case 'R' -> {
                        // right-click the air with the held item
                        ServerPlayer sp = players.get(arg.trim());
                        var hand = net.minecraft.world.InteractionHand.MAIN_HAND;
                        var result = sp.gameMode.useItem(sp, sp.level(), sp.getItemInHand(hand), hand);
                        out.println("@@OK " + result.consumesAction() + " " + sp.isUsingItem());
                    }
                    case 'M' -> out.println("@@OK " + menu(players.get(arg.trim())));
                    case 'X' -> {
                        ServerPlayer sp = players.get(arg.trim());
                        sp.closeContainer();
                        sp.stopUsingItem();
                        out.println("@@OK");
                    }
                    case 'D' -> {
                        String[] p = arg.trim().split(" ");
                        players.get(p[0]).drop(p[1].equals("1"));
                        out.println("@@OK");
                    }
                    default -> out.println("@@ERR unknown request");
                }
            } catch (Throwable t) {
                Throwable c = t instanceof InvocationTargetException ? t.getCause() : t;
                c.printStackTrace(out);
                out.println("@@ERR " + c);
            }
        }
        Runtime.getRuntime().halt(0);
    }

    static net.minecraft.world.entity.Entity nearest(ServerPlayer sp, String tag) {
        net.minecraft.world.entity.Entity target = null;
        for (var e : sp.level().getAllEntities())
            if (e.entityTags().contains(tag) && (target == null || e.distanceToSqr(sp) < target.distanceToSqr(sp))) target = e;
        return target;
    }

    static String menu(ServerPlayer sp) {
        if (sp.containerMenu == sp.inventoryMenu) return "inventory";
        try { return String.valueOf(net.minecraft.core.registries.BuiltInRegistries.MENU.getKey(sp.containerMenu.getType())); }
        catch (Throwable t) { return sp.containerMenu.getClass().getSimpleName(); }
    }

    static Field find(Class<?> c, String name) throws Exception {
        Field f = c.getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }

    static void tick(int n) throws Exception {
        for (int i = 0; i < n; i++) {
            var sw = (com.google.common.base.Stopwatch) find(server.getClass(), "stopwatch").get(server);
            if (!sw.isRunning()) sw.start();
            // chunk tasks are only polled while the server thinks the tick has spare time
            find(MinecraftServer.class, "nextTickTimeNanos").setLong(server, System.nanoTime() + 200_000_000L);
            tickServer.invoke(server, (BooleanSupplier) () -> true);
            // a real client connection drives the player's own tick (pose, equipment effects)
            for (ServerPlayer p : server.getPlayerList().getPlayers()) p.doTick();
            while ((Boolean) pollTask.invoke(server)) { }
            for (int idle = 0; idle < 3; ) {
                boolean worked = false;
                for (var level : server.getAllLevels()) while (level.getChunkSource().pollTask()) worked = true;
                if (worked) idle = 0; else { idle++; Thread.sleep(1); }
            }
        }
    }

    static void command(String cmd) {
        final List<String> msgs = new ArrayList<>();
        final String[] result = {"none"};
        CommandSource src = new CommandSource() {
            public void sendSystemMessage(Component c) { msgs.add(c.getString().replace("\n", " ")); }
            public boolean acceptsSuccess() { return true; }
            public boolean acceptsFailure() { return true; }
            public boolean shouldInformAdmins() { return false; }
        };
        CommandSourceStack stack = server.createCommandSourceStack().withSource(src)
            .withCallback((ok, v) -> result[0] = (ok ? "1 " : "0 ") + v);
        server.getCommands().performPrefixedCommand(stack, cmd);
        for (String m : msgs) out.println("@@MSG " + m);
        out.println("@@OK " + result[0]);
    }

    static void addPlayer(String name) {
        var level = server.overworld();
        GameProfile profile = new GameProfile(UUID.nameUUIDFromBytes(name.getBytes()), name);
        CommonListenerCookie cookie = CommonListenerCookie.createInitial(profile, false);
        ServerPlayer p = new ServerPlayer(server, level, profile, cookie.clientInformation());
        Connection conn = new Connection(PacketFlow.SERVERBOUND);
        new EmbeddedChannel(new ChannelHandler[]{conn});
        server.getPlayerList().placeNewPlayer(conn, p, cookie);
        players.put(name, p);
    }
}
