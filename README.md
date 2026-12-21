# 批踢踢 Redesign：第 14 組 WEB 期中專題

以作業一的 PTT Bad UI 分析為基礎，用 **Django + Neon PostgreSQL** 實作重新設計的論壇網站，並部署到 **Render**。

---

## 一、網站功能對照表（寫報告時可直接引用）

| 頁面 | 網址 | 對應 Bad UI 問題／作業一分鏡 |
|---|---|---|
| 首頁（登入前） | `/` | 問題 1：四大入口，包括搜尋框、熱門看板、熱門文章、登入註冊（畫面 1-1、2-1） |
| 首頁（登入後＝個人儀表板） | `/` | Persona C：我的收藏、看板動態、最近瀏覽（畫面 3-1） |
| 分類看板 | `/boards/` | 問題 2：分類標籤，看板名稱旁附中文說明，可篩選與排序 |
| 看板文章列表 | `/bbs/Tech_Job/` | 問題 3：麵包屑導航。另有最新／熱門切換、板內搜尋、前綴篩選，以及 FAB 發文按鈕（畫面 1-2、3-2） |
| 文章內文 | `/post/1/` | 問題 4、5、6：卡片式推文區、推文輸入框、FAB，圖片與 YouTube 自動嵌入（畫面 1-3、3-3） |
| 搜尋結果 | `/search/?q=面試` | Persona B：可依時間、看板、分類篩選，可依相關度、最新、熱門排序，關鍵字會標示出來（畫面 2-2） |
| 我的收藏 | `/me/` | 收藏管理、最近瀏覽、我的文章（需登入） |
| 註冊／登入／發文／編輯 | `/signup/`、`/accounts/login/`、`/post/new/`、`/post/<id>/edit/` | 會員功能（含作者編輯文章） |
| Django 後台 | `/admin/` | 管理會員、權限、分類、看板、文章、推文、收藏、瀏覽紀錄 |

### 登入前和登入後的差異（老師會測）

| 功能 | 未登入 | 已登入 |
|---|---|---|
| 首頁 | 新手導覽，有搜尋框、熱門看板和熱門文章 | 個人儀表板，有收藏看板、看板動態和最近瀏覽 |
| 左側欄 | 顯示「登入解鎖更多功能」 | 顯示「我的最愛」看板清單 |
| 推文 | 看得到推文，但要推文會被導向登入頁 | 可以推、噓、→ |
| 收藏看板／發文 | 按鈕顯示為「登入以收藏／發文」 | 可以收藏，也有右下角 FAB 可以發文 |
| 我的收藏 `/me/` | 會導向登入頁 | 可以管理收藏、看瀏覽紀錄 |

### 資料表（Neon PostgreSQL）

`auth_user`（會員）、`Category`（看板分類）、`Board`（看板）、`Post`（文章）、`Comment`（推文）、`Favorite`（收藏看板）、`BrowseHistory`（瀏覽紀錄）
作業二新增：`PageView`（頁面瀏覽／停留）、`UserEvent`（操作事件）、`Reaction`（讚／倒讚）、`Feedback`（意見回饋）

---

## 作業二：Week 10、11 使用者回饋與行為紀錄

### Week 10：新增的功能

| 功能 | 位置 | 說明 |
|---|---|---|
| 按讚／倒讚 | 每一頁底部「這個頁面好用嗎？👍 👎」 | 每位訪客對每個頁面一票。再按一次可以取消，按另一個可以改票。票數即時更新 |
| 意見表單 | 頁底「✍ 寫下意見」按鈕，或畫面右側的「💬 意見回饋」浮動按鈕 | 欄位有回饋類型（介面設計、功能建議、錯誤回報、內容、其他）、1～5 星滿意度、意見內容、暱稱。不用登入也能填 |
| 主要操作紀錄 | 全站 | HTML 上標了 `data-track` 的按鈕、連結和表單會自動記錄，事件清單見下表 |
| 頁面前景停留時間 | 全站 | 只計算分頁在前景的時間，切到其他分頁或縮小視窗時會暫停（使用 `visibilitychange`）。離開頁面時用 `sendBeacon` 送出，換頁也不會遺失 |

記錄的主要操作（`forum/tracking.py`）：

