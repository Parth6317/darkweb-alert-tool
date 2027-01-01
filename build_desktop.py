"""Run from a Windows virtual environment with requirements-desktop.txt."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent


def make_icon(file):
    image = Image.new("RGBA", (256,256))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0,0,255,255),radius=52,fill="#102230")
    draw.line([(128,24),(216,61),(212,146),(182,192),(128,231),
               (74,192),(44,146),(40,61),(128,24)],fill="#71e6c5",width=14,joint="curve")
    draw.line([(65,124),(96,124),(120,80),(145,165),(164,124),(191,124)],
              fill="#71e6c5",width=13,joint="curve")
    image.save(file)


def build():
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder)
        for name in ("desktop desktop_worker alerts app db exposure main page_search "
                     "scraper tor_status weekly").split():
            shutil.copyfile(ROOT / (name+".py"), stage / (name+".py"))
        # Never embed a user's config.py, credentials or live monitoring targets.
        (stage / "config.py").write_text(
            'import os\nONION_SITES=[]\nKEYWORDS=[]\n'
            'TOR_PROXY=os.getenv("TOR_PROXY") or "socks5h://127.0.0.1:9050"\n'
            'BOT_TOKEN=os.getenv("TELEGRAM_BOT_TOKEN")\nCHAT_ID=os.getenv("TELEGRAM_CHAT_ID")\n',
            encoding="utf8")
        for directory, suffixes in [("static", {".css",".svg",".js"}), ("templates",{".html"})]:
            (stage/directory).mkdir()
            for source in (ROOT/directory).iterdir():
                if source.suffix in suffixes:
                    shutil.copyfile(source, stage/directory/source.name)
        make_icon(stage/"shadowwatch.ico")
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile",
                        "--windowed", "--noupx", "--name", "ShadowWatch",
                        "--icon", "shadowwatch.ico", "--hidden-import", "pystray._win32",
                        "--hidden-import", "socks", "--add-data", "shadowwatch.ico;.",
                        "--add-data", "templates;templates", "--add-data", "static;static",
                        "--distpath", str(ROOT), "desktop.py"], cwd=stage, check=True)


if __name__ == "__main__":
    build()
