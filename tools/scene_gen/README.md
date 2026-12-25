# 北投至淡水場景產生程式

這些程式產生北投以北的子場景檔。從專案根目錄執行,例如:

```
venv/Scripts/python tools/scene_gen/gbr.py
```

**執行會整個覆寫輸出檔**,手動改過的內容會不見;先提交再執行。

| 程式 | 輸出 |
| --- | --- |
| `sta.py` | 復興崗、忠義、關渡、竹圍、紅樹林、淡水六個車站檔 |
| `depot.py` | `北投機廠.txt` |
| `gbr.py` | `關渡大橋.txt` 與橋面貼圖 |
| `rds.py` | `道路_北投至淡水.txt` 與道路貼圖 |
| `hs.py` | `房屋_北投至淡水.txt`(示意房屋會避開道路,先跑 `rds.py`) |
| `tex.py` | 車站與機廠貼圖、看板、告示牌(參數:預覽圖資料夾) |
| `lay.py` | `路基_北投至淡水.txt`、`沿線_北投至淡水.txt`、`cmd*.json`(參數:本資料夾) |
| `lrt.py` | `輕軌_紅樹林.txt`(淡海輕軌紅樹林站與高架橋)與貼圖 |
| `mtn.py` | `山_關渡.txt`(山、隧道、洞口擋土牆、大橋旁山腳)與洞口透明貼圖 |
| `gnd.py` | `軌旁_北投至淡水.txt`(枕木、第三軌護蓋、草地、行道樹、紅樹林、泥灘)與貼圖 |
| `trees.py` | 闊葉樹、水筆仔貼圖 |

執行順序:`lay.py` → `rds.py` → `hs.py` → `sta.py` → `gbr.py` → `lrt.py` → `mtn.py` → `gnd.py`。
`mtn.py` 與 `gnd.py` 會讀目前的 `scene.txt`,避開軌道、道路和房屋;前面的檔案改了,這兩支都要重跑。

共用與檢查:

- `sc.py`:經緯度換世界座標 `W()`、世界座標換「里程、側移」`rel()`。
- `split.py`、`mv.py`:把大半徑彎道切成小段,並修正車站匯入行的位置;只針對當時的 `scene.txt`,不可直接重跑。
- `curve_check.py`:列出彎道內插造成的偏差。
- `vw.py`:用「站名、里程、側移、高」指定視角截圖。
- `runmain.py`:量桌面版每格時間(參數:專案資料夾、里程)。
- `iou.py`:檢查房屋與 OSM 輪廓的吻合比例。
- `gen_line.py`、`fill.py`、`retex.py`:舊路段的產生程式,只供其他程式取用函式。

`lay.py` 會依房屋分布決定地面是市區還是草地,`hs.py` 改了之後要再跑一次 `lay.py`。

`north.json`、`stq.json`、`dep.json`、`lrt.json` 來自 OpenStreetMap,© OpenStreetMap contributors,ODbL 授權。

`guandu_dem.json` 是 50 公尺格的高程,來自 NASA SRTM(公有領域),透過 opentopodata.org 查詢。
