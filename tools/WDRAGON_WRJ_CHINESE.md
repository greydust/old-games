# WRJ 繁中化紀錄

## 2026-12-03：工具整理與原始檔唯讀

目前工具不再套用或還原至 `local/binary/`。預設工作副本為
`local/extracted/WDRAGON/wrj-chinese-work/game/`，套件與完整中文化備份為同層
`package-build/`。`--game`、`--output` 等所有寫入目標必須解析至
`local/extracted/` 的子目錄；目錄內不允許符號連結或 junction。
路徑防護及套用／還原雜湊檢查使用明確例外，不依賴可由 `python -O` 關閉的 assert。

以下是目前可重建流程，需要此專案本機既有的韓文原始備份、繁中字庫與字型載入器。
不是通用的任意版本補丁。若來源已經中文化，不能再當作未中文化基準重跑。

```powershell
python tools/prepare_wrj_chinese_test.py --apply --source "local/extracted/WDRAGON/wrj-zh-backup-20261020-021346/game"
python tools/fix_wrj_chinese_decoder.py --apply
python tools/localize_wrj_chinese.py
python tools/localize_wrj_chinese.py --apply
python tools/localize_wrj_chinese.py --verify
```

第一步只在目標不存在時從 `--source` 複製至工作副本；既有副本不會被來源覆蓋。
`--source` 可讀取原始目錄，`--game` 始終只能指定 extracted 中的副本。
三個步驟的 `--apply` 均只修改副本；備份使用 UTC 時間及微秒建立唯一名稱。
產生的 start.cmd 指向本專案實際模擬器路徑，不再假設工作副本仍位於原韓版的目錄深度。

還原依序使用各步驟輸出的實際備份路徑，先完整中文化、再字碼修正、最後第一階段。
完整中文化還原需帶相同的 `--output`（預設值不必指定）；若以 `--game` 指定其他副本，
每一階段都需傳入同一路徑。工具先核對全部待還原檔案及備份雜湊，任何一筆不符即停止，
不會先還原部分檔案。新產生的存檔與未列入套件的檔案不能被悄悄覆蓋或刪除。

可另外生成顯示路徑驗證程式，輸出到工作區的新目錄：

```powershell
python tools/verify_wrj_chinese_render.py
python tools/verify_wrj_full_chinese.py
```

兩者只生成測試程式與 DOSBox 配置；須另以模擬器執行，再使用相同工具的 `--inspect`
檢查 SCREEN.BIN 並輸出 PNG。產生測試程式並不代表畫面已通過，資料驗證報告的
`original_renderer_ui_verified` 預設為 false，歷史畫面證據另見下文。

### 本次實際驗證

入口：`python tools/verify_wrj_workspace.py`（Python 3.11，無外部套件）。
證據保留在 `local/extracted/WDRAGON/workspace-validation/run-0i452efd/`，不納入 Git。

- 21 次命令測試包含完整產生／套用／驗證／還原，10,233 個文字欄位及1,024筆對話索引通過。
- 三個修改工具拒絕將 `--game` 指向原始目錄；在 `python -O` 下亦拒絕。
- 顯示驗證工具拒絕將輸出設為原始目錄；備份路徑穿越、絕對路徑與 drive-relative 路徑被拒絕。
- 重複套用字碼補丁的簽章不符會停止；還原測試中的存檔被改動時，其他檔案亦完全未被覆寫。
- 三階段還原後與韓文基準逐檔雜湊一致，額外建立的無關檔案保留。
- WRJ、WDRAGON、Dragon 與韓文基準共607個來源檔案在測試前後雜湊一致。
- 本次僅重新驗證資料與隔離流程、生成兩種顯示測試程式，未重新執行模擬器或完整通關。

以下為2026-10月的歷史操作、資料依據與當時驗證結果。涉及直接修改韓版目錄的文字與
舊還原指令僅記錄當時行為，不能作為目前工具允許寫入原始目錄的依據。

