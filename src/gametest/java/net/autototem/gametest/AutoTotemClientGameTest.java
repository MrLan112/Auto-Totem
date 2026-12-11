package net.autototem.gametest;

import net.autototem.AutoTotemClient;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

/**
 * End-to-end check that the mod really moves a totem into the offhand.
 *
 * <p>Run it with {@code ./gradlew runClientGameTest}. The test creates a flat survival
 * world, gives the player a totem and then checks both the normal and the health
 * threshold mode against a real integrated server.
 */
@SuppressWarnings("UnstableApiUsage")
public class AutoTotemClientGameTest implements FabricClientGameTest {

    private static final int TIMEOUT = 200;

    @Override
    public void runTest(ClientGameTestContext context) {
        try (TestSingleplayerContext singleplayer = context.worldBuilder()
                .adjustSettings(settings -> {
                    settings.setGameMode(WorldCreationUiState.SelectedGameMode.SURVIVAL);
                    settings.setAllowCommands(true);
                })
                .create()) {
            singleplayer.getConnection().waitForChunksRender();

            AutoTotemClient.setEnabled(true);
            AutoTotemClient.getConfig().equipDelayTicks = 0;
            AutoTotemClient.getConfig().healthThreshold.enabled = false;

            // ---------------------------------------------------------- normal mode
            singleplayer.getServer().runCommand("clear @a");
            singleplayer.getServer().runCommand("give @a minecraft:totem_of_undying");
            context.waitFor(client -> client.player != null
                    && client.player.getOffhandItem().is(Items.TOTEM_OF_UNDYING), TIMEOUT);
            System.out.println("[AutoTotem gametest] normal mode equipped the totem");

            // ------------------------------------------------------- threshold mode
            AutoTotemClient.getConfig().healthThreshold.enabled = true;
            AutoTotemClient.getConfig().healthThreshold.hearts = 2.0f;

            singleplayer.getServer().runCommand("clear @a");
            context.waitFor(client -> client.player != null
                    && client.player.getOffhandItem().isEmpty(), TIMEOUT);
            singleplayer.getServer().runCommand("give @a minecraft:totem_of_undying");

            // Healthy player: the totem must stay in the inventory.
            context.waitTicks(40);
            assertTrue(context, client -> client.player != null
                            && client.player.getOffhandItem().isEmpty()
                            && countTotems(client.player) == 1,
                    "a healthy player must not equip the totem in threshold mode");

            // Damage the player down to half a heart: now the totem has to be equipped.
            singleplayer.getServer().runCommand("damage @p 19 minecraft:generic");
            context.waitFor(client -> client.player != null
                    && client.player.getOffhandItem().is(Items.TOTEM_OF_UNDYING), TIMEOUT);
            System.out.println("[AutoTotem gametest] threshold mode equipped the totem after damage");

            // Heal fully: the totem goes back to the inventory, the offhand is empty again.
            singleplayer.getServer().runCommand("effect give @a minecraft:instant_health 1 10");
            context.waitFor(client -> client.player != null
                    && client.player.getOffhandItem().isEmpty(), TIMEOUT);
            assertTrue(context, client -> client.player != null && countTotems(client.player) == 1,
                    "the totem must return to the inventory after healing");
            System.out.println("[AutoTotem gametest] threshold mode returned the totem after healing");

            // The settings screen uses custom drawing code, so opening it must not crash either.
            context.setScreen(() -> new net.autototem.AutoTotemConfigScreen(null));
            context.waitForScreen(net.autototem.AutoTotemConfigScreen.class);
            context.waitTicks(5);
            context.takeScreenshot("autototem-config-screen");
            context.runOnClient(client -> client.gui.setScreen(null));
            context.waitForScreen(null);
            System.out.println("[AutoTotem gametest] settings screen rendered");

            context.takeScreenshot("autototem-gametest");
        }
    }

    private static int countTotems(net.minecraft.client.player.LocalPlayer player) {
        int count = player.getOffhandItem().is(Items.TOTEM_OF_UNDYING)
                ? player.getOffhandItem().getCount() : 0;
        for (ItemStack stack : player.getInventory().getNonEquipmentItems()) {
            if (stack.is(Items.TOTEM_OF_UNDYING)) {
                count += stack.getCount();
            }
        }
        return count;
    }

    private static void assertTrue(ClientGameTestContext context,
                                   java.util.function.Predicate<net.minecraft.client.Minecraft> condition,
                                   String message) {
        Boolean result = context.computeOnClient(client -> condition.test(client));
        if (!Boolean.TRUE.equals(result)) {
            throw new AssertionError(message);
        }
    }
}
