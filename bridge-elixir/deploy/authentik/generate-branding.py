"""Regenerate the sign-in wordmarks from Crystal Lattice's maintained brand icons."""

from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[3]
destination = Path(__file__).with_name("branding")
destination.mkdir(exist_ok=True)
for theme, filename in (("light", "icon.svg"), ("dark", "icon_dark.svg")):
    icon = ET.fromstring(
        (root / "docs_site/source/assets/brand" / filename).read_text()
    )
    icon.attrib.update(x="0", y="0", width="64", height="64")
    color = "#192b42" if theme == "light" else "#eff5ff"
    content = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 68" role="img" aria-label="Crystal Lattice">'
        + ET.tostring(icon, encoding="unicode")
        + f'<text x="80" y="32" font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="25" font-weight="650" fill="{color}">Crystal Lattice</text>'
        + f'<text x="81" y="53" font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="12" letter-spacing="1.2" fill="{color}">SIGN IN</text></svg>\n'
    )
    (destination / f"wordmark-{theme}.svg").write_text(content)
(destination / "icon.svg").write_text(
    (root / "docs_site/source/assets/brand/icon.svg").read_text()
)

# The mail worker embeds a PNG. Keep the product name as live email text.
subprocess.run(
    [
        "rsvg-convert",
        "--width",
        "96",
        "--height",
        "96",
        "--keep-aspect-ratio",
        "--output",
        str(destination.parent / "portal/email-logo.png"),
        str(destination / "icon.svg"),
    ],
    check=True,
)
