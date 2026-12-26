package net.autototem;

import com.mojang.blaze3d.platform.InputConstants;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;

/**
 * Auto Totem: keeps a Totem of Undying in the offhand.
 *
 * Hotkeys: O toggles the mod, B opens the settings (both can be rebound in the controls menu).
 */
public class AutoTotemClient implements ClientModInitializer {

    public static final String MOD_ID = "autototem";

    private static KeyMapping toggleKey;
    private static KeyMapping menuKey;

    private static AutoTotemConfig config;
    private static boolean enabled = true;

    private final TotemLogic logic = new TotemLogic();

    @Override
    public void onInitializeClient() {
        config = AutoTotemConfig.load();
        enabled = config.enabled;
        AutoTotemSound.reload(config);

        KeyMapping.Category category = KeyMapping.Category.register(
                ResourceLocation.fromNamespaceAndPath(MOD_ID, "main")
        );

        toggleKey = KeyBindingHelper.registerKeyBinding(new KeyMapping(
                "key.autototem.toggle",
                InputConstants.Type.KEYSYM,
                InputConstants.KEY_O,
                category
        ));
        menuKey = KeyBindingHelper.registerKeyBinding(new KeyMapping(
                "key.autototem.menu",
                InputConstants.Type.KEYSYM,
                InputConstants.KEY_B,
                category
        ));

        ClientTickEvents.END_CLIENT_TICK.register(this::onClientTick);

        HudElementRegistry.addLast(
                ResourceLocation.fromNamespaceAndPath(MOD_ID, "hud"),
                AutoTotemClient::renderHud
        );
    }

    public static AutoTotemConfig getConfig() {
        return config;
    }

    public static void saveConfig() {
        AutoTotemConfig.save(config);
    }

    public static boolean isEnabled() {
        return enabled;
    }

    public static void setEnabled(boolean value) {
        enabled = value;
        config.enabled = value;
        saveConfig();
    }

    /** Name of the key currently bound to the toggle action, for display in the settings screen. */
    public static String getToggleKeyName() {
        return toggleKey == null ? "O" : toggleKey.getTranslatedKeyMessage().getString();
    }

    private void onClientTick(Minecraft client) {
        while (toggleKey.consumeClick()) {
            setEnabled(!enabled);
            if (client.player != null) {
                client.player.displayClientMessage(Component.translatable(
                        enabled ? "message.autototem.enabled" : "message.autototem.disabled"), true);
            }
        }

        while (menuKey.consumeClick()) {
            if (client.screen == null) {
                client.setScreen(new AutoTotemConfigScreen(null));
            }
        }

        logic.tick(client, config, enabled);
    }

    /** HUD elements are not hidden automatically, so F1 and open screens are checked by hand. */
    private static void renderHud(GuiGraphics graphics, DeltaTracker deltaTracker) {
        Minecraft client = Minecraft.getInstance();
        if (client.player == null || client.options.hideGui || client.screen != null) {
            return;
        }

        if (config.statsHud.enabled) {
            StatsHud.render(graphics, client, config.statsHud);
        }
        NotificationHud.render(graphics, client, config.notificationHud);
    }
}
