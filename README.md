# 訂單庫存管理系統

小型批貨商使用的訂單與庫存管理網站，依《SD-訂單庫存管理系統》規格書實作。
技術：Python 3.12、FastAPI、SQLAlchemy 2、Jinja2、Bootstrap 5，資料庫預設 SQLite。

## 本機啟動

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

echo "SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" > .env
python -m app.seed          # 建立資料表與展示資料；加 --reset 會清空重建
uvicorn app.main:app --reload
```

開啟 <http://localhost:8000>。其他設定見 `.env.example`。使用 Docker 時改為：

```bash
echo "SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" > .env
docker compose up -d --build
docker compose exec web python -m app.seed
```

### 測試帳號（僅供本機展示，請勿用於正式環境）

| 職位 | 帳號 | 密碼 | 可使用功能 |
|---|---|---|---|
| 一般員工 | `employee` | `employee12345` | 建立訂單、查詢訂單、查詢庫存 |
| 業務 | `sales` | `sales12345` | 以上，加上變更訂單狀態、修改訂單、進貨、商品、分類、單位、客戶 |
| 主管 | `supervisor` | `supervisor12345` | 同業務 |
| 管理員 | `admin` | `admin12345` | 以上，加上新增員工、離職／復職 |

### 檢查與測試

```bash
ruff check . && ruff format --check . && pytest
```

## 程式結構

每個資料夾對應類別圖的一個領域，內部檔名固定，並對應規格書循序圖的 BCE 分層：

| 檔案 | 規格書角色 | 內容 |
|---|---|---|
| `models.py` | `<<entity>>` | 屬性、關聯與業務計算，不碰資料庫交易 |
| `controller.py` | XX控制器 | 驗證、流程、儲存（commit） |
| `views.py` + `templates/<領域>/` | XX畫面 | 接收操作、權限檢查、顯示結果 |

類別圖的 camelCase 名稱在 Python 改為 snake_case，例如 `calculateTotal()` → `calculate_total()`。

完成訂單與進貨會跨到 `inventory/`。它只負責改數量，由訂單或進貨控制器統一 commit，
所以訂單狀態與庫存一定同時成功或同時復原。

## 規格書與程式碼對照

### 類別圖 3.1.1、3.1.2

| 規格書 | 程式碼 |
|---|---|
| 系統使用者、職位、任職狀態 | `app/system_user/models.py`、`enums.py` |
| 顧客 | `app/customer/models.py` |
| 分類 | `app/category/models.py` |
| 單位 | `app/unit/models.py` |
| 商品 | `app/product/models.py` |
| 庫存 | `app/inventory/models.py` |
| 進貨 | `app/stock_entry/models.py` |
| 訂單、訂單明細、訂單狀態 | `app/order/models.py`、`enums.py` |

### 使用案例 2.1、活動圖 2.3、循序圖 3.2

活動圖與循序圖的小節編號相同，例如「建立訂單」是 2.3.1 與 3.2.1。

| 小節 | 功能 | 控制器方法 | 實體方法 | 畫面網址 |
|---|---|---|---|---|
| .1 | 建立訂單 | `OrderController.create` | `Order.create_order`、`OrderDetail.create_order_detail` | `/orders/new` |
| .2 | 完成訂單 | `OrderController.change_status` | `Order.change_order_status`、`Inventory.decrease_stock` | `/orders/{編號}` |
| .3 | 商品入庫 | `StockEntryController.create` | `StockEntry.create_stock_entry`、`Inventory.create_inventory`／`increase_stock` | `/stock-entries/new` |
| .4 | 商品資料 | `ProductController.create` | `Product.create_product` | `/products/new` |
| .5 | 客戶資料 | `CustomerController.create` | `Customer.create_customer` | `/customers/new` |
| .6 | 管理員工任職狀態 | `EmployeeController.update_employment_status` | `SystemUser.update_employment_status` | `/employees` |
| .7 | 登入系統 | `LoginController.login` | `SystemUser.login` | `/login` |
| .8 | 查詢訂單 | `OrderController.search`、`get` | `OrderDetail.calculate_subtotal`、`Order.calculate_total` | `/orders` |
| .9 | 查詢庫存 | `InventoryController.search` | `Product.get_product_info`、`Inventory.get_available_quantity` | `/inventory` |
| .10 | 建立商品分類 | `CategoryController.create` | `Category.create_category` | `/categories/new` |
| .11 | 建立商品單位 | `UnitController.create` | `Unit.create_unit` | `/units/new` |
| .12 | 新增員工帳號 | `EmployeeController.create` | `SystemUser.create_employee` | `/employees/new` |

角色權限（使用案例圖 2.1）在 `app/auth/controller.py` 的 `require_privileged`、
`require_administrator`，由各模組 `views.py` 套用。選單只是配合隱藏，直接輸入網址一樣會被擋下。

## 與規格書不同或補充之處

| 項目 | 規格書 | 實作與原因 |
|---|---|---|
| 進貨人員型別 | `restockedBy: Employee` | 類別圖沒有 Employee，指向 `SystemUser` |
| 新增員工方法 | 只在循序圖 3.2.12 出現 `createEmployee()` | 補在 `SystemUser` |
| 進貨與庫存的數量關係 | 兩端都是 1..* | 一筆進貨只有一個商品，一個商品最多一筆庫存，因此一筆進貨只對應一筆庫存 |
| 訂單與明細 | 一般關聯線 | 明細不能離開訂單單獨存在，以組合關係實作，刪除訂單會一併刪除明細 |
| 庫存不足 | 2.3.2：顯示警示後仍更新成功 | 照規格書，與原專案一致：不阻擋，庫存記為負數，下次進貨先補足缺口 |
| 成交成本來源 | 商品沒有成本欄位 | 取該商品最近一次進貨成本；從未進貨則為 0 |
| 單位換算 | 沒有換算比例 | 一個商品只有一個單位，進貨與庫存都用這個單位；有進貨或訂單後不能換單位 |
| 訂單狀態 | 沒有限制 | 已完成、已取消為最終狀態，避免重複扣庫存；已完成的訂單不能刪除 |
| 修改、刪除訂單的權限 | 沒有說明 | 1.1 寫明一般員工只能新增訂單，因此限業務、主管、管理員 |
| 登入版本欄位 | 沒有 | `SystemUser.session_version`：讓登出與離職能立即使舊登入失效；登出會同時登出其他裝置 |

## 從原 order-manager 調整了什麼

原版（Django + MySQL）保留在 `master` 分支可供對照。

- **沿用**：畫面版型與配色、主鍵命名（eId、oId、pId 等）、輕量分頁、成交價鎖定、
  進貨先進先出扣減、負庫存規則、既有明細只能刪除不能改、分類／單位／商品／進貨展示資料。
- **調整**：加入四種職位與權限、獨立的庫存資料、商品與分類改為停用而非刪除、已完成訂單不可再變更。
- **移除**：多單位換算定價、員工資料編輯與重設密碼、Django 後台。規格書沒有這些功能。

兩版資料表不同，沒有提供舊資料庫的轉換程式。

## 安全性取捨

- 密碼以 scrypt 加鹽雜湊儲存；登入 cookie 以 `SECRET_KEY` 簽章，8 小時到期。
- CSRF 採兩道防護：cookie 設為 `SameSite=Lax`，其他網站送出的 POST 不會帶登入狀態；
  另外檢查 `Origin` 必須與本站相同。沒有在每張表單加 token，換取表單簡潔；
  代價是不支援 `SameSite` 且不送 `Origin` 的老舊瀏覽器沒有這層保護。
- 放在反向代理後面時，代理必須保留原本的 `Host`，否則表單會被當成跨站請求擋下；
  使用 HTTPS 時請設定 `SESSION_HTTPS_ONLY=True`。
- 沒有登入次數限制，若要公開到網際網路請另外加上。