## 更新包檔案核對（2026-10-22）

以首次修改前完整備份 `wrj-zh-backup-20261020-021346/game/` 與目前韓版目錄遞迴逐檔比較 SHA-256，確認目前有 26 個新增或不同檔案。這是對本機備份的比較，不能保證其他來源韓版完全相容。

一般更新包需要的 24 個差異檔案（保留相對目錄）：

```text
CAPKR.COM
D7END.EXE
D7OPEN.EXE
D7OVER.EXE
END_S12.DAT
END_S13.DAT
END_S14.DAT
GAMEOVER.DAT
ICONGRF.DAT
KI.EXE
KI_hard.EXE
KI_light.EXE
KI_medium.EXE
MIXFONT.COM
OPEN_S1.DAT
OPEN_S6.DAT
PLAY.BAT
SINARIO.DAT
SINARIO_original.DAT
TALK.DAT
ZHSTR.EXE
new sinario/sinario_1357.dat
new sinario/sinario_2468.dat
new sinario/SINARIO.DAT
```

另兩個差異為 `SAVE.DAT`（個人存檔，不宜隨一般更新包覆蓋他人進度）與 `FONTKR.BIN`（CAPKR.COM 啟動時保存的記憶體 callback 位址，由 PLAY.BAT 每次重新產生，不應散布）。

完整中文化曾套用 34 個檔案，但其中部分資源與原韓版相同；更新包應依原始備份的最終差異，而非直接照搬該次套用清單。`start.cmd`、`dosbox-x.conf` 目前不在韓版遊戲子目錄內，歷史啟動配置記錄不能視為目前檔案狀態，不列入必要差異檔。接收者需在既有 DOS 環境透過 PLAY.BAT 安裝雙字型服務再啟動遊戲；直接執行 KI.EXE 不會完成該流程。

## 遊戲介面與資源中文化（2026-10-20，歷史驗證）

使用者確認武將中文顯示成功後，明確授權繼續把遊戲內容全部中文化。
`localize_wrj_chinese.py` 在 `local/extracted/WDRAGON/wrj-chinese-full-v2/`
先產生可檢查的套件，再以 `--apply` 備份並套用原目錄。

本次套用 34 個檔案、10,233 個文字欄位（包含四個難度版本的同一介面），涵蓋：

- 四種難度的系統選單、列表、狀態、編成、財政、外交、日期、設定與錯誤訊息。
- SINARIO.DAT、SINARIO_original.DAT、SAVE.DAT 與 new sinario 下三個備用劇本。
  全部劇本標題、據點名、武將姓名及另一姓名欄均轉成繁中。
  存檔只替換文字欄，其他遊玩狀態逐 byte 不變。
- 繁中版 TALK.DAT 與開場、結局、敗北程式及圖像、ICONGRF 介面圖集。
  顯示資源取自本機 Dragon 包；沒有以整份繁中主程式取代韓版 KI.EXE。
- 遊戲外的第三方編輯器、HWP 說明書、擷取網頁及其圖片不屬於這次遊戲資源修改範圍。

中文資料比對改用未受訓練場修改的 Dragon/原劇本；不能用目前 WDRAGON 的
據點表作原版對照。韓版城池順序與繁中不同，改以座標建立對照，再處理新增據點。
韓文自訂字碼已從 SGM.COM 反組譯確認：字模前 4096 bytes 為英文字型，
雙 byte 字模索引為 `(high-81)*189 + low-40`，對應韓文字型的 96 欄字碼表。
`wrj_text.py` 提供讀寫；8140 是空白補位，必須特別處理。

