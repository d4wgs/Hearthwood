import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import net.minecraft.client.renderer.item.ClientItem;
import net.minecraft.client.resources.model.cuboid.CuboidModel;

/** Reads every item definition and model in a resource pack with the game client's own parsers. */
public class CheckResources {
    public static void main(String[] args) throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        // the client registers these when it starts
        net.minecraft.client.color.item.ItemTintSources.bootstrap();
        net.minecraft.client.renderer.item.ItemModels.bootstrap();
        net.minecraft.client.renderer.item.properties.conditional.ConditionalItemModelProperties.bootstrap();
        net.minecraft.client.renderer.item.properties.select.SelectItemModelProperties.bootstrap();
        net.minecraft.client.renderer.item.properties.numeric.RangeSelectItemModelProperties.bootstrap();
        int bad = 0, models = 0, items = 0, fonts = 0;
        try (ZipFile zip = new ZipFile(args[0])) {
            for (ZipEntry e : Collections.list(zip.entries())) {
                String n = e.getName();
                if (!n.endsWith(".json") || !n.startsWith("assets/")) continue;
                String text = new String(zip.getInputStream(e).readAllBytes(), StandardCharsets.UTF_8);
                try {
                    if (n.contains("/models/")) {
                        CuboidModel.fromStream(new StringReader(text));
                        models++;
                    } else if (n.contains("/font/")) {
                        for (var provider : JsonParser.parseString(text).getAsJsonObject().getAsJsonArray("providers")) {
                            net.minecraft.client.gui.font.providers.GlyphProviderDefinition.Conditional.CODEC
                                .parse(JsonOps.INSTANCE, provider).getOrThrow();
                            fonts++;
                        }
                    } else if (n.contains("/items/")) {
                        ClientItem.CODEC.parse(JsonOps.INSTANCE, JsonParser.parseString(text)).getOrThrow();
                        items++;
                    }
                } catch (Throwable t) {
                    bad++;
                    System.out.println("BAD " + n + ": " + t);
                }
            }
        }
        System.out.println("parsed " + models + " models, " + items + " item definitions and " + fonts + " font providers, "
            + bad + " rejected");
        System.exit(bad == 0 && models > 0 && items > 0 ? 0 : 1);
    }
}
