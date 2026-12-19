from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image

from paleta import compose_scheme, dominant_color
from terminal import contrast, render_colors


class PaletteTests(TestCase):
    def test_usa_cor_majoritaria_ignora_area_transparente(self):
        with TemporaryDirectory() as folder:
            filename = Path(folder) / "sample.png"
            image = Image.new("RGBA", (64, 64), (20, 120, 170, 255))
            image.paste((255, 0, 0, 0), (0, 0, 64, 31))
            image.paste((255, 40, 10, 255), (0, 31, 8, 64))
            image.save(filename)
            self.assertEqual(dominant_color(filename), (20, 120, 170))

    def test_esquema_preserva_grupos_e_controla_a_tonalizacao(self):
        original = "[Colors:Window]\nBackgroundNormal=40,40,40\n\n[General]\nName=Base\nName[pt]=Base\n\n[WM]\nfoo=bar\n"
        with TemporaryDirectory() as folder:
            base = Path(folder) / "base.colors"
            base.write_text(original)
            tinted = compose_scheme(base, "tint", 45)
            accent = compose_scheme(base, "accent", 45)
        self.assertIn("TintFactor=0.45", tinted)
        self.assertNotIn("TintFactor", accent)
        self.assertNotIn("Name[pt]", tinted)
        self.assertIn("TitlebarIsAccentColored=true", accent)
        self.assertIn("[WM]\nfoo=bar", tinted)

    def test_paleta_do_terminal_conserva_alfa_e_cursor_legivel(self):
        config, css = render_colors({"dark": True, "accent": "#80dfcb", "opacity": 84}, (70, 35, 18))
        values = dict(line.split(" = ") for line in config.splitlines())

        def rgb(value):
            return tuple(int(value[index:index + 2], 16) for index in (1, 3, 5))

        self.assertEqual(values["background"], values["window-titlebar-background"])
        self.assertGreaterEqual(contrast(rgb(values["background"]), rgb(values["cursor-color"])), 3)
        self.assertIn(".window toolbarview > .top-bar", css)
        self.assertIn("0.84", css)
        self.assertIn("0.90", css)

    def test_restaura_estilo_antigo_uma_vez_e_conserva_nas_trocas(self):
        from contextlib import nullcontext
        from unittest.mock import patch

        import paleta

        with TemporaryDirectory() as folder:
            folder = Path(folder)
            base = folder / "original.colors"
            base.write_text("[General]\nName=Oxygen Dark\n")
            baseline = folder / "baseline.json"
            baseline.write_text('{"scheme":"OxygenDark","accent":"","native_accent":"",'
                                '"theme":"oxygen","decoration":"org.kde.breeze","decoration_theme":"Breeze"}')
            options = {"mode": "tint", "strength": 36, "terminal": False}
            keys = {(*paleta.GLOBAL_GROUP, "ColorScheme"): paleta.SCHEME,
                    ("plasmarc", "Theme", "name"): "default",
                    (*paleta.DECORATION_GROUP, "library"): "org.kde.breeze",
                    (*paleta.DECORATION_GROUP, "theme"): "Breeze"}
            with (
                patch.object(paleta, "BASELINE", baseline),
                patch.object(paleta, "APPLIED", folder / "applied.json"),
                patch.object(paleta, "SCHEME_FILE", folder / "generated.colors"),
                patch.object(paleta, "lock", side_effect=nullcontext),
                patch.object(paleta, "read_key", side_effect=lambda *key: keys.get(key, "")),
                patch.object(paleta, "scheme_source", return_value=base),
                patch.object(paleta, "dominant_color", side_effect=[(50, 150, 200), (200, 75, 35)]),
                patch.object(paleta, "tint_terminal"),
                patch.object(paleta, "dbus") as dbus,
                patch.object(paleta, "command") as command,
            ):
                first = paleta.apply_wallpaper_palette("first.png", options)
                next_color = paleta.apply_wallpaper_palette("next.png", options)
            self.assertNotEqual(first, next_color)
            theme_calls = [call.args for call in command.call_args_list
                           if call.args[0] == "plasma-apply-desktoptheme"]
            self.assertEqual(theme_calls, [("plasma-apply-desktoptheme", "oxygen")])
            self.assertNotIn("theme", paleta.read_state(baseline))
            dbus.assert_not_called()

    def test_prioridades_substituem_a_regra_global_por_grupo(self):
        from paleta import settings, wallpaper_roles

        global_config = {"palette_mode": "tint", "palette_terminal": True}
        active = {"priorities": {"accent": "theme", "titlebars": "theme", "terminal": "inherit"}}
        self.assertEqual(wallpaper_roles(settings(global_config, active)), {
            "accent": False, "surfaces": True, "titlebars": False, "terminal": True,
        })
        self.assertEqual(wallpaper_roles(settings(
            {"palette_mode": "fixed"}, {"priorities": {"titlebars": "wallpaper"}}
        )), {"accent": False, "surfaces": False, "titlebars": True, "terminal": False})

    def test_tonaliza_superficies_sem_alterar_cores_fixas(self):
        from paleta import compose_prioritized_scheme

        original = """[Colors:Window]
BackgroundNormal=40,40,40
ForegroundNormal=220,220,220
[Colors:Header]
BackgroundNormal=60,53,45
[Colors:Selection]
BackgroundNormal=180,130,50
[General]
Name=Base
[WM]
activeBackground=60,53,45
"""
        with TemporaryDirectory() as folder:
            base = Path(folder) / "mixed.colors"
            base.write_text(original)
            scheme = compose_prioritized_scheme(base,
                {"accent": False, "surfaces": True, "titlebars": False}, (200, 120, 45), 36,
                {"WM": {"activeBackground": "62,56,50"}})
        values = scheme.splitlines()
        self.assertNotIn("BackgroundNormal=40,40,40", values)
        self.assertIn("BackgroundNormal=60,53,45", values)
        self.assertIn("BackgroundNormal=180,130,50", values)
        self.assertIn("activeBackground=62,56,50", values)
        self.assertIn("TitlebarIsAccentColored=false", values)
