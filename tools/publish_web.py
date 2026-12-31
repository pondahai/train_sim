"""把各路線的場景匯出成網站的網頁,並加上標題與社群分享資訊。

用法: python tools/publish_web.py 網站資料夾 [頁面 ...]
頁面是 PAGES 裡的代號(tamsui、danhai、tamsui1904),不寫就全部匯出。
網站資料夾是 tamsui-line-sim 的本機複本,分享圖在其中的 images/。只寫檔,不提交也不推送。
匯出後會檢查小地圖底圖有沒有缺塊(check_minimap.py),有缺只提醒,不會中斷。
每頁的場景與貼圖資料另存在該頁旁邊的 data/(這個資料夾完全由本程式管理,不再使用的舊檔會刪除);網頁太大時,臉書等網站會抓不到標題與縮圖。
"""
import html
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import check_minimap
import scene_parser
import web_export

URL = "https://pondahai.github.io/tamsui-line-sim/"
# folder 是相對網站根目錄的資料夾;選站面板會列出其他頁,用 name 當按鈕文字
PAGES = {
    "tamsui": {"scene": "scene.txt", "folder": "", "name": "捷運淡水線", "title": "網頁電車模擬器",
               "description": "用瀏覽器駕駛列車,沿著河岸一路開到終點。不用安裝。",
               "image": "images/share-collage.jpg", "alt": "模擬器畫面拼貼:駕駛視角的彎道軌道與沿線的四個地標"},
    "danhai": {"scene": "scene_淡海輕軌.txt", "folder": "danhai/", "name": "淡海輕軌", "title": "淡海輕軌網頁模擬器",
               "description": "用瀏覽器駕駛輕軌列車,從紅樹林站開到崁頂站與淡水漁人碼頭站。不用安裝。",
               "image": "images/share-danhai.jpg", "alt": "模擬器裡的淡水漁人碼頭、情人塔與淡江大橋"},
    "tamsui1904": {"scene": "scene_淡海1904.txt", "folder": "tamsui1904/", "name": "淡海輕軌走進 1904 年的淡水", "title": "淡海輕軌走進 1904 年的淡水",
                   "description": "駕駛輕軌沿著規劃中的淡海輕軌二期路線,穿過依 1904 年臺灣堡圖與老照片重建的淡水。不用安裝。",
                   "image": "images/share-1904.jpg", "alt": "夕陽下的淡水河,河上停著戎克船"},
}


def head_tags(page):
    url = URL + page["folder"]
    meta = [("name", "description", page["description"]), ("property", "og:type", "website"), ("property", "og:locale", "zh_TW"),
            ("property", "og:title", page["title"]), ("property", "og:description", page["description"]), ("property", "og:url", url),
            ("property", "og:image", URL + page["image"]), ("property", "og:image:width", "1200"),
            ("property", "og:image:height", "630"), ("property", "og:image:alt", page["alt"]), ("name", "twitter:card", "summary_large_image")]
    return "".join(f'<meta {kind}="{key}" content="{html.escape(value)}">\n' for kind, key, value in meta)


def links(page):
    """其他頁的 (名稱, 相對網址);用相對網址,本機預覽時也能切換"""
    home = "../" * page["folder"].count("/")
    return [(other["name"], (home + other["folder"]) or "./") for other in PAGES.values() if other is not page]


def export(page, site):
    scene = scene_parser.parse_scene_file(page["scene"], load_textures=False)
    files = {}
    text, missing = web_export.build_html(scene, page["title"], files, links(page))
    files["index.html"] = text.replace("<title>", head_tags(page) + "<title>", 1).encode("utf-8")
    for path, data in files.items():
        target = os.path.join(site, page["folder"], path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(data)
        if "/parts/" not in path:
            print(f"已寫入 {page['folder']}{path}({len(data) / 1e6:.2f} MB)")
    parts = [len(data) for path, data in files.items() if "/parts/" in path]
    print(f"已寫入 {page['folder']}data/parts/ 共 {len(parts)} 個檔({sum(parts) / 1e6:.2f} MB)")
    base, removed = os.path.join(site, page["folder"]), 0
    for folder, _folders, names in os.walk(os.path.join(base, "data")):
        for name in names:
            target = os.path.join(folder, name)
            if os.path.relpath(target, base).replace(os.sep, "/") not in files:
                os.remove(target)
                removed += 1
    if removed:
        print(f"已刪除 {removed} 個不再使用的舊資料檔")
    print(f"{page['name']}缺少的檔案: {missing or '無'}")
    check_minimap.report(scene, page["name"])


def main(argv):
    names = argv[2:] or list(PAGES)
    if len(argv) < 2 or not os.path.isdir(argv[1]) or not set(names) <= set(PAGES):
        print(__doc__)
        return 2
    sys.stdout.reconfigure(errors="replace")
    for name in names:
        export(PAGES[name], argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
