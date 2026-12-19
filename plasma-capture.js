const trayPlugin = "org.kde.plasma.systemtray";
const trayKeys = ["extraItems", "hiddenItems", "shownItems", "showAllItems",
                  "iconSpacing", "scaleIconsToFit", "iconSize", "shownIcons"];
const views = ConfigFile("plasmashellrc", "PlasmaViews");

function widgetSettings(widget, group, output) {
    widget.currentConfigGroup = group;
    const keys = widget.configKeys;
    const children = widget.configGroups;
    const entries = keys.map(key => [key, widget.readConfig(key, "")]);
    if (entries.length) {
        output.push({group, entries});
    }
    for (const child of children) {
        if (child !== "Applets") {
            widgetSettings(widget, group.concat(child), output);
        }
    }
}

function captureWidget(widget) {
    const config = [];
    if (widget.type === trayPlugin) {
        widget.currentConfigGroup = ["General"];
        const entries = widget.configKeys.filter(key => trayKeys.includes(key))
            .map(key => [key, widget.readConfig(key, "")]);
        if (entries.length) {
            config.push({group: ["General"], entries});
        }
    } else {
        widgetSettings(widget, [], config);
    }
    return {id: widget.type, config, shortcut: widget.globalShortcut,
            background: widget.userBackgroundHints || ""};
}

print(JSON.stringify(panels().filter(panel => panel.screen === 0).map(panel => {
    const panelView = ConfigFile(views, "Panel " + panel.id);
    return {
        location: panel.location, lengthMode: panel.lengthMode, length: Math.max(1, panel.length),
        height: panel.height, alignment: panel.alignment, offset: panel.offset, opacity: panel.opacity,
        hiding: panelView.readEntry("panelVisibility", "") === "3" ? "windowsgobelow" : panel.hiding,
        floating: panel.floating, floatingApplets: Boolean(panel.floatingApplets),
        widgets: panel.widgets().sort((first, second) => first.index - second.index).map(captureWidget)
    };
})));
