# train_sim
  
![image](https://github.com/user-attachments/assets/446e975b-c758-465f-ba05-d5908dd373e6)
![image](https://github.com/user-attachments/assets/44cdd953-a60a-4787-abd1-b69d61718ced)

這是一個使用 Python 開發的簡易 3D 電車模擬器，包含兩個主要程式：
1. 電車模擬器 (`main.py`)
2. 場景編輯器 (`scene_editor.py`)
  
  
全程大多數用gemini-2.5-pro vibe coding完成  
片段程式可能由Qwen以及GPT協助  

# 簡易 3D 電車模擬器

這是一個使用 Python、Pygame 和 PyOpenGL 建立的基礎 3D 電車模擬器。使用者可以在 `scene.txt` 文件定義的 3D 環境中駕駛電車。

## 功能特色

- **3D 環境渲染：** 使用 PyOpenGL 進行基本的 3D 場景渲染。
- **電車物理模擬：**
    - 包含加速度、煞車、自然摩擦力。
    - 最高速度限制。
    - 可沿預定軌道行駛。
- **自訂軌道與場景：**
    - 透過 `scene.txt` 文件定義軌道（直線、彎道）和場景物件。
    - 支援軌道坡度。
    - 可放置建築物（立方體）、圓柱體、**球體**、**山丘** 和樹木 (**使用 Billboard 方式渲染**) 等靜態物件。
    - 支援物件紋理貼圖（需放置於 `textures` 資料夾）。
- **聲音系統：**
    - 用 `sound` 指令在路線上放置音源（月台、車流、鳥鳴等），越近越大聲，並分左右聲道。
    - 列車的滾動、馬達與煞車聲依車速變化；馬達起步時會唱出音階，仿西門子 GTO 變頻器。
    - 車輪壓過岔軌時有「喀噠」聲，位置由 `vbranch` 和接在其他軌道上的路線端點自動算出，音檔可用 `turnoutsound` 指定。
    - 列車聲音的音檔、音量與 VVVF 音階可用 `vehiclesound`、`vvvfnotes`、`vvvfmodes` 指定。
    - 音效全部由 `tools/make_sounds.py` 合成，沒有錄音。
- **背景系統：**
    - 支援 **天空盒 (Skybox)** 和 **天空圓頂 (Skydome)** 作為背景。
    - 可根據電車行駛里程 **觸發背景切換**。
- **駕駛艙視角：**
    - 提供第一人稱駕駛視角。
    - 包含基本的儀表板顯示（速度表、操作桿）。
- **視角控制：** 使用滑鼠自由調整視角（可鎖定/解鎖）。
- **HUD 顯示：**
    - 可選小地圖（顯示軌道、物件輪廓和電車位置/方向）。
    - 小地圖可載入指定底圖 (`map` 指令)，並根據指定比例縮放。**烘焙後的內部紋理為 1 世界單位/像素**。
    - 可選座標/速度資訊顯示。
- **動態場景載入：**
    - 可手動觸發（按 `R`）重新載入 `scene.txt`。
    - 自動偵測 `scene.txt` 的變更並重新載入。
- **場景編輯器 (`scene_editor.py`)：**
    - 提供 **圖形化介面**編輯 `scene.txt`。
    - **即時 2D 小地圖預覽**，高亮顯示選中物件/軌道。
    - **即時 3D 預覽窗口**，支援自由飛行相機和對應的背景顯示。
    - 支援表格**多行複製/貼上/刪除**。
    - **動態參數提示**。
- **匯出成網頁：**
    - 把編輯中的路線打包成 **單一 HTML 檔**，對方不需安裝任何東西，用瀏覽器打開就能開車。詳見 [匯出成網頁](#匯出成網頁)。
- **其他控制：**
    - 可切換地面網格的顯示。
    - 可切換軌道是否循環。
- **效能優化：**
    - **視錐體剔除 (Frustum Culling)：** 僅渲染視野內的物件，大幅提升效能。
    - **高效渲染：** 使用 **VBO/VAO** 與 **GLSL Shaders** 優化軌道、建築與山丘的繪製。
    - **合併繪製：** 軌道、建築、圓柱與樹依材質合併成少量批次，大幅減少繪製次數。
- **右鍵選單：**
    - 支援滑鼠右鍵開啟選單，可快速 **載入場景** 或 **離開程式**。

---

## ABOUT

用 AI 協助 Python 程式設計的簡單電車模擬器。  
A simple train simulator for Python, created with AI assistance.

### 專案緣起

這個專案其實沒有什麼遠大的目標，純粹是因為我想測試 AI 協助程式設計的流程，再加上我本身很喜歡模擬類遊戲，所以就誕生了這個 3D 電車模擬器。希望這個小作品能帶給同樣喜歡模擬遊戲或學習 Python 的朋友一些樂趣或啟發。

---

### About This Project

This project doesn't have a grand vision—it's simply a result of my curiosity about how AI can assist in programming, combined with my love for simulation games. That's how this 3D train simulator came to life. I hope this little project brings some fun or inspiration to others who enjoy simulation games or are learning Python.

---

## 系統需求

- Python 3.x
- Pygame
- PyOpenGL
- NumPy
- Numba
- SciPy (用於 `minimap_renderer.py`)
- **PyQt5** (用於 `scene_editor.py`)
- **Pillow (PIL)** (用於 `minimap_renderer.py` 載入編輯器背景圖、`web_export.py` 壓縮貼圖)

完整清單見 `requirements.txt`。


---

## 架構分工

專案分成兩個部分，共用同一份場景檔（`.txt`）：

| 部分     | 程式                                | 定位                                       |
|----------|-------------------------------------|--------------------------------------------|
| Python 版 | `scene_editor.py`、`main.py`       | 編輯路線，以及簡單試玩、快速確認結果       |
| 網頁版   | `web_export.py` 匯出、`web/` 顯示   | 仿真版；陰影、霧等畫面效果都加在這裡       |

- 資料流是單向的：場景 `.txt` → Python 版編輯與試玩 → 匯出 HTML → 網頁版行駛。場景 `.txt` 是唯一的原稿。
- 新的畫面效果只改 `web/`，桌面版的 `renderer.py` 維持簡單。
- 新增物件種類或場景指令時，要同時修改解析（`scene_parser.py`）、桌面版繪製與 `web_export.py`。
- 音量、左右聲道、馬達音階與岔軌聲的算法在 `sound_system.py` 和 `web/viewer.js` 各有一份，要一起改。
- 網頁版目前仍缺駕駛艙，行駛物理也與桌面版同樣簡單，是之後要補強的部分。

---

## 根目錄 Python 檔案簡要功能說明表

| 檔案名稱             | 功能簡述                                              |
|----------------------|------------------------------------------------------|
| main.py              | 主程式入口，負責初始化、主迴圈、整合各模組           |
| renderer.py          | 3D 場景、物件、電車駕駛艙、HUD 等繪製                |
| tram.py              | 電車物理模擬與控制邏輯                                |
| track.py             | 軌道資料結構，直線/彎道/坡度計算與 OpenGL 頂點生成     |
| scene_parser.py      | 解析 scene.txt，建立場景與物件，支援紋理載入          |
| camera.py            | 攝影機/第一人稱視角控制與計算                        |
| minimap_renderer.py  | 小地圖繪製、地圖圖層、座標轉換                        |
| scene_editor.py      | PyQt5 GUI 場景編輯器，可視化修改 scene.txt            |
| texture_loader.py    | 紋理圖片載入與 OpenGL 快取管理                        |
| frustum_culling.py   | 視錐體剔除邏輯，判斷物件是否在視野內                  |
| web_export.py        | 把場景匯出成可離線開啟的單一 HTML                     |
| sound_system.py      | 桌面版與編輯器的聲音：場景音源與列車行駛聲            |
| terrain.py           | 讀取高度格檔，產生地形面（`terrain` 指令）            |
| tools/scene_cli.py   | 場景命令列工具：查座標、檢查場景、離屏截圖            |
| tools/make_line_textures.py | 產生沿線立面、地面、車站看板等貼圖             |
| tools/make_sounds.py | 合成 `sounds/` 裡的音效                               |
| tools/publish_web.py | 匯出網站的各路線網頁（淡水線在首頁，淡海輕軌在 `danhai/`），加上標題與社群分享資訊，場景資料另存各頁的 `data/`（不再使用的舊檔會刪除）；選站面板會列出其他路線 |
| web/                 | 網頁版的範本、檢視器與內嵌的 Three.js (MIT)            |
| static_batching.py   | 把靜態物件合併成少量 draw call                        |
| shaders_inline.py    | 內嵌 GLSL Shader 程式碼 (山丘、建築等)                |

---

## 模組說明

### main.py
- 專案主程式，負責初始化 Pygame、OpenGL、各模組與主視窗。
- 控制主事件迴圈、場景載入、鍵盤與滑鼠操作、畫面更新與渲染。

### renderer.py
- 處理 3D 場景的所有繪製，包括地面、軌道、建築、**球體**、**山丘**、樹木 (**Billboard 方式**)、電車駕駛艙、HUD、**天空盒/天空圓頂背景** 等。
- 整合 **Frustum Culling** 以優化渲染效能。
- 使用 **VBO/VAO** 與 **Shaders** 繪製複雜物件（如山丘、建築）。
- 提供多種物件繪圖函式，支援紋理貼圖、Alpha Test 與座標顯示。

### tram.py
- 定義 Tram 類別，模擬電車的物理行為（加速度、煞車、摩擦、循環行駛等）。
- 管理電車在軌道上的位置、速度、方向與狀態。

### track.py
- 定義軌道相關資料結構（直線、彎道、坡度），並負責軌道頂點與方向的計算。
- 支援軌道內插、OpenGL 線段生成與座標查詢。

### scene_parser.py
- 負責解析 `scene.txt` 場景檔案，建立軌道、建築、圓柱、**球體**、**山丘**、樹木等物件。
- 新增支援 `skybox`、`skydome` 指令，管理背景觸發器。
- 支援紋理載入、場景重載、座標與旋轉資訊管理。

### camera.py
- 控制攝影機（第一人稱視角）的位置、朝向、滑鼠鎖定與視角角度。
- 提供視角更新、滑鼠靈敏度與限制 Pitch/Yaw 功能。

### minimap_renderer.py
- 負責小地圖繪製。
- **模擬器模式：** 烘焙靜態地圖紋理（含物件輪廓、**山丘基底**），動態疊加電車和軌道。
- **編輯器模式：** 動態繪製所有元素（軌道、物件標記、**山丘標記/輪廓/高度**、網格、標籤），支援高亮。
- 支援地圖縮放、座標轉換、地圖圖像疊加。

### scene_editor.py
- 提供 PyQt5 圖形化場景編輯器，可讀寫 scene.txt。
- 支援表格編輯（含**複製/貼上/刪除行**）、即時 2D 小地圖預覽、**3D 自由飛行預覽**、**動態參數提示**與檔案管理。

### texture_loader.py
- 處理紋理圖片載入、OpenGL 紋理快取與釋放。
- 支援 PNG 檔案載入、Mipmap 生成與快取管理。

### frustum_culling.py
- 實作 `Frustum` 類別，從 OpenGL 矩陣提取視錐體平面。
- 提供 `is_point_visible` 與 `is_sphere_visible` 方法，用於剔除視野外的物件。

### web_export.py 與 web/
- 把場景匯出成單一 HTML，使用方式見 [匯出成網頁](#匯出成網頁)。
- `web_export.py` 只負責輸出場景資料（幾何、貼圖、路線、小地圖），不需要 OpenGL 視窗。
- `web/viewer.js` 負責網頁的顯示與操作，`web/template.html` 是頁面與樣式；要修改網頁效果只需改這兩個檔案，再重新匯出。
- `web/vendor/` 內附 Three.js（MIT 授權），匯出時會一起嵌入。

網頁版的技術細節：

- **單一檔案：** Three.js 與場景資料以 gzip + base64 嵌入，貼圖轉為 WebP；開啟時由瀏覽器的 `DecompressionStream` 解壓縮，模組透過 blob 網址載入，因此可離線執行。
- **精簡存放：** 座標換成整數（每公尺 2000 格，看不出差別），每兩個三角形重複的頂點只存一次，再只記與前一個頂點的差；`web/viewer.js` 開啟時還原成完整頂點。兩邊的格式要一起改。
- **共用幾何：** 物件的世界座標頂點由 `renderer.py` 的公開函數產生，桌面版與網頁版使用同一份計算。
- **共面重疊的面：** 匯出時計算層級，由著色器微調深度，避免閃爍；頂點先減去攝影機位置再旋轉，維持離原點遠處的精度。
- **色彩：** 光影直接在 sRGB 數值上計算，與桌面版一致。
- **陽光：** 桌面版是固定位置的燈，離它越遠光線越接近水平；開啟光影時改用方向固定的平行光，並提高環境光。
- **陰影：** 一張 2048 × 2048 的陰影貼圖，涵蓋電車周圍 170 公尺，在 105～142 公尺間淡出。場景是靜態的，電車每移動 25 公尺才重畫一次。從內側看的牆面不受陰影影響，避免車站與隧道內全黑；樹只投射陰影、不接收。檔名以 `室內_` 開頭的貼圖會自帶亮度（代表室內燈光），名稱含「燈」的則當成發光體。
- **霧：** 從 200 公尺起漸濃，到 800 公尺的可視距離完全融入；顏色取自天空貼圖地平線附近的平均色。
- **分區載入：** 物件依 500 公尺的格子分區，每區與每張貼圖各自成檔（發佈成網站時在 `data/parts/`，檔名是內容雜湊；離線單檔則內嵌在同一個檔案）。開場只載入前方 1200 公尺路上看得到的分區，之後依行車方向由近到遠載完全線。解壓縮與還原在背景執行緒進行。
- **避免行駛中停頓：** 開場先編譯所有著色器；行駛中每格最多送一張貼圖或一個分區網格進顯示卡。
- **還沒載好的路段：** 網頁沿軌道每 100 公尺記下看得到哪些分區，據此算出前方還能開多遠，把車速壓在煞得住的範圍內；跳站後附近還沒載好時先遮住畫面，載好才放行。相關參數在 `web/viewer.js` 開頭的 `ZONES`。
- **開場後才載入：** 聲音（`sounds.bin`）與小地圖的底圖、建物輪廓（`map.bin`）不影響開車，畫面出現後才在背景載入，失敗時每隔幾秒重試，共 4 次。小地圖在載入前先顯示路線。離線單檔用同樣的流程，只是資料改由檔案內讀取。
- **網路沒有回應：** 連線沒斷、資料卻一直不來時，瀏覽器會一直等。網頁 4 秒沒收到任何資料就在畫面上說明，11 秒後中斷並重試；判斷的是整條連線有沒有進展，單一檔案則等 40 秒，避免網路慢時誤判。參數在 `web/template.html` 的 `createNetwork`；卡住過的檔案記在 `trainSim.network.log`，可在瀏覽器主控台查看。
- **離開頁面：** 開始換頁時停止所有下載，並馬上釋放顯示記憶體；由瀏覽器保留的上一頁回來時會重新載入並回到原處。
- **小地圖：** 先烘焙到比顯示範圍大 3 倍的圖層，每格只貼上。快開出範圍前就開始畫下一張，每格只畫一小步（一塊底圖、一區輪廓或一段路線），畫完才換上；停車時每格多畫一些，跳站與縮放時則一次畫完。
- **調整參數：** 都在 `web/viewer.js` 開頭的 `FOG`、`SUNLIGHT`、`SHADOW`。

### static_batching.py
- 把建築、圓柱、樹的頂點轉成世界座標，依材質合併成批次，載入場景時建立一次。
- 互相重疊的物件保持原本的繪製順序，避免重疊的牆面換成另一棟的貼圖。
- 批次內再依 250 公尺平面分區排列，每格只畫視錐內的分區；網頁版同理，分區為 500 公尺。
- 互相接觸的物件若材質交錯排列就無法合併，場景檔裡同貼圖的物件應排在一起。

### shaders_inline.py
- 儲存 GLSL Vertex 和 Fragment Shader 的原始碼字串。
- 目前包含用於渲染山丘 (`HILL_...`) 和建築 (`BUILDING_...`) 的 Shader。

---

## 安裝依賴

### 方式一：初始化腳本（Windows，建議）

直接執行專案根目錄的 `setup.bat`，它會自動：

1. 檢查 Python 是否已安裝
2. 建立虛擬環境 `venv`（已存在則略過）
3. 依 `requirements.txt` 安裝所有依賴
4. 驗證所有套件可正常匯入

完成後用 `launch.bat`（模擬器）或 `launch_editor.bat`（場景編輯器）啟動，
兩個啟動腳本會自動使用 `venv` 內的 Python（若 `venv` 不存在則退回系統 Python）。

### 方式二：手動安裝

```bash
# 建立虛擬環境 (可選)
python -m venv venv
# 啟用虛擬環境 (Windows)
.\venv\Scripts\activate
# 啟用虛擬環境 (macOS/Linux)
source venv/bin/activate

# 安裝必要的函式庫
pip install -r requirements.txt
```

## 如何執行

1.  確保 `scene.txt` 檔案和 `textures` 資料夾（包含所需的 `.png` 紋理檔）與 `main.py` / `scene_editor.py` 在同一目錄下。
2.  開啟終端機或命令提示字元，進入專案目錄。
3.  執行主程式：

    ```bash
    python main.py
    ```
4.  執行場景編輯器：
    ```bash
    python scene_editor.py
    ```
	
## 操作控制說明

### 基本駕駛
- **W / ↑（向上箭頭）**：加速電車
- **S / ↓（向下箭頭）**：煞車
- **滑鼠滾輪上下**：微調增加/減少當前速度

### 視角與滑鼠
- **滑鼠移動**（滑鼠鎖定時）：調整視角方向（第一人稱）
- **Tab**：切換滑鼠鎖定/解鎖狀態（解鎖時滑鼠可自由移動指標，鎖定時控制視角）
- **點擊滑鼠左鍵**（滑鼠未鎖定時）：立即鎖定滑鼠並進入第一人稱視角
- **點擊滑鼠右鍵**：開啟系統選單（載入場景/離開），同時會暫時解鎖滑鼠
- **Esc**：退出模擬器（或解鎖滑鼠）

### 顯示與功能切換
- **G**：切換地面網格顯示/隱藏
- **L**：切換軌道循環模式（到達終點是否自動回到起點）
- **R**：手動重新載入 scene.txt 檔案
- **M**：切換小地圖顯示/隱藏
- **I**：切換左上角座標/資訊顯示
- **C**：切換顯示駕駛室
- **O**：開關聲音

### 小地圖縮放
- **Page Up**：放大（Zoom In）小地圖
- **Page Down**：縮小（Zoom Out）小地圖

### 場景編輯器 (`scene_editor.py`) 操作
- **表格操作：**
    - **點擊儲存格：** 開始編輯。
    - **方向鍵：** 在儲存格間移動。
    - **Enter：** 在當前行下方插入新行。
    - **Ctrl + C / Cmd + C：** 複製選中的一行或多行。
    - **Ctrl + V / Cmd + V：** 在當前選中行的下方貼上複製的行。
    - **Delete：** 刪除選中的 **空行**。
    - **點擊行號：** 選取整行。按住 Ctrl/Shift 點擊可多選。
- **小地圖預覽 (Minimap)：**
    - **滑鼠左鍵拖曳：** 平移地圖視角。
    - **滑鼠滾輪：** 縮放地圖視角。
    - **點擊表格行：** 對應的物件或軌道段會在小地圖上高亮顯示。
- **3D 預覽 (3D Preview)：**
    - **滑鼠左鍵點擊視窗：** 鎖定滑鼠以控制視角（如果未鎖定）。
    - **Tab：** 切換滑鼠鎖定/解鎖狀態。
    - **滑鼠移動 (鎖定時)：** 控制視角方向。
    - **W / A / S / D：** 前後左右移動相機。
    - **空格 / Q：** 上升 / 下降相機。
    - **Shift (按住)：** 加速移動。
    - **G：** 切換 3D 預覽中的地面網格顯示。
    - **Esc (鎖定時)：** 解鎖滑鼠。
- **選單：**
    - **File > Save (Ctrl+S)：** 儲存 `scene.txt`。
    - 單純開啟、瀏覽、關閉場景不會改動場景檔。最後開啟的場景與各場景視角存在 `editor_settings.local.json`（不進版控）；`editor_settings.json` 是隨附的預設值，編輯器只讀不寫。
    - **File > Reload (F5)：** 從磁碟重新載入 `scene.txt`（會提示是否放棄未儲存的修改）。
    - **File > 匯出成網頁：** 把目前內容（含未存檔的修改）匯出成單一 HTML。
    - **File > Exit (Ctrl+Q)：** 退出編輯器（會提示是否儲存未儲存的修改）。
    - **Edit > Copy Rows (Ctrl+C)：** 複製選中行。
    - **Edit > Paste Rows (Ctrl+V)：** 貼上行。
    - **View > ...：** 顯示/隱藏各個面板（表格、小地圖、3D預覽）。
    - **View > 播放場景聲音：** 以 3D 預覽的攝影機位置播放 `sound` 音源，預設關閉。
    - **View > 試聽選取的聲音 (F6)：** 播放目前這一行 `sound`、`turnoutsound` 或 `vehiclesound` 指令的檔案。

---

#### 備註
- 滑鼠預設鎖定於視窗中，按 Tab 或左鍵可切換鎖定狀態。
- 駕駛艙視角（C 鍵）僅於支援的場景有效。
- 重新載入 scene.txt（R 鍵）可即時反映場景檔案的變更。

## 場景命令列工具

不開編輯器也能查詢、檢查與截圖，方便腳本或 AI 助理編輯場景。預設讀 `scene.txt`，可用 `--scene 檔名` 指定。

```bash
python tools/scene_cli.py info                        # 各路線的里程、起訖點與物件數
python tools/scene_cli.py track --from 7200 --to 8600 # 里程範圍內的軌道段與行號
python tools/scene_cli.py at 7116 8536                # 里程 → 世界座標、經緯度
python tools/scene_cli.py near 25.1206 121.5061       # 經緯度 → 最近里程與側移
python tools/scene_cli.py check                       # 解析警告、缺少的貼圖、侵入軌道淨空的物件
python tools/scene_cli.py shot out.png --at 8480 --at 8480,60,40,-60,-25   # 里程,側移,高度,yaw,pitch
```

### 依樓層數貼窗戶

`textures/沿線/` 的立面貼圖一張等於一層樓、兩個開間。`building` 的 `uvmode` 用 `2`，`vscale` 填「樓層數 × 3」，就會每層剛好一排窗；`uscale` 填「每面重複次數 × 4」。例如 5 層樓、每面重複 3 次：

```
building 30 -7 40 0 0 0 20 24 16.5 沿線/公寓_米白.png 0 0 0 2 12 15
```

### 檢查小地圖底圖

列出沿線哪些路段的小地圖會露出沒有底圖的深色。`publish_web.py` 發佈網站時也會自動檢查。

```bash
python tools/check_minimap.py
```

其他程式與修改場景、補底圖、發佈網站的步驟，見 [自動化程式與工作流程](docs/自動化程式與工作流程.md)。

路線為什麼改用真實座標，以及修改軌道時的注意事項，見 [路線座標校正紀錄](docs/路線座標校正紀錄.md)。

## 匯出成網頁

把路線打包成一個 HTML 檔，可以直接傳給別人，用瀏覽器打開就能開車。貼圖與 3D 函式庫都已包在檔案裡，**不需安裝 Python，也不用連網**。以 `scene.txt` 為例，檔案約 23 MB。

網頁版有桌面版沒有的 **太陽陰影** 與 **遠景霧**，可隨時開關。

### 如何匯出

- **場景編輯器：** `File` → `匯出成網頁`，選擇存檔位置。會以編輯器目前的內容匯出，包含還沒存檔的修改。
- **命令列：**

    ```bash
    python web_export.py scene.txt
    python web_export.py scene.txt 我的路線.html
    ```

匯出後若修改了場景，需要重新匯出。

### 網頁版操作

| 操作              | 功能                                   |
|-------------------|----------------------------------------|
| W / ↑             | 加速（或按住畫面上的「加速」）         |
| S / ↓             | 煞車（或按住畫面上的「煞車」）         |
| X                 | 倒車（或按住畫面上的「倒車」），最高 25 km/h |
| 點一下畫面        | 鎖定滑鼠，移動即可轉頭                 |
| Esc               | 解除滑鼠鎖定                           |
| 觸控拖曳          | 轉頭看四周                             |
| 滾輪              | 微調車速，可倒車                       |
| V                 | 看前方                                 |
| Z                 | 望遠：依序為 3 倍、8 倍、恢復原狀，或按「望遠」；放大時轉頭會等比放慢 |
| N / P             | 跳到下一站 / 上一站                    |
| T                 | 選擇路線與車站，或按「選站」           |
| M                 | 開關小地圖（不受 H 影響）              |
| H                 | 切換按鈕與車速：都顯示 / 只留速度與站名 / 都隱藏；觸控按「隱藏」，之後點一下畫面切換 |
| Page Up / Down    | 放大 / 縮小小地圖                      |
| F                 | 開關光影（陰影與霧），或按「光影」     |
| O                 | 開關聲音，或按「聲音」                 |
| C                 | 顯示 / 隱藏車廂                        |
| R                 | 回到起點                               |
| L                 | 切換到終點後是否從頭繼續               |

網址後面加 `?station=站名` 可以直接從那一站開始，「站」字可省略；同一站有兩個方向時，再加 `&to=終點站名` 選方向，例如 `index.html?station=沙崙&to=濱海沙崙`。找不到站名就從起點開始。

### 注意事項

- **多條路線：** 場景裡有多個 `start`、軌道互不相接時，每一段是一條路線。列車到路線終點會停下，放開「加速」再按才駛入下一條。車站名稱取自貼圖檔名「站名看板單」（可加 `室內_` 前綴）。`start` 加上 `reverse` 的路線由終點開往起點，加上 `both` 的同一軌往返行駛，加上 `spare` 的不列入選站清單。桌面版沒有停車與倒開功能，會直接接到下一條。
- **單向匯出：** HTML 無法再匯入編輯器，請保留場景 `.txt` 原稿。
- **與桌面版的差異：** 沒有駕駛艙；多了陰影與霧。關閉光影後，光線與桌面版大致相同，但道碴亮度固定，不隨視角改變。
- **跑不順時：** 按 F 或「光影」關閉陰影與霧。
- **瀏覽器版本：** 需要 Chrome 80、Safari 16.4、Firefox 113 或更新的版本，並支援 WebGL 2。
- **手機：** 介面支援觸控，但尚未在實機上完整測試。請用瀏覽器開啟，通訊軟體或檔案 App 的內建預覽可能無法執行。
- **找不到的貼圖** 會以單色代替，匯出完成時會列出檔名；找不到的音效則不播放。
- **聲音：** 瀏覽器規定使用者操作過頁面後才能出聲，按「開始」後就會有聲音。
- **授權：** 公開分享前，請確認貼圖與底圖可以散布。使用 OpenStreetMap 資料的場景會在小地圖下方自動標示來源。需要標示作者的音效寫在 `sounds/標示.txt`，場景用到的項目會列在網頁的操作說明裡。
- **音效來源：** `行駛_岔軌_電車.wav` 剪自 InspectorJ 的 [Train, Accelerating Away, Clip Clop, A.wav](https://freesound.org/people/InspectorJ/sounds/410738/)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，已剪成單一次撞擊、轉為單聲道並調整音量。其餘音效由 `tools/make_sounds.py` 合成。

---

## scene.txt 檔案格式說明（最新版）

### 指令設計原則

新增或修改指令前，先對照這份原則。場景指令決定「內容」，程式決定「何時、如何執行」；沒寫指令時用程式的預設值。

- **一行一個指令：** 一行就是一筆完整的設定或物件，不靠多行累加成一項設定。
- **參數順序：** 必要的在前，可省略的在後並有預設值；檔名寫在數值前面（`building` 等物件例外，貼圖是可省略參數，排在尺寸後面）。
- **單位：** 長度用公尺，角度用度，坡度用千分比，車速用 km/h，音量用 0~1。
- **作用範圍：** 每個指令屬於下列其中一種。

| 種類 | 規則 | 指令 |
| --- | --- | --- |
| 全線設定 | 同一項目第一個生效，後面的忽略並提示，主場景因此優先於匯入的子場景 | `map`、`latlon`、`vehicle`、`vehiclesound`、`vvvfnotes`、`vvvfmodes` |
| 狀態 | 從寫的那一行起往後生效，直到下一個同類指令；`import` 結束後還原成匯入前的狀態 | `start`、`skybox`、`skydome`、`turnoutsound`、`farview` |
| 物件 | 只影響自己，座標相對於前一個 `start` 或軌道指令 | `building`、`tree`、`sound` 等 |
| 軌道 | 接在前一段軌道的末端，並更新相對原點；`vbranch` 只掛在前一段的末端，不更新原點 | `straight`、`curve`、`vbranch` |

- **同類項目要能並存時，** 用另一個指令逐筆加入，例如 `addmap`。
- **參數有誤：** 顯示檔名、行號與正確用法，略過該行，其餘照常執行。
- **兩個版本都要支援：** `scene_parser.py`（含欄位提示 `COMMAND_HINTS`）、桌面版與 `web_export.py` 一起改，並更新下方說明。

### 指令說明

scene.txt 每一行代表一個指令，空白行與 `#` 開頭為註解。下方為完整格式與參數說明範例：

```plain
# scene.txt 指令格式說明

# 座標與方向：
#   世界座標 +X 為西、+Z 為北、+Y 為上，1 單位 = 1 公尺。
#   航向角由 +X 往 +Z 量：0 度朝 +X (西)，90 度朝 +Z (北)。沒有 start 時，原點在 (0, 0, 0)、航向 90 度。
#   物件的 rel_x 正值在行進方向左側，rel_z 正值在前方。

# 1. 地圖底圖 (用於小地圖)
map <file> <cx> <cz> <scale>
# 參數說明：
#   <file>   ：底圖檔名（如 map.png），放置於 textures 資料夾。
#   <cx>     ：地圖中心點在世界座標系中的 X 座標。
#   <cz>     ：地圖中心點在世界座標系中的 Z 座標。
#   <scale>  ：地圖縮放比例 (世界單位 / 像素)。例如 0.5 表示 1 像素代表 0.5 世界單位。

# 1b. 額外底圖 (在編輯器與網頁小地圖顯示，可多行，疊在 map 上，圖中透明處露出下層；桌面版遊戲的小地圖不使用)
addmap <file> <cx> <cz> <scale>
# 參數同 map。北投至淡水的底圖由 tools/osm_drawmap.py 以 OpenStreetMap 資料繪製，
# 資料 © OpenStreetMap contributors (ODbL)。

# 2. 軌道起點 (定義電車初始位置和相對座標系原點)
start <x> <y> <z> <angle°> [reverse|both|spare]
# 參數說明：
#   <x>, <y>, <z> ：起點的世界座標。
#   <angle°>      ：起始航向角（度）。0 度朝向世界 +X 軸，90 度朝向世界 +Z 軸。
#   reverse       ：可省略。這個 start 之後的軌道由終點開往起點，例如往返兩軌都從同一端畫起時用在回程。
#   both          ：可省略。同一軌往返行駛：開到終點後，下一條路線是沿原軌開回起點，例如單線運轉的支線。
#   spare         ：可省略。備用軌：車站不列入選站清單，軌道照畫、仍可開過去。
#                   三者擇一，只影響網頁版的行駛方式，軌道與物件的位置不變；桌面版一律由起點開往終點。

# 3. 天空盒背景 (同一時間場景中只有一個背景有效)
skybox <base_name>
# 參數說明：
#   <base_name> ：天空盒貼圖的基礎名稱。程式會自動尋找 `textures/<base_name>_px.png`, `..._nx.png`, `..._py.png`, `..._ny.png`, `..._pz.png`, `..._nz.png` 這六個檔案。

# 4. 天空圓頂背景 (同一時間場景中只有一個背景有效)
skydome <texture_file> [<sun_azimuth> <sun_elevation>]
# 參數說明：
#   <texture_file> ：用於天空圓頂的單張貼圖檔名（建議是等距柱狀投影圖），放置於 textures 資料夾。
#   <sun_azimuth> <sun_elevation> ：貼圖上太陽的方位（度，由北順時針，正西 270）與仰角（0~90 度），可選，兩個要一起寫。
#              網頁版的陽光方向、影子、光線顏色與霧依它調整，仰角越低越暖越暗；省略時是白天的光線。桌面版只換天空圖。

# --- 軌道指令 (會更新當前位置和相對座標系原點) ---

# 5. 直線軌道
straight <length> [<grad‰>]
# 參數說明：
#   <length>  ：直線的水平投影長度。
#   <grad‰>   ：坡度（千分比，正值上坡，負值下坡），可選，預設 0。

# 6. 彎道軌道
curve <radius> <angle°> [<grad‰>]
# 參數說明：
#   <radius>  ：彎道半徑 (必須為正)。
#   <angle°>  ：彎道角度（度）。正值向右轉，負值向左轉。
#   <grad‰>   ：坡度（千分比），可選，預設 0。

# --- 物件指令 (座標相對於上一個 start 或最後一段軌道的起點) ---

# 6b. 岔軌 (掛在前一段軌道末端，只供觀看並發出岔軌聲，不更新位置)
vbranch curve <radius> <angle°> [<grad‰> forward|backward [<tail>]]
vbranch straight <angle°> <length> [<grad‰>]
# 參數說明：
#   forward/backward ：由前一段末端往前或往回分岔，預設 forward。
#   <tail>           ：彎道之後沿切線再接的直線長度 (公尺)，用來做道岔後接直線的橫渡線；預設 0。

# 7. 建築物 (立方體)
building <rel_x> <rel_y> <rel_z> <rx°> <rel_ry°> <rz°> <w> <d> <h> [<tex>] [<uOf>] [<vOf>] [<tAng°>] [<uvMd>] [<uSc>] [<vSc>]
# 參數說明：
#   <rel_x/y/z> ：相對於當前原點的座標 (x:左為正, y:上為正, z:前為正)。
#   <rx°>       ：繞物件自身 X 軸旋轉角度。
#   <rel_ry°>   ：繞物件自身 Y 軸旋轉角度 (相對於當前軌道方向，由上往下看逆時針為正)。
#   <rz°>       ：繞物件自身 Z 軸旋轉角度。
#   <w/d/h>     ：寬(X) / 深(Z) / 高(Y)。
#   <tex>       ：貼圖檔名 (預設 "building.png")。
#   <uOf/vOf>   ：UV 座標偏移 (預設 0)。
#   <tAng°>     ：貼圖旋轉角度 (預設 0)。
#   <uvMd>      ：UV 模式 (預設 2)。building 固定使用展開圖貼圖，這個值不影響結果，但要寫 uSc/vSc 時必須先填。
#   <uSc/vSc>   ：貼圖倍率 (預設 1.0)。1 時六個面各取十字展開圖 (橫 4 格、直 3 格) 的一格；
#                 每面重複次數為 uSc÷4、vSc÷3，要讓每面各貼滿一整張圖就寫 4 3。

# 8. 圓柱體
cylinder <rel_x> <rel_y> <rel_z> <rx°> <rel_ry°> <rz°> <rad> <h> [<tex>] [<uOf>] [<vOf>] [<tAng°>] [<uvMd>] [<uSc>] [<vSc>]
# 參數說明：(同 building，除了 <rad>/<h> 代表半徑/高度)
#   <tex> (預設 "metal.png")
#   <uvMd>    ：UV 模式 (0:世界單位, 1:物件比例, 預設 1)。
#   <uSc/vSc> ：貼圖每次重複的長度，單位公尺 (模式 0 時有效, 預設 1.0)。

# 9. 樹木 (使用交叉面片 Billboard)
tree <rel_x> <rel_y> <rel_z> <height> [<tex>]
# 參數說明：
#   <rel_x/y/z> ：相對於當前原點的座標。
#   <height>    ：樹的高度。
#   <tex>       ：樹木貼圖檔名 (建議使用帶 Alpha 通道的 PNG，預設 "tree_billboard.png" 或 "tree_leaves.png")。

# 10. 球體
sphere <rel_x> <rel_y> <rel_z> <rx°> <rel_ry°> <rz°> <radius> [<tex>] [<uOf>] [<vOf>] [<tAng°>] [<uvMd>] [<uSc>] [<vSc>]
# 參數說明：(同 building，除了 <radius> 代表球體半徑)
#   <tex> (預設 "default_sphere.png")
#   <uvMd> <uSc/vSc> ：同 cylinder。

# 11. 山丘 (基於中心點生成)
hill <cx> <base_y> <cz> <radius> <peak_h> [<tex>] [<uSc>] [<vSc>] [<uOf>] [<vOf>]
# 參數說明：
#   <cx>, <cz>  ：山丘中心相對於當前原點的座標，方向同 building 的 rel_x、rel_z。
#   <base_y>    ：山腳相對於當前原點的高度。
#   <radius>    ：山丘基底的半徑 (必須為正)。
#   <peak_h>    ：山頂比山腳高多少 (必須為正)。
#   <tex>       ：應用於山坡的貼圖檔名 (預設 "grass.png")，由正上方往下投影。
#   <uSc/vSc>   ：貼圖在整座山丘範圍內重複的次數 (預設 10.0)。
#   <uOf/vOf>   ：UV 座標偏移 (預設 0)。

# 12. 地形面 (連續的山坡，讀取高度格檔)
terrain <file> <rel_x> <rel_y> <rel_z> [<tex>] [<size>]
# 參數說明：
#   <file>  ：高度格檔，與場景檔放在同一資料夾。第一行是格距（公尺），之後每行一列高度，沿 x 遞增；列與列沿 z 遞增。
#             高度寫成 - 的點不畫，# 開頭的行是註解。
#   <rel_x/y/z> ：格子左下角相對於當前原點的座標。
#   <tex>   ：貼圖檔名 (預設 "grass.png")。
#   <size>  ：貼圖重複一次的邊長，單位公尺 (預設 20)。

# 12b. 人字形屋頂
gableroof <rel_x> <rel_y> <rel_z> <rx°> <rel_ry°> <rz°> <base_w> <base_l> <ridge_h> [<ridge_off>] [<eave_x>] [<eave_z>] [<tex>]
# 參數說明：
#   <rel_x/y/z> ：屋頂底面中心的座標，rel_y 是屋簷 (牆頂) 的高度。
#   <rx°> <rel_ry°> <rz°> ：旋轉角度，同 building。rel_ry 為 0 時屋脊與軌道平行。三個都要寫，省略會使後面的數值錯位。
#   <base_w>    ：屋頂寬 (與屋脊垂直的方向)。
#   <base_l>    ：屋頂長 (沿屋脊方向)。
#   <ridge_h>   ：屋脊比屋簷高多少 (不可為負)。
#   <ridge_off> ：屋脊偏離中心的距離 (預設 0)。rel_ry 為 0 時，正值偏向行進方向右側。
#   <eave_x> <eave_z> ：屋簷往兩側、往兩端伸出的長度 (預設 0)，兩側伸出的部分沿斜面往下延伸。
#   <tex>       ：貼圖檔名 (預設 "default_roof_atlas.png")，兩個斜面與兩面山牆各取圖中的一塊。

# 12c. 梯形屋頂 (上下底可不同大小，也用來做汽車、樹冠、錐形等)
flexroof <rel_x> <rel_y> <rel_z> <rx°> <rel_ry°> <rz°> <base_w> <base_l> <top_w> <top_l> <height> [<top_off_x>] [<top_off_z>] [<tex>]
# 參數說明：
#   <rel_x/y/z> ：下底中心的座標。
#   <rx°> <rel_ry°> <rz°> ：同 gableroof，三個都要寫。
#   <base_w> <base_l> ：下底的寬 (X)、長 (Z)，必須為正。
#   <top_w> <top_l>   ：上底的寬、長，可以是 0：一個為 0 時收成一條脊，兩個都為 0 時收成尖頂。
#   <height>    ：上底比下底高多少 (必須為正)。
#   <top_off_x> <top_off_z> ：上底中心偏離下底中心的距離 (預設 0)。rel_ry 為 0 時，正值偏向行進方向的右側、後方。
#   <tex>       ：貼圖檔名 (預設 "default_flexroof_atlas.png")，十字展開圖，每面取一格、不會重複；底面不畫。
#              不寫偏移時可以直接接貼圖檔名。

# 13. 音源
sound <file> <rel_x> <rel_y> <rel_z> [<radius>] [<volume>] [loop|once]
# 參數說明：
#   <file>   ：音效檔名，放置於 sounds 資料夾 (WAV)。
#   <radius> ：聽得到的距離 (預設 80)，越近越大聲。
#   <volume> ：最大音量 0~1 (預設 1)。
#   loop/once：loop 在範圍內反覆播放 (預設)；once 每次進入範圍播放一次。

# 13b. 岔軌音效 (狀態指令：對之後的 vbranch 與軌道段有效)
turnoutsound <file> [<volume>]
# 參數說明：
#   <file>   ：車輪壓過岔軌時播放的音效。沒有此指令時使用 行駛_岔軌.wav。
#   <volume> ：音量 0~1 (預設 1)。路線的起點或終點若接在另一條軌道上，也會當成岔軌。
#              尖軌處以八成音量播放，岔心處以全音量播放；車速越快越大聲。

# 13c. 列車行駛聲 (全線設定，沒寫的項目用預設值)
vehiclesound <motor|roll|brake> <file> [<volume>] [<motor_hz>]
vvvfnotes <step_km/h> <note1> [<note2> ...]
vvvfmodes <from_km/h> <to_km/h> <note_from> <note_to> [...]
# 參數說明：
#   vehiclesound ：馬達、滾動、煞車聲的音檔與音量 (0~1，預設 1)。<motor_hz> 只用於 motor，是音檔本身的音高 (預設 220)。
#   vvvfnotes    ：起步音階。車速每增加 <step_km/h> 換一個音；音高是從 F3 起算的半音數 (-24~36)。
#   vvvfmodes    ：起步之後隨車速滑升的各段，四個數一段，全部寫在同一行；不要滑升則寫 vvvfmodes off。

# 13c-2. 平板車廂 (全線設定)
vehicle <length> <width> <floor_h> <wheel_d> <wheelbase> <bogie_spacing> <eye_h> [<eye_left>]
# 參數說明：
#   網頁版畫出只有底盤與駕駛台的車廂，視點固定在駕駛座上；沒有此指令時不畫車廂。單位公尺，高度由鋼軌頂面起算。
#   有車廂時，列車在路線兩端會停在整部車都還在軌道上的位置。
#   <length> <width>  ：車長 (至少 5)、車寬。
#   <floor_h>         ：底盤面高。輪子放不進底盤下時，視為低底盤：地板加輪罩、駕駛座墊高 0.25。
#   <wheel_d> <wheelbase> <bogie_spacing>：輪徑、軸距、兩組轉向架的中心距；中心距 0 表示中間只有一組。
#   <eye_h> [<eye_left>]：駕駛視點的高度 (至少比底盤面高 1.2)、離中心線偏左的距離 (預設 0，負值偏右)。
#   兩個版本的岔軌聲都依車軸位置播放；桌面版的駕駛艙畫面不受影響。

# 13d. 遠景物件 (狀態指令：對之後的物件有效)
farview <distance>
# 參數說明：
#   <distance>：之後的物件在這個距離 (公尺) 內都看得到，用於大橋、高塔等地標；0 恢復一般可視距離 (約 800)。
#              網頁版的霧跟著拉長，到這個距離時完全淡出。寫在地標的子場景檔開頭即可，import 結束後自動還原。

# 14. 經緯度錨點 (全線設定)
latlon <lat°> <lon°>
# 參數說明：
#   把目前軌道端點 (沒有軌道時是 start 的位置，兩者都沒有時是世界原點) 對應到這組緯度、經度，方位固定為 +X 西、+Z 北。
#   經緯度形式的 import 需要它，所以要寫在那些 import 之前。

# 15. 匯入子場景
import <file>
import <file> <lat°> <lon°>
import <file> <rel_x> <rel_y> <rel_z> [<angle°>]
# 參數說明：
#   <file>          ：場景檔名，路徑相對於寫這一行的檔案。
#   只寫檔名        ：子場景的原點與方向同當前原點，例如車站檔接在所屬的軌道指令後面。
#   <lat°> <lon°>   ：檔名後恰好兩個數字時當成經緯度。子場景原點放在該經緯度、高度 0，方向對齊世界座標 (不受軌道方向影響)。
#                     場景要先有 latlon，否則顯示警告並改用只寫檔名的方式。
#   <rel_x/y/z>     ：子場景原點相對於當前原點的座標，同 building。寫在第一個 start 之前就等於世界座標。
#   <angle°>        ：子場景轉動的角度 (預設 0)，由上往下看順時針為正，與 building 的 rel_ry 相反。
#   子場景可以再匯入別的檔案，循環匯入會略過；同一個檔案可以匯入多次。
#   匯入結束後，原點、方向與各個狀態指令都還原成匯入前的樣子。

# 備註：
# - `skybox` 或 `skydome` 指令會設定其後的軌道段開始時的背景。第一個出現的背景指令也會作為初始背景。
# - 物件指令的座標 `rel_x/y/z` 和相對 Y 旋轉 `rel_ry` 是相對於定義它們之前的最後一個 `start`，或最後一段軌道 (`straight`, `curve`) 的起點和方向。
# - 帶 [] 的參數代表可省略，將使用預設值。
# - 指令順序很重要。
```

---

#### 範例
```plain
map map.png 0 0 1.0
start 0 0 0 0
straight 100
curve 50 90 0
building 10 0 5 0 0 0 10 10 10 building.png
cylinder 15 0 5 0 0 0 2 10 metal.png
tree 20 0 5 8
```

---

## 紋理與地圖 (更新)

*   所有紋理檔案（建議使用 `.png` 格式以支援透明度，特別是樹木和可能的 UI 元素）應放置在名為 `textures` 的子資料夾中。
*   **天空盒 (Skybox)** 需要六張圖片，命名格式為 `<base_name>_px.png`, `..._nx.png`, `..._py.png`, `..._ny.png`, `..._pz.png`, `..._nz.png`，同樣放置在 `textures` 中。
*   **天空圓頂 (Skydome)** 使用單張圖片（建議是等距柱狀投影格式），放置在 `textures` 中。
*   小地圖底圖檔 (`map` 指令指定) 同樣放置在 `textures` 中。
*   程式會自動載入 `scene.txt` 中指定的紋理，或使用預設紋理。

---

## 授權

程式碼、場景檔（`.txt`）、文件的文字，以及 `tools/make_sounds.py` 合成的音效，採 [MIT 授權](LICENSE)：可以自由使用、修改、散布與商用，只要保留著作權聲明與授權全文。

以下項目**不在** MIT 授權範圍內：

- **圖片：** `textures/`、`map/`、`docs/` 裡的圖檔。部分貼圖取自照片、線上地圖截圖、車站資訊圖或圖庫插畫，權利屬於各自的權利人；要散布或商用時，請換成自己的圖，或自行取得授權。
- **OpenStreetMap 資料：** 場景檔、`tools/scene_gen/*.json` 與小地圖底圖中取自 OSM 的部分，© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，採 ODbL 授權。
- **其他機構的資料：** 場景中參考國土測繪中心等來源的部分，依各來源的使用規定。
- **岔軌聲：** `sounds/行駛_岔軌_電車.wav` 剪自 InspectorJ 的錄音，採 CC BY 4.0 授權，標示方式見 `sounds/標示.txt`。
- **Three.js：** `web/vendor/` 採它自己的 MIT 授權，見 [three.LICENSE](web/vendor/three.LICENSE)。

站名與標誌屬於各自的權利人。本專案是個人作品，與臺北捷運公司、新北捷運公司無關。

---

## Support the Project! ❤️

This project is a labor of love, and I'm incredibly grateful for your use and feedback. If you appreciate what I'm building and want to help keep it going, any contribution would be greatly appreciated!  Your support allows me to dedicate more time to development, bug fixes, and new features.

You can support us in the following ways:  
[![paypal](https://www.paypalobjects.com/en_US/i/btn/btn_donateCC_LG.gif)](https://www.paypal.me/pondahai)




