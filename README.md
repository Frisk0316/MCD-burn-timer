# 麥當勞炎上計時器（非官方）

**[→ 線上版本](https://frisk0316.github.io/MCD-burn-timer/)**

統計台灣麥當勞距離上次輿論爭議過了多久，並列出歷次事件與新聞來源。

> 本專案與麥當勞公司及其在台經營者無任何關聯，亦未獲授權或贊助。「麥當勞」為其權利人之商標，此處僅用於指稱報導對象。

## 運作方式

GitHub Actions 每天 10:23（台灣時間）抓 Google News RSS。符合以下條件時自動新增事件並重置計時：

- 標題指出是麥當勞或店方道歉、被批評或被罰
- 至少 3 家不同媒體報導同一件事（Yahoo、LINE 等轉載平台不算）
- 不是國外麥當勞、不是客人自己被炎上，也不是 60 天內舊事件的後續報導

門檻都在 `scripts/fetch_news.py` 開頭。

## 修正誤判

在 `incidents.json` 找到該筆事件，加上 `"rejected": true`。計時器會退回上一起事件，同一則新聞也不會再次觸發。不要直接刪除，否則隔天可能又被抓回來。

## 手動新增事件

直接編輯 `incidents.json`：

- 至少附兩個媒體來源，並用自己的話寫摘要，不貼新聞原文或照片
- 用「據報導」等中性寫法，公司有回應、案件有不起訴等進展時一併寫入
- 不寫當事人姓名，或任何可識別被害人的資訊
- `keywords` 填事件關鍵字，用來避免後續報導重複觸發

## 本地預覽

```bash
python scripts/test_fetch_news.py   # 檢查規則與資料
python -m http.server 8080          # 開啟 http://localhost:8080
```

不需要安裝任何套件（Python 3.10 以上）。

## 部署

推上 GitHub 後，到 Settings → Pages，選 `main` / `root`。頁尾的「更正或下架」會自動連到該 repo 的 Issues，請保持 Issues 開啟。
