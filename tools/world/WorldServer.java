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
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.gametest.framework.GameTestServer;
import net.minecraft.network.Connection;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.WorldLoader;
import net.minecraft.server.WorldStem;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.packs.repository.PackRepository;
import net.minecraft.server.packs.repository.ServerPacksSource;
import net.minecraft.server.permissions.LevelBasedPermissionSet;
import net.minecraft.util.Util;
import net.minecraft.world.Difficulty;
import net.minecraft.world.flag.FeatureFlags;
import net.minecraft.world.level.DataPackConfig;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.dimension.LevelStem;
import net.minecraft.world.level.levelgen.WorldDimensions;
import net.minecraft.world.level.levelgen.WorldGenSettings;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.minecraft.world.level.storage.LevelDataAndDimensions;
import net.minecraft.world.level.storage.LevelStorageSource;
import net.minecraft.world.level.storage.PrimaryLevelData;

import com.mojang.serialization.Lifecycle;

/**
 * Creates (or reopens) a normal survival world with the real 26.3 server code and takes
 * requests on stdin. Used to build the "Forest Regrowth (2)" save.
 *
 *   java WorldServer <saves folder> <world name> new <seed> | open
 *
 *   C <command>              run a command as the server
 *   T <n>                    run n ticks
 *   P <name>                 add a simulated player
 *   B <name> x y z           simulated player breaks a block
 *   V x1 y1 z1 x2 y2 z2      list every non-air block in a box
 *   H x1 z1 x2 z2 step       ground height, ground block, water and biome per column
 *   W                        save everything, close the world and exit
 */
public class WorldServer {
    static PrintStream out;
    static MinecraftServer server;
    static LevelStorageSource.LevelStorageAccess access;
    static final Map<String, ServerPlayer> players = new HashMap<>();

