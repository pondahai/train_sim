"""把場景匯出成網站首頁 index.html,並加上標題與社群分享資訊。

用法: python tools/publish_web.py 網站資料夾
網站資料夾是 tamsui-line-sim 的本機複本,分享圖為其中的 images/share.jpg。只寫檔,不提交也不推送。
場景與貼圖資料另存在 data/;首頁太大時,臉書等網站會抓不到標題與縮圖。
"""
import html
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import scene_parser
import web_export

URL = "https://pondahai.github.io/tamsui-line-sim/"
TITLE = "捷運淡水線網頁模擬器"
DESCRIPTION = "用瀏覽器駕駛列車,從民權西路站開到淡水站。不用安裝。"
META = [("name", "description", DESCRIPTION), ("property", "og:type", "website"), ("property", "og:locale", "zh_TW"),
        ("property", "og:title", TITLE), ("property", "og:description", DESCRIPTION), ("property", "og:url", URL),
        ("property", "og:image", URL + "images/share.jpg"), ("property", "og:image:width", "1200"),
        ("property", "og:image:height", "630"), ("property", "og:image:alt", "從空中俯瞰模擬器裡的關渡大橋"),
        ("name", "twitter:card", "summary_large_image")]


def main(argv):
    if len(argv) != 2 or not os.path.isdir(argv[1]):
        print(__doc__)
        return 2
    sys.stdout.reconfigure(errors="replace")
    scene = scene_parser.parse_scene_file("scene.txt", load_textures=False)
    files = {}
    page, missing = web_export.build_html(scene, TITLE, files)
    tags = "".join(f'<meta {kind}="{key}" content="{html.escape(value)}">\n' for kind, key, value in META)
    page = page.replace("<title>", tags + "<title>", 1)
    files["index.html"] = page.encode("utf-8")
    for path, data in files.items():
        target = os.path.join(argv[1], path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(data)
        print(f"已寫入 {path}({len(data) / 1e6:.2f} MB)")
    print(f"缺少的檔案: {missing or '無'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