| 類別 | 事件代碼 |
|---|---|
| 搜尋與篩選 | `search_global` 頂欄搜尋、`search_hero` 首頁搜尋、`hot_keyword` 熱門關鍵字、`search_filter` 搜尋頁篩選、`category_filter` 分類篩選、`board_filter` 找看板／排序、`board_tab` 最新／熱門切換、`board_search` 板內搜尋／前綴篩選、`filter_clear`／`search_clear` 清除篩選 |
| 瀏覽 | `board_open` 進入看板、`post_open` 點開文章、`paginate` 翻頁、`nav_click` 側邊導覽、`link_click` 其他連結 |
| 會員互動 | `favorite_toggle` 收藏、`comment_submit` 推文、`comment_fab` 推文按鈕、`post_new_click` 發文按鈕、`post_submit` 送出文章、`copy_link` 複製連結、`auth_prompt` 登入／註冊入口、`login_submit`、`signup_submit`、`logout` |
| 回饋 | `feedback_open` 打開意見表單、`feedback_vote` 按讚／倒讚、`feedback_submit` 送出意見 |

> 隱私：只記錄搜尋關鍵字和篩選條件這類欄位。不記錄密碼、推文內容和文章內文，推文和文章只記字數。訪客用隨機產生的 ID 區分，不需要登入。

### Week 11：事件上傳 API 與 Neon 資料表

| API | 用途 |
|---|---|
| `POST /api/track/` | 批次上傳頁面瀏覽、停留時間和操作事件。採同源檢查，別的網站送來的請求會被擋掉 |
| `POST /api/reaction/` | 按讚／倒讚，有 CSRF 保護 |
| `POST /api/feedback/` | 意見表單，有 CSRF 保護 |

新增的 Neon 資料表：`forum_pageview`（頁面瀏覽與前景停留毫秒數）、`forum_userevent`（操作事件）、`forum_reaction`（讚／倒讚）、`forum_feedback`（文字回饋）。部署時 `build.sh` 會自動 migrate 建好這些表。

### 如何確認資料可以讀回（報告可截圖）

1. 用對外網址操作網站：搜尋、篩選、點文章、按讚、填意見。
2. 用管理員登入後，打開 **`/stats/`（行為紀錄統計）**，可以看到：
   - 各頁面操作次數
   - 各功能使用次數
   - 各頁面平均停留時間，含中位數
   - 回饋統計
   - 最新的點擊和停留紀錄
3. 也可以到 `/admin/` 的「操作事件」「頁面瀏覽／停留」「按讚／倒讚」「意見回饋」查看。
4. 還可以到 Neon 的 **Tables** 頁面直接看 `forum_userevent`、`forum_pageview` 等表，或在 SQL Editor 執行：
   ```sql
   SELECT page_type, COUNT(*) AS views, ROUND(AVG(dwell_ms) / 1000.0, 1) AS avg_seconds
   FROM forum_pageview WHERE dwell_ms > 0 GROUP BY page_type ORDER BY views DESC;
   ```
5. `/stats/` 頁面上有 CSV 匯出按鈕（操作事件、頁面瀏覽、讚／倒讚、文字回饋），可以用 Excel 開啟，Week 13 做統計圖表時使用。

---

## 作業三：本機圖片上傳、編輯文章與顯示偏好功能

### 1. 本機圖片上傳（JPG／PNG）

在「發表文章」、「編輯文章」與「推文介面」支援從本機選擇圖片檔案上傳，讓使用者不用先找外部圖床也能直接附圖分享。

| 項目 | 說明 |
|---|---|
| 支援介面 | 發表文章（`/post/new/`）、編輯文章（`/post/<id>/edit/`）與文章推文區（`/post/<id>/`） |
| 支援格式與大小 | 目前僅支援 `.jpg`、`.jpeg`、`.png`，單張上限 **5 MB**（後端會同時檢查副檔名與檔案標頭 magic bytes，避免非圖片檔偽裝） |
| 發文／編輯附圖 | 整合單一圓角輸入框「封面圖片（網址或本機上傳）」，可貼上圖片網址，或按右側「選擇檔案」／拖曳圖片上傳（`Post.image`），選檔後顯示檔名與大小並可一鍵「清除」；看板／搜尋列表縮圖會優先顯示上傳圖片 |
| 推文附圖 | 推文區新增「📷 附圖」按鈕並顯示已選檔名（`Comment.image`），可文字＋圖片一起送出，或僅送出圖片（但文字與圖片不可同時為空） |
| 媒體檔案路徑 | 圖片儲存於 `MEDIA_ROOT`（`media/posts/YYYY/MM/`、`media/comments/YYYY/MM/`），透過 `/media/` 路由提供存取 |

> 注意：若部署於 Render Free 方案，本機檔案系統在重新部署或休眠喚醒後可能會重置；本機開發與短期 Demo 可直接使用。

### 2. 作者編輯文章（`/post/<id>/edit/`）