    public static void main(String[] args) throws Exception {
        out = new PrintStream(new FileOutputStream(FileDescriptor.out), true, "UTF-8");
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        LevelStorageSource source = LevelStorageSource.createDefault(Paths.get(args[0]));
        String name = args[1];
        boolean create = args[2].equals("new");
        long seed = create ? Long.parseLong(args[3]) : 0;
        access = source.createAccess(name);
        PackRepository repo = ServerPacksSource.createPackRepository(access);
        repo.reload();

        WorldDataConfiguration wanted = new WorldDataConfiguration(new DataPackConfig(
            Arrays.stream(("vanilla," + System.getenv().getOrDefault("SVMC_PACK", "SVMC_Forest1.zip")).split(","))
                .map(p -> p.equals("vanilla") ? p : "file/" + p).toList(),
            List.of("minecart_improvements", "redstone_experiments", "trade_rebalance")), FeatureFlags.DEFAULT_FLAGS);
        final com.mojang.serialization.Dynamic<?> tag = create ? null : access.getUnfixedDataTag(false);
        WorldLoader.PackConfig packs = new WorldLoader.PackConfig(repo, wanted, false, create);
        WorldLoader.InitConfig init = new WorldLoader.InitConfig(packs, Commands.CommandSelection.DEDICATED, LevelBasedPermissionSet.OWNER);
        LevelSettings settings = new LevelSettings(name, GameType.SURVIVAL,
            new LevelSettings.DifficultySettings(Difficulty.NORMAL, false, false), true, wanted);

        WorldStem stem = Util.blockUntilDone(executor -> WorldLoader.load(init, context -> {
            if (create) {
                WorldDimensions dimensions = WorldPresets.createNormalWorldDimensions(context.datapackWorldRegistries());
                MappedRegistry<LevelStem> none = new MappedRegistry<>(Registries.LEVEL_STEM, Lifecycle.stable());
                WorldDimensions.Complete complete = dimensions.bake(none.freeze());
                var data = new PrimaryLevelData(settings, complete.specialWorldProperty(), complete.lifecycle());
                var gen = new WorldGenSettings(new WorldOptions(seed, true, false), dimensions);
                return new WorldLoader.DataLoadOutput<>(new LevelDataAndDimensions.WorldDataAndGenSettings(data, gen),
                    complete.dimensionsRegistryAccess());
            }
            var stems = context.datapackDimensions().lookupOrThrow(Registries.LEVEL_STEM);
            LevelDataAndDimensions loaded = LevelStorageSource.getLevelDataAndDimensions(access, tag,
                context.dataConfiguration(), stems, context.datapackWorldRegistries());
            out.println("@@LIFE " + loaded.dimensions().lifecycle());
            return new WorldLoader.DataLoadOutput<>(loaded.worldDataAndGenSettings(), loaded.dimensions().dimensionsRegistryAccess());
        }, WorldStem::new, Util.backgroundExecutor(), executor)).get();

        // the built-in test server is the one MinecraftServer that runs without a dedicated setup
        Constructor<GameTestServer> constructor = GameTestServer.class.getDeclaredConstructor(Thread.class,
            LevelStorageSource.LevelStorageAccess.class, PackRepository.class, WorldStem.class, Optional.class, boolean.class, int.class);
        constructor.setAccessible(true);
        server = constructor.newInstance(Thread.currentThread(), access, repo, stem, Optional.empty(), false, 1);
        field(MinecraftServer.class, "serverThread").set(server, Thread.currentThread());
        // an idle tracker stops the test runner from moving the spawn or touching forced chunks
        Class<?> tracker = Class.forName("net.minecraft.gametest.framework.MultipleTestTracker");
        Constructor<?> empty = tracker.getDeclaredConstructor();
        empty.setAccessible(true);
        field(GameTestServer.class, "testTracker").set(server, empty.newInstance());
        Method start = GameTestServer.class.getDeclaredMethod("initServer");
        start.setAccessible(true);
        if (!(Boolean) start.invoke(server)) throw new IllegalStateException("init failed");
        tick(20);
        out.println("@@READY");

        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        String line;
        while ((line = in.readLine()) != null) {
            try {
                String arg = line.length() > 2 ? line.substring(2) : "";
                String[] p = arg.trim().split(" ");
                switch (line.charAt(0)) {
                    case 'C' -> command(arg);
                    case 'T' -> { tick(Integer.parseInt(p[0])); out.println("@@OK"); }
                    case 'P' -> {
                        // join where the real game would put a new player
                        var level = server.overworld();
                        var spot = net.minecraft.server.level.PlayerSpawnFinder.findSpawn(level, level.getRespawnData().pos());
                        for (int i = 0; i < 400 && !spot.isDone(); i++) tick(1);
                        var at = spot.get();
                        out.println("@@MSG spawn " + at.x + " " + at.y + " " + at.z);
                        addPlayer(p[0], at);
                        out.println("@@OK");
                    }
                    case 'B' -> out.println("@@OK " + players.get(p[0]).gameMode.destroyBlock(pos(p, 1)));
                    case 'V' -> {
                        var level = server.overworld();
                        BlockPos a = pos(p, 0), b = pos(p, 3);
                        for (BlockPos at : BlockPos.betweenClosed(a, b)) {
                            var state = level.getBlockState(at);
                            if (state.isAir()) continue;
                            var axis = net.minecraft.world.level.block.RotatedPillarBlock.AXIS;
                            out.println("@@V " + at.getX() + " " + at.getY() + " " + at.getZ() + " "
                                + BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath() + " "
                                + (state.hasProperty(axis) ? state.getValue(axis).getSerializedName() : "-"));
                        }
                        out.println("@@OK");
                    }
                    case 'H' -> {
                        var level = server.overworld();
                        int step = Integer.parseInt(p[4]);
                        for (int x = Integer.parseInt(p[0]); x <= Integer.parseInt(p[2]); x += step) {
                            for (int z = Integer.parseInt(p[1]); z <= Integer.parseInt(p[3]); z += step) {
                                int y = level.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.OCEAN_FLOOR, x, z) - 1;
                                var at = new BlockPos(x, y, z);
                                while (y > level.getMinY()) {
                                    var state = level.getBlockState(at);
                                    if (!state.getCollisionShape(level, at).isEmpty() && !state.is(net.minecraft.tags.BlockTags.LEAVES)
                                            && !state.is(net.minecraft.tags.BlockTags.LOGS)) break;
                                    at = new BlockPos(x, --y, z);
                                }
                                boolean water = !level.getFluidState(at.above()).isEmpty();
                                String biome = level.getBiome(at.above()).unwrapKey().map(k -> k.identifier().getPath()).orElse("?");
                                out.println("@@H " + x + " " + z + " " + y + " "
                                    + BuiltInRegistries.BLOCK.getKey(level.getBlockState(at).getBlock()).getPath()
                                    + " " + (water ? 1 : 0) + " " + biome + " "
                                    + (level.getBlockState(at.above()).is(net.minecraft.tags.BlockTags.LOGS) ? 1 : 0));
                            }
                        }
                        out.println("@@OK");
                    }
                    case 'W' -> {
                        boolean ok = server.saveEverything(false, true, true);
                        Method stop = MinecraftServer.class.getDeclaredMethod("stopServer");
                        stop.setAccessible(true);
                        stop.invoke(server);
                        out.println("@@OK " + ok);
                        Runtime.getRuntime().halt(0);
                    }
                    default -> out.println("@@ERR unknown request");
                }
            } catch (Throwable t) {
                Throwable c = t instanceof InvocationTargetException ? t.getCause() : t;
                c.printStackTrace(out);
                out.println("@@ERR " + c);
            }
        }
        Runtime.getRuntime().halt(1);
    }

    static BlockPos pos(String[] p, int i) {
        return new BlockPos(Integer.parseInt(p[i]), Integer.parseInt(p[i + 1]), Integer.parseInt(p[i + 2]));
    }

    static Field field(Class<?> c, String name) throws Exception {
        Field f = c.getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }

    static void tick(int n) throws Exception {
        Method tickServer = GameTestServer.class.getDeclaredMethod("tickServer", BooleanSupplier.class);
        tickServer.setAccessible(true);
        Method pollTask = MinecraftServer.class.getDeclaredMethod("pollTask");
        pollTask.setAccessible(true);
        for (int i = 0; i < n; i++) {
            var watch = (com.google.common.base.Stopwatch) field(GameTestServer.class, "stopwatch").get(server);
            if (!watch.isRunning()) watch.start();
            field(MinecraftServer.class, "nextTickTimeNanos").setLong(server, System.nanoTime() + 200_000_000L);
            tickServer.invoke(server, (BooleanSupplier) () -> true);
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
        final List<String> messages = new ArrayList<>();
        final String[] result = {"none"};
        CommandSource src = new CommandSource() {
            public void sendSystemMessage(Component c) { messages.add(c.getString().replace("\n", " ")); }
            public boolean acceptsSuccess() { return true; }
            public boolean acceptsFailure() { return true; }
            public boolean shouldInformAdmins() { return false; }
        };
        CommandSourceStack stack = server.createCommandSourceStack().withSource(src)
            .withCallback((ok, v) -> result[0] = (ok ? "1 " : "0 ") + v);
        server.getCommands().performPrefixedCommand(stack, cmd);
        for (String m : messages) out.println("@@MSG " + m);
        out.println("@@OK " + result[0]);
    }

    static void addPlayer(String name, net.minecraft.world.phys.Vec3 at) {
        var level = server.overworld();
        GameProfile profile = new GameProfile(UUID.nameUUIDFromBytes(name.getBytes()), name);
        CommonListenerCookie cookie = CommonListenerCookie.createInitial(profile, false);
        ServerPlayer p = new ServerPlayer(server, level, profile, cookie.clientInformation());
        Connection conn = new Connection(PacketFlow.SERVERBOUND);
        new EmbeddedChannel(new ChannelHandler[]{conn});
        p.setPos(at.x, at.y, at.z);
        server.getPlayerList().placeNewPlayer(conn, p, cookie);
        players.put(name, p);
    }
}
