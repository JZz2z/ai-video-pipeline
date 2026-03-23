#!/usr/bin/env python3
"""Test image preview in terminal — generates a sample image and renders it.

Usage:
    PYTHONPATH=src python3 scripts/test_preview.py [mode]

Modes: auto, kitty, iterm2, sixel, chafa, block, external, path
"""

import sys
from pathlib import Path

# Generate a real test image with color gradient
def make_test_image(path: Path) -> None:
    try:
        from PIL import Image
        img = Image.new("RGB", (400, 300))
        for y in range(300):
            for x in range(400):
                r = int(255 * x / 400)
                g = int(255 * y / 300)
                b = int(255 * (1 - x / 400))
                img.putpixel((x, y), (r, g, b))

        # Add some visual interest — diagonal stripe
        for i in range(min(400, 300)):
            for offset in range(-3, 4):
                px = i
                py = i + offset
                if 0 <= px < 400 and 0 <= py < 300:
                    img.putpixel((px, py), (255, 255, 255))

        img.save(path)
        print(f"Test image saved: {path}")
    except ImportError:
        # Minimal PNG without PIL
        png_data = (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
            b'\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00'
            b'\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00'
            b'\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82'
        )
        path.write_bytes(png_data)
        print(f"Test image saved (minimal, PIL not installed): {path}")
        print("Install Pillow for a better test: pip install Pillow")


def main():
    from pipeline.preview.renderer import ImageRenderer, PreviewMode

    mode_name = sys.argv[1] if len(sys.argv) > 1 else "auto"
    try:
        mode = PreviewMode(mode_name)
    except ValueError:
        print(f"Unknown mode: {mode_name}")
        print(f"Available: {', '.join(m.value for m in PreviewMode)}")
        sys.exit(1)

    # Generate test image
    test_dir = Path("./output/test_preview")
    test_dir.mkdir(parents=True, exist_ok=True)
    test_img = test_dir / "test_gradient.png"
    make_test_image(test_img)

    # Detect and report
    auto_renderer = ImageRenderer(mode=PreviewMode.AUTO)
    print(f"\nAuto-detected mode: {auto_renderer.mode.value}")
    print(f"Requested mode: {mode.value}")
    print(f"Terminal: TERM={__import__('os').environ.get('TERM', '?')} "
          f"TERM_PROGRAM={__import__('os').environ.get('TERM_PROGRAM', '?')}")
    print()

    # Render
    renderer = ImageRenderer(mode=mode, width=60)
    renderer.render(test_img, label="Test Image (color gradient)")

    print("\n--- Preview complete ---")
    print(f"Mode used: {renderer.mode.value}")


if __name__ == "__main__":
    main()