| 項目 | 說明 |
|---|---|
| 入口位置 | 文章內文頁（`/post/<id>/`）操作列，僅文章作者登入時顯示「✏️ 編輯文章」按鈕 |
| 可修改欄位 | 標題（`title`）、內文（`content`）、封面圖片（`image` 本機上傳／清除，或 `image_url` 外部網址） |
| 權限保護 | 需登入且必須為文章作者本人（`post.author == request.user`），未登入會導向登入頁，非作者存取回傳 `403 Forbidden` |
| 行為紀錄 | 新增 `post_edit` 頁面類型與 `post_edit_click`、`post_edit_submit` 事件追蹤 |

### 3. 深淺模式切換與字級調整

| 項目 | 說明 |
|---|---|
| 入口位置 | 全站頂欄右側（`base.html`），提供字級切換組（`A-` 小／`A` 標準／`A+` 大）與深淺模式按鈕（`🌙`／`☀️`） |
| 偏好記憶 | 透過 `localStorage`（`ptt_theme`、`ptt_font_size`）跨頁記住設定；未手動設定深淺模式時會自動依系統 `prefers-color-scheme` 套用，並在頁面載入前預先套用避免閃爍 |
| 行為紀錄 | 新增 `theme_toggle`、`font_size_change` 事件追蹤 |

---

## 二、部署步驟（約 30 分鐘）

### Step 1：建立 Neon 資料庫

1. 到 https://neon.tech 用 GitHub 或 Google 帳號註冊。
2. 按 **Create project**：
   - Project name：`ptt-redesign`
   - Region：選 **AWS Asia Pacific (Singapore)**，離台灣最近。
3. 建好之後按 **Connect**，複製 **Connection string**。它長這樣：
   ```
   postgresql://neondb_owner:xxxxxxxx@ep-xxxx-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
   ```
   先把它存在記事本，Step 3 會用到。**不要貼到 GitHub 或報告上。**

### Step 2：把程式碼放上 GitHub

**方法 A：用網頁上傳（最簡單）**

1. 到 GitHub 按 **New repository**。名稱可以取 `ptt-redesign`，選 **Public**，再按 Create。
2. 在新 repo 頁面點 **uploading an existing file**。
3. 把解壓縮後的 `ptt_redesign` 資料夾**裡面的所有檔案和資料夾**拖進去。注意是拖裡面的東西，不是拖整個外層資料夾。
4. 按 **Commit changes**。
5. 確認 repo 首頁直接看得到 `manage.py`、`build.sh`、`requirements.txt`。

**方法 B：用 git 指令**

```bash
cd ptt_redesign
git init
git add .
git commit -m "PTT Redesign 期中專題"
git branch -M main
git remote add origin https://github.com/你的帳號/ptt-redesign.git
git push -u origin main
```

### Step 3：部署到 Render

1. 到 https://render.com 用 GitHub 帳號登入。
2. 按 **New ＋ → Web Service**，選剛剛的 `ptt-redesign` repo。
3. 依下表填寫：

   | 欄位 | 填入 |
   |---|---|
   | Name | `ptt-redesign-g14`（會變成網址的一部分） |
   | Region | Singapore |
   | Branch | `main` |
   | Language／Runtime | **Python 3** |
   | Build Command | `bash build.sh` |
   | Start Command | `gunicorn config.wsgi:application` |
   | Instance Type | **Free** |

4. 往下找到 **Environment Variables**，加入以下 5 個變數：

   | Key | Value |
   |---|---|
   | `DATABASE_URL` | Step 1 複製的 Neon 連線字串 |
   | `SECRET_KEY` | 隨便打一串 50 字以上的英數亂碼 |
   | `DEBUG` | `False` |
   | `DJANGO_SUPERUSER_USERNAME` | `admin` |
   | `DJANGO_SUPERUSER_PASSWORD` | 自訂後台密碼，例如 `Ptt14Admin!2026` |

5. 按 **Deploy Web Service**，等 3～5 分鐘。Log 出現 `完成：7 分類、15 看板、34 文章…` 和 `Your service is live` 就是成功了。
6. 網址會是 `https://ptt-redesign-g14.onrender.com`，後台在網址後面加 `/admin/`。

> `build.sh` 每次部署都會自動執行 migrate（建立資料表）和 seed_data（匯入示範資料與帳號），**不需要用 Shell**。示範資料只會在第一次匯入，之後重新部署不會重複建立。

### Step 4：確認 Neon 有資料

回到 Neon，點左邊的 **Tables**。看得到 `forum_post`、`forum_board`、`auth_user` 等資料表而且裡面有資料，就代表前台和後台用的是同一個 Neon 資料庫。報告可以截這個畫面。

### 後續更新程式碼如何重新部署

