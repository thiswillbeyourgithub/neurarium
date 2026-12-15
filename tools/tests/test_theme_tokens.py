#!/usr/bin/env python
"""The day theme must not be able to inherit a colour picked for the night one.

Both themes are one token block (see docs/VIEWER.md "Theme"): `:root` defines the dark
palette and `:root[data-theme="light"]` redefines only tokens. The failure mode that
rule does not catch on its own is a rule written with a *literal* colour: it looks
right on the dark panel it was authored against, ships, and is light-on-light the day
a visitor clicks the sun. That is exactly how the graded source pills came to measure
1.7:1 in the day theme while reading perfectly at night.

So this test asserts the two halves of the convention mechanically: every token the
dark block declares has a day-theme counterpart, and no rule paints text with a
literal colour unless the ground under it is fixed in BOTH themes (the allow-list
below names each one and why).

Built with the help of Claude Code.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewer_source import viewer_css  # noqa: E402

# Tokens that are deliberately not a colour, so the day theme has nothing to say
# about them.
THEME_FREE = {"--panel-w", "--sp-xs", "--sp-s", "--sp-m", "--sp-l", "--sp-xl",
              "--sp-indent", "--font-ui"}

# A literal `color:` is honest only where the ground under it does not flip with the
# theme. Each entry is the value plus the reason it is allowed to stay literal.
LITERAL_INK_OK = {
    "#fff": "white on var(--accent); the accent is purple in both themes",
    "#06131f": "dark ink on var(--accent), same reason",
    "#000": "--label-color, a floating-label knob set per label, not a rule",
    "#f2f3f5": "the lightbox close button, over a near-black image backdrop",
    "#ffe3e5": "the error banner, over its own opaque dark red",
    "currentcolor": "inherits, so it is themed by whatever set it",
    "inherit": "inherits, so it is themed by whatever set it",
    "transparent": "no ink at all",
}


def stylesheet():
    """The viewer's stylesheets (public/css/*.css, in cascade order)."""
    css = viewer_css()
    assert css.strip(), "index.html links no stylesheet"
    return css


def _block(css, selector):
    """The declarations inside the first rule with exactly this selector."""
    i = css.index(selector + " {")
    return css[i:css.index("\n}", i)]


def _tokens(text):
    return set(re.findall(r"^\s*(--[a-z0-9-]+)\s*:", text, re.M))


class EveryTokenIsThemedTest(unittest.TestCase):

    def setUp(self):
        self.css = stylesheet()

    def test_the_day_theme_redefines_every_colour_token(self):
        dark = _tokens(_block(self.css, ":root")) - THEME_FREE
        light = _tokens(_block(self.css, ':root[data-theme="light"]'))
        self.assertEqual(dark - light, set(),
                         "declared for the night theme only, so the day theme "
                         "inherits a colour picked to glow on near-black")

    def test_the_day_theme_invents_no_token_of_its_own(self):
        # A token only the light block declares resolves to nothing at night, which
        # fails silently (the property is simply dropped).
        dark = _tokens(_block(self.css, ":root"))
        light = _tokens(_block(self.css, ':root[data-theme="light"]'))
        self.assertEqual(light - dark, set())


class OpenedSelectIsThemedTest(unittest.TestCase):
    """An opened <select> list once showed light text on a white popup in the dark
    theme (the drug panel's "include metabolites" picker): the selects tint themselves
    with a translucent background the browser paints the popup from, so the options
    need an opaque themed background of their own."""

    def test_options_get_an_opaque_themed_background(self):
        m = re.search(r"(?m)^select option[^{]*\{([^}]*)\}", stylesheet())
        self.assertIsNotNone(m, "no rule styling select options")
        self.assertIn("background-color: var(--page-bg)", m.group(1))
        self.assertIn("color: var(--text)", m.group(1))
        css = stylesheet()
        for sel in (":root", ':root[data-theme="light"]'):
            bg = re.search(r"--page-bg:\s*([^;]+);", _block(css, sel)).group(1).strip()
            self.assertRegex(bg, r"^#[0-9a-fA-F]{6}$", f"{sel} --page-bg must be opaque")


class NoLiteralInkTest(unittest.TestCase):

    def test_text_colour_comes_from_a_token(self):
        offenders = []
        for line in stylesheet().split("\n"):
            for val in re.findall(r"(?<![-\w])color:\s*([^;]+);", line):
                val = val.strip().lower()
                if val.startswith("var(") or val.startswith("rgba(var("):
                    continue
                if val in LITERAL_INK_OK:
                    continue
                offenders.append(line.strip())
        self.assertEqual(offenders, [],
                         "a literal text colour: it will be wrong in one of the two "
                         "themes unless its ground is fixed in both, in which case "
                         "add it to LITERAL_INK_OK with the reason")


class OneTextPurpleTest(unittest.TestCase):

    def test_purple_text_is_always_accent_bright(self):
        # --accent paints grounds and borders; text in it (the Wikipedia "Read more"
        # once) reads as a second, dimmer purple next to every --accent-bright link.
        offenders = [line.strip() for line in stylesheet().split("\n")
                     for val in re.findall(r"(?<![-\w])color:\s*([^;]+);", line)
                     if "var(--accent" in val and val.strip() != "var(--accent-bright)"]
        self.assertEqual(offenders, [], "purple text must use var(--accent-bright)")


class OneHouseVioletTest(unittest.TestCase):

    def test_both_accents_are_the_house_violet_in_both_themes(self):
        # The user's sites share one violet by night and by day; the old paler night
        # accent #b48bff read as pink next to the other sites.
        css = stylesheet()
        for selector in (":root", ':root[data-theme="light"]'):
            block = _block(css, selector)
            for token in ("--accent", "--accent-bright"):
                value = re.search(rf"^\s*{token}\s*:\s*([^;]+);", block, re.M).group(1)
                self.assertEqual(value.strip().lower(), "#8a5cf0", f"{token} in {selector}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
