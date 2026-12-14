import java.nio.file.*;
import java.util.*;

import net.minecraft.SharedConstants;
import net.minecraft.core.registries.Registries;
import net.minecraft.data.registries.VanillaRegistries;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.LevelHeightAccessor;
import net.minecraft.world.level.biome.Biomes;
import net.minecraft.world.level.biome.MultiNoiseBiomeSource;
import net.minecraft.world.level.biome.MultiNoiseBiomeSourceParameterLists;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.NoiseBasedChunkGenerator;
import net.minecraft.world.level.levelgen.NoiseGeneratorSettings;
import net.minecraft.world.level.levelgen.RandomState;

/**
 * Searches world seeds for a very large natural Dappled Forest with a gentle, dry spot in
 * its middle. Only asks the vanilla generator questions; no world is created.
 *
 *   java FindSeed <first seed> <count> <seconds>
 * prints one line per promising spot: SPOT seed x z surfaceY share128 share256 share384 roughness
 */
public class FindSeed {
    interface Probe {
        boolean dappled(int x, int z);
    }

    public static void main(String[] args) {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var registries = VanillaRegistries.createWorldLookup();
        var lists = registries.lookupOrThrow(Registries.MULTI_NOISE_BIOME_SOURCE_PARAMETER_LIST);
        var source = MultiNoiseBiomeSource.createFromPreset(lists.getOrThrow(MultiNoiseBiomeSourceParameterLists.OVERWORLD));
        var settings = registries.lookupOrThrow(Registries.NOISE_SETTINGS).getOrThrow(NoiseGeneratorSettings.OVERWORLD);
        var generator = new NoiseBasedChunkGenerator(source, settings);
        var noises = registries.lookupOrThrow(Registries.NOISE);
        var height = LevelHeightAccessor.create(-64, 384);

        long first = Long.parseLong(args[0]);
        int count = Integer.parseInt(args[1]);
        double best = 0, bestBiome = 0;
        long stop = System.currentTimeMillis() + Long.parseLong(args[2]) * 1000;
        long scanned = 0, hits = 0;
        for (long seed = first; seed < first + count && System.currentTimeMillis() < stop; seed++) {
            var state = RandomState.create(noises, seed, settings.value());
            var resolver = source.createCachingResolver(state);
            Probe biomes = (x, z) -> resolver.getNoiseBiome(x >> 2, 80 >> 2, z >> 2).is(Biomes.DAPPLED_FOREST);
            scanned++;
            // coarse pass around the origin
            for (int x = -1024; x <= 1024; x += 128) {
                for (int z = -1024; z <= 1024; z += 128) {
                    if (!biomes.dappled(x, z)) continue;
                    hits++;
                    double s128 = share(biomes, x, z, 128);
                    if (s128 < 0.6) continue;
                    double s256 = share(biomes, x, z, 256);
                    if (s256 < 0.4) continue;
                    double s384 = share(biomes, x, z, 384);
                    double score = s128 + 1.5 * s256 + s384;
                    if (score > bestBiome + 0.05) {
                        bestBiome = score;
                        System.out.printf("BIOME %d %d %d %.3f %.3f %.3f y=%d%n", seed, x, z, s128, s256, s384,
                            generator.getBaseHeight(x, z, Heightmap.Types.OCEAN_FLOOR_WG, height, state));
                    }
                    if (score < best - 0.12) continue;
                    // terrain: dry and gentle within 40 blocks
                    int low = 999, high = -999;
                    for (int dx = -40; dx <= 40 && low > 64; dx += 10) {
                        for (int dz = -40; dz <= 40; dz += 10) {
                            int y = generator.getBaseHeight(x + dx, z + dz, Heightmap.Types.OCEAN_FLOOR_WG, height, state);
                            low = Math.min(low, y);
                            high = Math.max(high, y);
                        }
                    }
                    if (low <= 64 || high - low > 9 || high > 110) continue;
                    best = Math.max(best, score);
                    int y = generator.getBaseHeight(x, z, Heightmap.Types.OCEAN_FLOOR_WG, height, state);
                    System.out.printf("SPOT %d %d %d %d %.3f %.3f %.3f %d score %.3f%n", seed, x, z, y, s128, s256, s384, high - low, score);
                }
            }
        }
        System.out.println("END scanned " + scanned + " seeds, dappled sample hits " + hits);
    }

    /** share of Dappled Forest among samples spread over a disc */
    static double share(Probe b, int cx, int cz, int radius) {
        int hit = 0, total = 0;
        int step = radius / 6;
        for (int dx = -radius; dx <= radius; dx += step) {
            for (int dz = -radius; dz <= radius; dz += step) {
                if (dx * dx + dz * dz > radius * radius) continue;
                total++;
                if (b.dappled(cx + dx, cz + dz)) hit++;
            }
        }
        return (double) hit / total;
    }
}
