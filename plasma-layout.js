const isManaged = (panel) => {
    panel.currentConfigGroup = ["PainelKDE"];
    return panel.readConfig("managed", false) === true;
};
const installed = knownWidgetTypes;
const pluginId = (widget) => {
    const id = typeof widget === "string" ? widget : widget.id;
    return installed.includes(id) ? id : "org.kde.plasma." + id;
};
const shortcuts = [];
for (const details of profile.panels) {
    for (const widget of details.widgets) {
        if (!installed.includes(pluginId(widget))) {
            throw new Error("Widget indisponível: " + pluginId(widget));
        }
    }
}

const old = panels();
const added = [];
try {
    for (const details of profile.panels) {
        const panel = new Panel;
        added.push(panel);
        panel.location = details.location;
        panel.height = details.height;
        panel.floating = details.floating;
        if (typeof panel.floatingApplets === "boolean") {
            panel.floatingApplets = details.floatingApplets ?? false;
        }
        panel.offset = details.offset ?? 0;
        panel.alignment = details.alignment;
        panel.opacity = details.opacity;
        panel.lengthMode = details.lengthMode;
        panel.hiding = details.hiding;
        for (const widget of details.widgets) {
            const applet = panel.addWidget(pluginId(widget));
            if (!applet) {
                throw new Error("Falha ao adicionar " + pluginId(widget));
            }
            if (typeof widget !== "string") {
                for (const section of widget.config || []) {
                    applet.currentConfigGroup = section.group;
                    for (const [key, value] of section.entries) {
                        applet.writeConfig(key, value);
                    }
                }
                applet.reloadConfig();
                if (widget.background && typeof applet.userBackgroundHints === "string") {
                    applet.userBackgroundHints = widget.background;
                }
                if (widget.shortcut) {
                    shortcuts.push([applet, widget.shortcut]);
                }
            }
        }
        if (details.lengthMode === "custom") {
            panel.length = details.length;
        }
        panel.currentConfigGroup = ["PainelKDE"];
        panel.writeConfig("managed", true);
    }
    if (profile.wallpaper) {
        for (const desktop of desktopsForActivity(currentActivity())) {
            desktop.wallpaperPlugin = "org.kde.image";
            desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
            desktop.writeConfig("Image", profile.wallpaper);
            desktop.reloadConfig();
        }
    }
    for (const panel of old) {
        if (isManaged(panel) || (profile.replace && panel.screen === 0)) {
            panel.remove();
        }
    }
    for (const [applet, shortcut] of shortcuts) {
        applet.globalShortcut = shortcut;
    }
    print("PAINEL_KDE_OK");
} catch (error) {
    for (const panel of added) {
        panel.remove();
    }
    throw error;
}
