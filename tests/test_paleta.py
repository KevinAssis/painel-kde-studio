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