每次修改程式碼（例如新增作業三的圖片上傳功能）後，只需要把更新推上 GitHub 並讓 Render 重新建置即可，**不需要重新建立 Neon 或環境變數**：

1. **將更新後的程式碼上傳到 GitHub**
   - **用 git 指令（建議）**：確認目前在專案內層資料夾（看得到 `manage.py` 的那一層），執行：
     ```bash
     git status
     git add .
     git commit -m "新增作業三：本機 JPG/PNG 圖片上傳"
     git push origin main
     ```
   - **用 GitHub 網頁上傳**：進入原本的 GitHub repo，點 **Add file → Upload files**，把有修改或新增的檔案／資料夾（包含 `forum/migrations/0003_post_comment_image.py`）拖進去後按 **Commit changes**。
2. **觸發 Render 重新部署**
   - Render 預設會在 `main` 分支收到新 commit 時**自動部署（Auto-Deploy）**。
   - 如果沒有自動開始，請登入 Render → 點進你的 Web Service → 右上角按 **Manual Deploy → Deploy latest commit**。
3. **等待建置並確認結果**
   - `build.sh` 會自動執行 `pip install -r requirements.txt`、`collectstatic` 與 `python manage.py migrate`（新欄位與 migration 會自動套用到 Neon，既有資料與示範資料不會被覆蓋）。
   - 等 Deploy Log 出現 `Your service is live` 後，打開網站測試「發表文章」與「推文附圖」功能即可。

---

## 三、測試帳號（寫進報告給老師）

| 用途 | 網址 | 帳號 | 密碼 |
|---|---|---|---|
| 前台會員 | `https://你的網址.onrender.com/accounts/login/` | `testuser` | `Test1234!` |
| Django 後台 | `https://你的網址.onrender.com/admin/` | `admin` | 你在 Render 設的 `DJANGO_SUPERUSER_PASSWORD` |

---

## 四、常見問題

| 狀況 | 解法 |
|---|---|
| 網頁第一次打開要等 30～60 秒 | Render 免費方案閒置 15 分鐘會休眠，屬於正常現象。**Demo 和繳交前先自己開一次網站**把它叫醒 |
| `DisallowedHost` | 到 Render 的 Environment 新增 `ALLOWED_HOSTS`，值填你的網域 |
| `CSRF verification failed` | 確認網址是 `https://…onrender.com`。如果用自訂網域，請加進 `ALLOWED_HOSTS` |
| Build 失敗，訊息有 `could not connect` | 檢查 `DATABASE_URL` 有沒有完整貼上、結尾是否有 `?sslmode=require` |
| 後台登不進去 | 確認環境變數名稱拼字正確。改完之後到 **Manual Deploy → Deploy latest commit** 重新部署 |
| 想把示範資料清空重建 | 把 Build Command 暫時改成 `bash build.sh && python manage.py seed_data --reset`，部署一次之後再改回來 |

---

## 五、本機執行（選用）

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py createsuperuser
python manage.py runserver
```

打開 http://127.0.0.1:8000 就能看到網站。沒有設定 `DATABASE_URL` 時，會自動改用本機的 SQLite。

---

## 六、專案結構

```
ptt_redesign/
├─ config/settings.py      設定（Neon、Render、靜態檔與媒體上傳路徑）
├─ config/urls.py          路由設定（含 /media/ 上傳圖片存取）
├─ forum/
│  ├─ models.py            資料表（含作業三 Post／Comment 本機圖片欄位與格式驗證）
│  ├─ forms.py             表單與上傳驗證（PostForm、CommentForm）
│  ├─ views.py             各頁面邏輯（搜尋篩選、登入前後差異、圖片上傳）
│  ├─ tracking.py          行為紀錄：頁面分類、事件白名單
│  ├─ api.py               事件上傳、讚／倒讚、意見表單 API
│  ├─ stats.py             /stats/ 統計頁與 CSV 匯出
│  ├─ tests.py             API、統計頁與圖片上傳測試
│  ├─ admin.py             Django 後台設定
│  ├─ templatetags/        圖片／YouTube 自動嵌入、關鍵字標示
│  └─ management/commands/seed_data.py   示範資料
├─ templates/              HTML 頁面
├─ static/css/style.css    樣式（RWD）
├─ static/js/main.js       互動（收藏不換頁、手機選單、密碼顯示、讚／倒讚、意見表單、推文附圖檔名提示）
├─ static/js/track.js      行為紀錄（頁面瀏覽、前景停留時間、主要操作）
├─ media/                  本機上傳圖片儲存目錄（已加入 .gitignore）
├─ build.sh                Render 建置指令
└─ requirements.txt
```
