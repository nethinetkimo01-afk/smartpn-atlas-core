# IE 系統 · 缺口清單(靜態比對,未跑任何測試)

**產生**:2026-08-10 by 中樞
**方法**:`IE_標準格式.csv`(251 欄 / 22 分區,規格)逐欄比對 `IE_系統欄位清單.csv`(189 欄,真庫枚舉實得)
**★全部靜態比對得出,沒有跑任何測試。**

---

## 結論一句

**規格 251 欄,系統缺 54 欄,缺口率 21.5%。五個分區有缺,其中兩個【整個分區不存在】。**

---

## 五個缺口,依嚴重度

### 🔴 1. `cutting/裁斷機` 缺 18 欄 —— 橫向多工序欄群整組不見

系統實得 15 欄,`post_*` **一欄都沒有**:

| 工序欄群 | 中文 | 缺 |
|---|---|---|
| `post_marking` | 印線畫線(劃線) | std / theory / actual |
| `post_skiving` | 削皮 | std / theory / actual |
| `post_attach` | 貼補強 | std / theory / actual |
| `post_edge` | 塗邊 | std / theory / actual |
| `post_heat` | 熱壓 | std / theory / actual |
| `post_polish` | 打磨 | std / theory / actual |

★**這是 Jim 2026-08-01 抓過的同一個 class-1**:「裁斷欄位被統一成 6 欄 = 丟了起點的橫向多工序欄群」。
當時 C-007 記載「後端補回 23 欄,含裁斷橫向 post 欄群 12 欄」。
**現在真庫枚舉實得 `post_* = []`** —— 不是沒補完,是**又不見了**。

### 🔴 2. `cutting/EMMA` 缺 15 欄

同一組 `post_*`(marking / skiving / attach / edge / heat 各三欄)。

### 🔴 3. `stitching/折边` 缺 9 欄 —— **整個分區不存在**

規格 9 欄:`process_name / machine_type / normal_time / allowance_pct / standard_time /
production_target / theory_operators / actual_operators / eolr`
**系統 0 欄。** 員工打開針車頁看不到這個分區。

### 🔴 4. `cutting/移印` 缺 6 欄 —— **整個分區不存在**

規格 6 欄:`mat_cat / part_name / standard_time / production_target / theory_operators / eolr`
**系統 0 欄。**

### 🔴 5. `cutting/YINGHUI` 缺 6 欄

`post_marking` 與 `post_skiving` 各三欄。

---

## ⚠️ 反向缺口:系統有、規格沒有

`assembly/成型` —— 系統 8 欄,標準格式 **0 欄**。
F-115 記過「成型 真庫 120 列,但不在 `ZONES_FALLBACK['assembly']`」。
**兩邊方向相反,需確認:是規格漏列,還是系統多做?**

---

## 不是缺口的(排除,免得被誤判)

| 項 | 為什麼不是缺口 |
|---|---|
| `seq` 18 個分區「缺」 | **即時算、不落地**,本來就不該在真庫。規格書 v3 標「— 即時算不落地」 |
| 十三個 ✅ 分區 | 規格與系統逐欄相符,零缺口 |

---

## 這份怎麼用

1. **這 54 欄補完之前,SIM 跑不完** —— SIM 只涵蓋系統現有的 21 分區,
   移印與折边**根本不會出現在畫面上**,跑得再順也證明不了「員工填得完」。
2. **補欄順序建議**:先補兩個不存在的分區(折边、移印)→ 再補 `post_*` 三組(裁斷機、EMMA、YINGHUI)。
   前者是「看不到」,後者是「看得到但欄不全」。
3. **每補一個分區就跑一次紅向**:抽掉該分區 → 必紅;還原 → 綠。
4. ★**補 `post_*` 時對照 F-002 原文**:裁斷是橫向多工序欄群,
   同列部件橫跨各工序各填各的、**不一定都有** —— 沒有的欄**根本不畫**,不是畫了留空。
