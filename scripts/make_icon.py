"""Draw the Acxon icon: an "A" built from sound-wave bars on a dark rounded square."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "app" / "static"
SIZE = 1024


def draw() -> Image.Image:
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas = ImageDraw.Draw(image)
    canvas.rounded_rectangle((32, 32, SIZE - 32, SIZE - 32), radius=230, fill=(28, 27, 25, 255))
    accent, light = (217, 119, 77, 255), (240, 232, 220, 255)
    # Seven bars whose tops trace the two legs of an "A"; the middle one is tallest.
    heights = [200, 330, 480, 600, 480, 330, 200]
    width, step, base = 70, 106, 800
    left = (SIZE - (step * 6 + width)) // 2
    for index, height in enumerate(heights):
        x = left + index * step
        canvas.rounded_rectangle((x, base - height, x + width, base), radius=35,
                                 fill=light if index == 3 else accent)
    # The crossbar that turns the wave into the letter.
    canvas.rounded_rectangle((left + step * 2, 600, left + step * 4 + width, 662), radius=31, fill=light)
    return image


def main() -> None:
    icon = draw()
    icon.resize((256, 256), Image.LANCZOS).save(OUT / "acxon.png")
    icon.save(OUT / "acxon.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    print("icon written to", OUT)


if __name__ == "__main__":
    main()
