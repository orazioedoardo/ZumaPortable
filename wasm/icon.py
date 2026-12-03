#!/usr/bin/env python3
"""The web build's icon, 256x256: the frog on its pad, from the game's data (images/SMALLFROGonPAD.gif, with its
transparency in _SMALLFROGonPAD.gif), at 80% of the icon's width and centered, as the icons of the other games on
the page that lists it are. The game's own icon (Zuma.ico) is only 48 pixels.

    wasm/icon.py ZUMA_DATA_DIR OUTPUT
"""

import sys
from pathlib import Path

from PIL import Image

SIZE = 256
images, output = Path(sys.argv[1]) / "images", sys.argv[2]
frog = Image.open(images / "SMALLFROGonPAD.gif").convert("RGB")
frog.putalpha(Image.open(images / "_SMALLFROGonPAD.gif").convert("L"))
frog = frog.crop(frog.getchannel("A").getbbox())
scale = 0.8 * SIZE / frog.width
frog = frog.resize((round(frog.width * scale), round(frog.height * scale)), Image.LANCZOS)
out = Image.new("RGBA", (SIZE, SIZE))
out.alpha_composite(frog, ((SIZE - frog.width) // 2, (SIZE - frog.height) // 2))
out.save(output, optimize=True)
