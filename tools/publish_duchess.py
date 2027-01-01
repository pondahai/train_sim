"""把兩個版本的 Duchess 礦場匯出成網站,頁面上方有分頁可互相切換。

用法: python tools/publish_duchess.py 網站資料夾 [頁面 ...]
頁面是 PAGES 裡的代號(gemini、claude),不寫就全部匯出。
網站資料夾是 duchess-mining-sim 的本機複本。每頁都是可離線開啟的單一 HTML;只寫檔,不提交也不推送。
"""
import html
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import scene_parser
import web_export

URL = "https://pondahai.github.io/duchess-mining-sim/"
# folder 是相對網站根目錄的資料夾;原本的版本留在首頁,舊網址不變
PAGES = {
    "gemini": {"scene": "scene_duchess_mining.txt", "folder": "", "tab": "Gemini 版", "title": "Duchess Mining Co. 微縮礦場(Gemini 版)"},
    "claude": {"scene": "scene_duchess_claude.txt", "folder": "claude/", "tab": "Claude 版", "title": "Duchess Mining Co. 微縮礦場(Claude 版)"},
}
SHARE_IMAGE = "images/share-duchess.jpg"  # 兩版並排的分享縮圖,1200 x 630,兩頁共用
DESCRIPTION = "同一座桌上微縮礦場,由兩個 AI 各自重建。用瀏覽器駕駛列車繞圈,隨時切換版本比較。"
STYLE = """<style>
#versions { position: fixed; left: 50%; top: calc(12px + env(safe-area-inset-top)); transform: translateX(-50%); display: flex; gap: 4px;
  padding: 4px; border-radius: 12px; background: var(--panel); }
#versions a { display: flex; align-items: center; min-height: 40px; padding: 0 16px; border-radius: 9px; color: #fff; text-decoration: none; white-space: nowrap; }
#versions a:hover { background: rgba(255, 255, 255, .16); }
#versions a:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
#versions a[aria-current] { background: var(--accent); color: #1b1b1b; font-weight: 600; }
body:not([data-display="all"]) #versions { display: none; }
/* 窄畫面上方中間沒有空位,改放在車速下方 */
@media (max-width: 640px) { #versions { left: calc(12px + env(safe-area-inset-left)); top: calc(92px + env(safe-area-inset-top)); transform: none; } #versions a { padding: 0 10px; } }
</style>
"""


def export(name, site):
    page = PAGES[name]
    home = "../" * page["folder"].count("/")
    address = {key: (home + other["folder"]) or "./" for key, other in PAGES.items()}
    # 直接點開檔案時,資料夾網址不會自動找 index.html,所以寫出檔名
    address = {key: (value if value != "./" else "") + "index.html" for key, value in address.items()}
    links = [(other["tab"], address[key]) for key, other in PAGES.items() if key != name]
    scene = scene_parser.parse_scene_file(page["scene"], load_textures=False)
    text, missing = web_export.build_html(scene, page["title"], None, links)
    tabs = "".join(f'<a href="{address[key]}"{" aria-current=page" if key == name else ""}>{other["tab"]}</a>' for key, other in PAGES.items())
    meta = [("name", "description", DESCRIPTION), ("property", "og:type", "website"), ("property", "og:title", page["title"]),
            ("property", "og:description", DESCRIPTION), ("property", "og:url", URL + page["folder"]),
            ("property", "og:image", URL + SHARE_IMAGE), ("property", "og:image:width", "1200"),
            ("property", "og:image:height", "630"), ("name", "twitter:card", "summary_large_image")]
    head = "".join(f'<meta {kind}="{key}" content="{html.escape(value)}">\n' for kind, key, value in meta)
    for mark, extra in (("</head>", STYLE), ("<title>", head), ('<div id="stations"', f'<nav id="versions" aria-label="切換版本">{tabs}</nav>\n')):
        if text.count(mark) != 1:
            raise SystemExit(f"web/template.html 改過了,找不到唯一的 {mark},無法加上分頁")
        text = text.replace(mark, extra + mark)
    target = os.path.join(site, page["folder"], "index.html")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"已寫入 {page['folder']}index.html({os.path.getsize(target) / 1e6:.1f} MB),缺少的檔案: {missing or '無'}")


def main(argv):
    names = argv[2:] or list(PAGES)
    if len(argv) < 2 or not os.path.isdir(argv[1]) or not set(names) <= set(PAGES):
        print(__doc__)
        return 2
    sys.stdout.reconfigure(errors="replace")
    for name in names:
        export(name, argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