補充劇本中 곽찬、유포、엄만、태모、징흥、이희、적소 等拼寫異常名字，
以肖像及能力、適性、圖形等記錄欄核對，分別對應郭汜、劉表、嚴顏、蔡瑁、蔣欽、李恢、郝昭。
相同方式也對照出 유랑／劉璋、한부／韓遂、제갈조／諸葛瑾。
這是記錄比對還原，並非單靠韓文讀音猜漢字。
高句麗人物另核對漢字：高延優、乙巴素、劉屋句、密友、紐由、高優婁、毌丘儉。
核對資料可見[韓國史資料庫的密友記錄](https://db.history.go.kr/common/compareViewer.do?levelId=sg_045r_0050_0020&type=ancient)、
[高優婁記錄](https://db.history.go.kr/item/compareViewer.do?levelId=sg_016_0040_0070)、
[紐由記錄](https://db.history.go.kr/common/compareViewer.do?levelId=sg_017r_0020_0150&type=ancient)。

**未確認譯名：新增關卡 영주관 暫譯「靈州關」；這不是已確認的原始中文名稱。**
韓文名字選擇頁的十個分組標題，改用甲至癸作組別標籤；未改變其分組及選擇邏輯。

驗證：`python tools/localize_wrj_chinese.py --verify`。
目前 1,208 種使用字元（含原繁中對話）均有字模。原對話含 CP950 的 F9D8（裏），
因此對話檢查使用 CP950。兩版 1,024 個對話索引的非 NUL 控制碼逐項相同。
KI 的非文字區域、劇本與存檔的非文字欄、戰術及世界地圖、頭像均核對不變。

`verify_wrj_full_chinese.py` 使用已中文化的主程式原繪字路徑繪製介面檢查頁，
已目視確認主選單及各列表標頭的中文。打包狀態表沒有 NUL 結尾，不用一般
字串函式直接繪製整塊狀態表，以免把後面的數值顯示成字元；遊戲原本按欄位讀取。
輸出在 `local/extracted/WDRAGON/wrj-full-chinese-runtime/ui.png`。
所有驗證資料保存在 local/extracted；未宣稱已完成所有事件與完整通關測試。

本次還原至上一個「只有武將／對話中文」版本：

```powershell
python tools/localize_wrj_chinese.py --restore local/extracted/WDRAGON/wrj-chinese-full-v2/backup-20261020-024900
```

工具會先檢查全部檔案雜湊；若使用者已產生新的存檔或修改檔案，會停止，
避免以舊備份覆蓋後續進度。備份保留在上述目錄。

以下為先前測試過程，並非目前版本仍未處理的項目。

**第一版使用者回報沒有中文、姓名亂碼；字型探針不足以驗證完整文字路徑。**
第二次修正已增加遊戲字碼切分修正，詳見下節。

## 字碼切分修正（2026-10-20）

韓版 KI.EXE 原檔 0xFB5F（MZ 載入映像 0xF85F）的字碼分類函式使用
Shift-JIS 規則：A0～DF 當單 byte，EC40 以上加 0400。這會把 Big5
中文切成半形字，或改寫字碼；因此直接呼叫字型 callback 成功，仍會在遊戲中亂碼。

`python tools/fix_wrj_chinese_decoder.py --apply` 備份四個難度主程式後，
將該 34-byte 函式改成高 byte >=80 保留雙 byte，其他保留原單 byte 輸出。
其餘位元組完全不變。此修改涉及顯示程式，不涉及 AI、戰鬥或難度參數。
先前「主程式不變」僅描述第一版；第二版已修改這段字碼分類函式。

`python tools/verify_wrj_chinese_render.py` 產生隔離驗證程式，保留原主程式的
文字解析、字型查詢與 VGA 繪字函式，只替換入口，直接繪製指定中文字串。
以 DOSBox-X 執行前後兩版，再以 `--inspect` 將四個 VGA 平面轉成 PNG。
已目視確認修正後「臥龍傳　袁胤　曹操　劉備　北」正常顯示。
驗證圖片與畫面記憶體位於 `local/extracted/WDRAGON/wrj-decoder-render/`。
這是實際遊戲繪字路徑測試，仍非完整選單操作、滑鼠與試玩驗證。

2026-10-20 使用者明確要求直接修改韓文版原目錄，並移入 WDRAGON 的啟動檔。
當時的 `--apply` 與 `--restore` 曾用於這項原目錄測試；2026-12-03整理後已撤除該入口，
目前僅允許操作 `local/extracted/` 內的副本。
網站不受影響。

## 第一版套用範圍（歷史紀錄）

`python tools/prepare_wrj_chinese_test.py --apply` 先完整備份韓文目錄到
`local/extracted/WDRAGON/wrj-zh-backup-<時間>/game/`，再修改韓文目錄。
目前實際使用備份為 `wrj-zh-backup-20261020-021346`。

- `KI.EXE` 與三個難度變體逐 byte 不變，地圖、存檔及原有 GRZ.BAT 不變。
- TALK.DAT 使用本機繁中版；對話索引與控制碼在韓版中的語意尚待完整遊玩驗證。
- SINARIO.DAT 只替換姓名欄，不改能力、狀態、位置或其他數值。
  以韓包 SINARIO_original.DAT 與繁中劇本的同章同槽建立姓名對照，
  排除一對多、以及韓版新增／更名的記錄，共替換 939 個六 byte 姓名欄。
  **同槽身分對應仍屬待驗證假設**；不能將此結果視為原始中文設定。
  城名對照要求同座標，本次符合並替換者為零；城名仍是韓文。
- 舊存檔、備用劇本、選單、片頭片尾及圖像未中文化。

## 雙字型服務

韓包使用 SGM.COM + GARYO.FNT，其已檢視文字使用低於 A1 的雙 byte 字碼。
遊戲與繁中版都以 INT 15h AX=5000 查詢 8×16、16×16 字模 callback。

PLAY.BAT 先安裝韓文字型，再由 CAPKR.COM 保存兩個 callback，接著安裝
ZHSTR.EXE 與 MIXFONT.COM。MIXFONT 將 CH=0 分派至韓版英文字模，
非零且 CH<A1 至韓文字模，CH>=A1 至 Big5 字模。其餘 INT15 查詢鏈回原服務。
這個字碼界線尚未針對所有韓文資源逐項驗證。

ZHSTR.EXE 使用既有兩 byte 字庫檔名修正候選，讀 END_S13/14。
該候選先前單獨使用曾造成文字與滑鼠消失，不能宣稱它單獨已修復。
本次保留韓版 SGM 的英文字型及服務，用獨立 DOSBox-X 副本驗證：

- 安裝前後，韓碼 90C5 的 32 byte 字模完全相同且非空。
- Big5 A55F（北）取得的字模與繁中字庫 30 bytes 加兩個零完全相同。
- 自動安裝流程成功退出。

探針輸出與驗證保存在 `local/extracted/WDRAGON/wrj-zh-runtime/`。
以上只驗證字型 callback，**未驗證完整遊戲、滑鼠、選單、換場及所有對話**。

## 啟動與還原

韓文目錄的 start.cmd 來自 WDRAGON，模擬器相對路徑增加一層 `..`。
dosbox-x.conf 原樣複製（實際檔名不是 doxbox-x.conf），由其 PLAY.BAT 進入測試。
請完全結束先前 DOSBox，再使用 start.cmd，先測新遊戲。

還原本次修改：

```powershell
python tools/localize_wrj_chinese.py --restore local/extracted/WDRAGON/wrj-chinese-full-v2/backup-20261020-024900
python tools/fix_wrj_chinese_decoder.py --restore local/extracted/WDRAGON/wrj-decoder-backup-20261020-023333
python tools/prepare_wrj_chinese_test.py --restore local/extracted/WDRAGON/wrj-zh-backup-20261020-021346
```

還原只處理本次改過或新增的檔案，保留存檔；如果測試檔案另被修改則停止，
避免覆蓋後續修改。完整備份另保留所有原檔與 SHA-256。
