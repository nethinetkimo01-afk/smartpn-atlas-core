# TEST_ARTIFACT_POLICY —— 測試產物 vs 夾具基準(C-1392,夜間工單 20261010 第一項)

測試**輸出**(截圖、`*_out.json`、log、`c007c_role_result.json` 這類中間結果)一律寫到 repo 之外:`DC\5_產出\測試產物\`(或環境變數 `SMARTPN_TEST_OUT`),repo 內不保留。

**夾具基準不是產物,不得移出 repo**。判準(任一成立 = 基準,不得搬):
1. 測試/腳本**讀取**它作為輸入或比對對象(`open(...,'r')`、`json.load`、`read_csv`、逐位元比對的黃金檔)。
2. 檔名出現在某個測試的 `FIXTURE` / `BASELINE` / `EXPECT` 常數,或 `ATLAS_FIXTURE_DB` 指向它。
3. 它在建包清單(`build_129_pack.PACK_FILES`)裡,是交付包的一部分。

搬檔前必做:`grep -rn "<檔名>"` 確認沒有任何讀取端。只有『只被寫、從不被讀』的檔才算產物。
`c007c_role_result.json` 屬於**產物**(由 `test_c007c_role_journeys.py` 寫在系統暫存目錄,`test_foundation_lock_audit.py` 讀;從未進過 repo;缺檔 = 沒先跑完 c007c,不是被誤移)。

## 量測輸出不得覆寫(2026-10-12,中樞 20261012_0850 條 3,立即生效、適用所有量測腳本)

- 每份量測輸出一律帶時間戳檔名(`tools/_outname.py` 的 `stamped()`:同秒再撞加 `_1`、`_2`…,**絕不回傳已存在的路徑**),前一份一律保留。
- 量測輸出的開頭必須寫死量測條件:來源/目標 id、分區、EOLR、『可見格數』的定義(哪張表、哪些欄、以畫面為準還是後端為準)、母本檔的路徑與 sha256。
- 緣由:分區匯入同一件事先後量到 5 格、12 格、0 格,原始 JSON 被覆寫,原因還原不了(量測條件沒寫死)。與 945→951 同一個病:口徑不明。
- 已套用:verify_import_post_groups.py、verify_import_zone_ui.py、verify_health_stale.py、verify_spec92.py。其餘舊工具未回頭改,新寫的量測腳本一律照此條。

## 長時間演練/驗證:逾時 + 結束標記,不得用輪詢當判定機制(2026-10-12,中樞 20261012_0940 條 2)

- 一律用 `python tools/run_bounded.py <逾時秒> <輸出檔> -- <指令…>` 跑(演練建議 600 秒起,逐步可調;`test_deploy_129_pack_drill` 實測約 20 分鐘,要給 1500 以上)。
- 輸出檔最後一行必為 `drill_exit=<code>`;逾時為 `drill_exit=TIMEOUT`(包裝自己出例外為 `drill_exit=WRAPPER_ERROR`)。**逾時 = 判定逾時**,不是通過也不是失敗,據實記錄。
- 逾時只終止包裝自己啟動的那一個子行程 pid(不用 `taskkill /T`、不 pattern kill),再唯讀列出仍在的 python 行程,由人逐 pid 判斷清理。
- 緣由:演練沒有時限 → 只能輪詢等待 → 等待行程被系統中止 → 什麼結論都沒有。2026-10-10 的更新鈕事故也是 `/T` 把更新程序自己殺了,同一個坑不踩第二次。
- 驗證:`tools/test_run_bounded.py`(正常/非 0/逾時/起不來,各自寫標記)。
