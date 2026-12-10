"""Make the Subtitle Toolbox icon (subtitle_toolbox.ico) from Adrian's artwork,
"Subtitle Toolbox Icon.png" (a clapperboard toolbox with CC and a spanner; its
corners are already rounded and transparent). Run by build.bat before each build."""

from PIL import Image

SOURCE = "Subtitle Toolbox Icon.png"
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

if __name__ == "__main__":
    img = Image.open(SOURCE).convert("RGBA")
    side = max(img.size)  # square it up, centred, should the artwork ever not be square
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    square.resize((256, 256), Image.LANCZOS).save("subtitle_toolbox.ico", sizes=SIZES)
    print(f"Made subtitle_toolbox.ico from {SOURCE}")
