"""Image preview renderer — multiple strategies for terminal image display.

Strategy priority:
1. Kitty graphics protocol (kitty, WezTerm, Ghostty)
2. iTerm2 inline images (iTerm2, WezTerm)
3. Sixel (xterm, foot, mlterm, WezTerm)
4. chafa CLI (best ASCII/braille fallback)
5. PIL → half-block Unicode art (pure Python fallback)
6. Path-only (last resort)
"""

from __future__ import annotations

import base64
import io
import os
import shutil
import subprocess
import sys
from enum import Enum
from pathlib import Path

from rich.console import Console

console = Console()


def _term_cols() -> int:
    try:
        return os.get_terminal_size().columns
    except (ValueError, OSError):
        return 80


class PreviewMode(str, Enum):
    AUTO = "auto"
    KITTY = "kitty"
    ITERM2 = "iterm2"
    SIXEL = "sixel"
    CHAFA = "chafa"
    BLOCK = "block"        # Unicode half-block art via PIL
    EXTERNAL = "external"  # xdg-open / open
    PATH = "path"          # Just print path


class ImageRenderer:
    """Renders images in the terminal using the best available method."""

    def __init__(self, mode: PreviewMode = PreviewMode.AUTO, width: int = 80) -> None:
        self.width = width
        self.mode = mode if mode != PreviewMode.AUTO else self._detect_best_mode()

    def render(self, image_path: Path, label: str = "") -> None:
        """Render a single image in the terminal."""
        if not image_path.exists():
            console.print(f"[red]File not found: {image_path}[/]")
            return

        if label:
            console.print(f"\n[bold cyan]{label}[/]")

        try:
            {
                PreviewMode.KITTY: self._render_kitty,
                PreviewMode.ITERM2: self._render_iterm2,
                PreviewMode.SIXEL: self._render_sixel,
                PreviewMode.CHAFA: self._render_chafa,
                PreviewMode.BLOCK: self._render_block,
                PreviewMode.EXTERNAL: self._render_external,
                PreviewMode.PATH: self._render_path,
            }[self.mode](image_path)
        except Exception as e:
            console.print(f"[yellow]Preview failed ({self.mode.value}): {e}[/]")
            self._render_path(image_path)

    def render_grid(self, image_paths: list[Path], labels: list[str] | None = None) -> None:
        """Render multiple images with labels."""
        labels = labels or [f"[{i+1}]" for i in range(len(image_paths))]
        for path, label in zip(image_paths, labels):
            self.render(path, label=label)
            console.print()

    # -- Detection ----------------------------------------------------------

    def _detect_best_mode(self) -> PreviewMode:
        term = os.environ.get("TERM", "")
        term_program = os.environ.get("TERM_PROGRAM", "")
        lc_terminal = os.environ.get("LC_TERMINAL", "")

        # Kitty protocol
        if term_program in ("kitty",) or "kitty" in term:
            return PreviewMode.KITTY

        # WezTerm supports kitty protocol
        if term_program == "WezTerm":
            return PreviewMode.KITTY

        # Ghostty supports kitty protocol
        if term_program == "ghostty" or "ghostty" in os.environ.get("GHOSTTY_RESOURCES_DIR", ""):
            return PreviewMode.KITTY

        # iTerm2
        if term_program == "iTerm.app" or lc_terminal == "iTerm2":
            return PreviewMode.ITERM2

        # Sixel support (foot, xterm with sixel)
        if term_program == "foot":
            return PreviewMode.SIXEL

        # chafa CLI
        if shutil.which("chafa"):
            return PreviewMode.CHAFA

        # PIL Unicode block art
        if self._has_pil():
            return PreviewMode.BLOCK

        return PreviewMode.PATH

    @staticmethod
    def _has_pil() -> bool:
        try:
            from PIL import Image  # noqa: F401
            return True
        except ImportError:
            return False

    # -- Kitty graphics protocol --------------------------------------------

    def _render_kitty(self, path: Path) -> None:
        data = self._read_and_resize(path)
        if data is None:
            self._render_path(path)
            return

        encoded = base64.standard_b64encode(data).decode("ascii")

        # Send in chunks of 4096
        first = True
        while encoded:
            chunk = encoded[:4096]
            encoded = encoded[4096:]
            more = 1 if encoded else 0

            if first:
                sys.stdout.write(f"\033_Ga=T,f=100,m={more};{chunk}\033\\")
                first = False
            else:
                sys.stdout.write(f"\033_Gm={more};{chunk}\033\\")

        sys.stdout.write("\n")
        sys.stdout.flush()

    # -- iTerm2 inline images -----------------------------------------------

    def _render_iterm2(self, path: Path) -> None:
        data = path.read_bytes()
        encoded = base64.b64encode(data).decode("ascii")
        name_b64 = base64.b64encode(path.name.encode()).decode("ascii")

        # iTerm2 proprietary escape sequence
        sys.stdout.write(f"\033]1337;File=name={name_b64};size={len(data)};inline=1:{encoded}\a\n")
        sys.stdout.flush()

    # -- Sixel --------------------------------------------------------------

    def _render_sixel(self, path: Path) -> None:
        if not self._has_pil():
            self._render_path(path)
            return

        from PIL import Image
        img = Image.open(path)
        img.thumbnail((self.width * 8, 400))  # rough pixel estimate

        # Use img2sixel if available, otherwise fallback
        if shutil.which("img2sixel"):
            # Save resized to temp, then pipe through img2sixel
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
                img.save(f, format="PNG")
                tmp = f.name
            try:
                subprocess.run(["img2sixel", tmp], check=True)
            finally:
                Path(tmp).unlink(missing_ok=True)
        else:
            self._render_block(path)

    # -- chafa (CLI) --------------------------------------------------------

    def _render_chafa(self, path: Path) -> None:
        cols = min(self.width, _term_cols() - 4)
        subprocess.run(
            ["chafa", "--size", f"{cols}x", "--animate=off", str(path)],
            check=True,
        )

    # -- Unicode half-block art (pure Python) -------------------------------

    def _render_block(self, path: Path) -> None:
        if not self._has_pil():
            self._render_path(path)
            return

        from PIL import Image

        img = Image.open(path).convert("RGB")

        # Calculate target size: width in chars, height in half-blocks (2 pixels per char)
        cols = min(self.width, _term_cols() - 2)
        aspect = img.height / img.width
        rows = int(cols * aspect * 0.5)  # half-block = 2 vertical pixels
        rows = max(rows, 1)

        img = img.resize((cols, rows * 2), getattr(Image, "Resampling", Image).LANCZOS)

        lines = []
        for y in range(0, img.height - 1, 2):
            line = []
            for x in range(img.width):
                top = img.getpixel((x, y))
                bot = img.getpixel((x, y + 1))
                # Upper half block: foreground = top color, background = bottom color
                line.append(
                    f"\033[38;2;{top[0]};{top[1]};{top[2]}m"
                    f"\033[48;2;{bot[0]};{bot[1]};{bot[2]}m\u2580"
                )
            line.append("\033[0m")
            lines.append("".join(line))

        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()

    # -- External viewer ----------------------------------------------------

    def _render_external(self, path: Path) -> None:
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            self._render_path(path)
            return
        console.print(f"[dim]Opened in external viewer: {path.name}[/]")

    # -- Path only ----------------------------------------------------------

    def _render_path(self, path: Path) -> None:
        console.print(f"  [dim]📎 {path.resolve()}[/]")

    # -- Helpers ------------------------------------------------------------

    def _read_and_resize(self, path: Path, max_width: int = 800) -> bytes | None:
        """Read and optionally resize image, return PNG bytes."""
        if not self._has_pil():
            return path.read_bytes()

        from PIL import Image
        img = Image.open(path)
        if img.width > max_width:
            ratio = max_width / img.width
            img = img.resize((max_width, int(img.height * ratio)), getattr(Image, "Resampling", Image).LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
