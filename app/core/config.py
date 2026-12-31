"""環境設定：沿用原 order-manager 的 .env + python-dotenv 做法。"""

import os

from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    raise RuntimeError("缺少環境變數 SECRET_KEY，請依 README 的「本機啟動」建立 .env。")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./order_manager.db")

# 正式環境走 HTTPS 時設為 True，session cookie 會加上 Secure
SESSION_HTTPS_ONLY = os.getenv("SESSION_HTTPS_ONLY", "False") == "True"
