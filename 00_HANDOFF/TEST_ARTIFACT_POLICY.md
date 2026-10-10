# TEST_ARTIFACT_POLICY —— 測試產物 vs 夾具基準(C-1392,夜間工單 20261010 第一項)

測試**輸出**(截圖、`*_out.json`、log、`c007c_role_result.json` 這類中間結果)一律寫到 repo 之外:`DC\5_產出\測試產物\`(或環境變數 `SMARTPN_TEST_OUT`),repo 內不保留。

**夾具基準不是產物,不得移出 repo**。判準(任一成立 = 基準,不得搬):
1. 測試/腳本**讀取**它作為輸入或比對對象(`open(...,'r')`、`json.load`、`read_csv`、逐位元比對的黃金檔)。
2. 檔名出現在某個測試的 `FIXTURE` / `BASELINE` / `EXPECT` 常數,或 `ATLAS_FIXTURE_DB` 指向它。
3. 它在建包清單(`build_129_pack.PACK_FILES`)裡,是交付包的一部分。

搬檔前必做:`grep -rn "<檔名>"` 確認沒有任何讀取端。只有『只被寫、從不被讀』的檔才算產物。
`c007c_role_result.json` 屬於**產物**(由 `test_c007c_role_journeys.py` 寫在系統暫存目錄,`test_foundation_lock_audit.py` 讀;從未進過 repo;缺檔 = 沒先跑完 c007c,不是被誤移)。
