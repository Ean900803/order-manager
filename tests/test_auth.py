"""登入、離職停權、角色權限。[SD 2.1] [SD 3.2.6] [SD 3.2.7] [SD 3.2.12]"""

import pytest
from conftest import PASSWORD
from fastapi.testclient import TestClient

from app.main import app
from app.models import SystemUser

PRIVILEGED_PAGES = [
    "/stock-entries",
    "/stock-entries/new",
    "/products",
    "/products/new",
    "/categories",
    "/categories/new",
    "/units",
    "/units/new",
    "/customers",
    "/customers/new",
]


def find_user(session, username: str) -> SystemUser:
    session.expire_all()
    return session.query(SystemUser).filter_by(username=username).one()


def test_login_and_logout(login):
    client = login("employee")
    page = client.get("/orders")
    assert page.status_code == 200
    assert "測試一般員工" in page.text

    cookie = client.cookies["session"]
    assert client.post("/logout").headers["location"] == "/login"
    # 登出後，即使有人留著舊 cookie 也不能再使用
    client.cookies.set("session", cookie)
    assert client.get("/orders").headers["location"] == "/login"


@pytest.mark.parametrize("username, password", [("employee", "wrong"), ("nobody", PASSWORD)])
def test_login_failure_shows_message(session, username, password):
    response = TestClient(app).post("/login", data={"username": username, "password": password})
    assert response.status_code == 401
    assert "登入失敗" in response.text


def test_password_is_hashed(session):
    user = find_user(session, "administrator")
    assert PASSWORD not in user._password_hash
    assert user.login(PASSWORD)
    assert not user.login("wrong")


@pytest.mark.parametrize("url", ["/", "/orders", "/inventory", "/products", "/employees"])
def test_every_page_requires_login(session, url):
    response = TestClient(app).get(url)
    assert response.url.path == "/login"


def test_resign_ends_session_and_reinstate_allows_login(session, login):
    admin = login("administrator")
    employee = login("employee")
    eid = find_user(session, "employee").eid
    credentials = {"username": "employee", "password": PASSWORD}
    old_cookie = employee.cookies["session"]

    # 離職：既有登入立即失效，也不能再登入
    assert admin.post(f"/employees/{eid}/employment-status/inactive").status_code == 303
    assert employee.get("/orders").headers["location"] == "/login"
    assert employee.post("/login", data=credentials).status_code == 401

    # 復職：可重新登入，但離職前的 cookie 不會復活
    admin.post(f"/employees/{eid}/employment-status/active")
    assert employee.post("/login", data=credentials).status_code == 303
    employee.cookies.clear()
    employee.cookies.set("session", old_cookie)
    assert employee.get("/orders").headers["location"] == "/login"


def test_administrator_cannot_resign_self(session, login):
    eid = find_user(session, "administrator").eid
    client = login("administrator")
    client.post(f"/employees/{eid}/employment-status/inactive")
    assert "不能變更自己的任職狀態" in client.get("/employees").text


def test_create_employee(session, login):
    admin = login("administrator")
    form = {
        "username": "newbie",
        "password": PASSWORD,
        "name": "新人",
        "phone": "0912345678",
        "address": "",
        "role": "sales",
    }
    assert admin.post("/employees/new", data=form).status_code == 303
    assert find_user(session, "newbie").role == "sales"
    assert login("newbie").get("/products").status_code == 200

    duplicated = admin.post("/employees/new", data=form)
    assert duplicated.status_code == 422
    assert "此帳號已存在" in duplicated.text

    incomplete = admin.post("/employees/new", data={**form, "username": "", "role": "boss"})
    assert "請填寫帳號" in incomplete.text
    assert "請選擇職位" in incomplete.text


@pytest.mark.parametrize("role", ["employee", "sales", "supervisor", "administrator"])
def test_role_permissions(login, role):
    """[SD 2.1 使用案例圖] 後端逐頁檢查權限，不只隱藏選單。"""
    client = login(role)
    for url in ["/orders", "/orders/new", "/inventory"]:
        assert client.get(url).status_code == 200

    privileged_status = 403 if role == "employee" else 200
    for url in PRIVILEGED_PAGES:
        assert client.get(url).status_code == privileged_status, url

    administrator_status = 200 if role == "administrator" else 403
    for url in ["/employees", "/employees/new"]:
        assert client.get(url).status_code == administrator_status


@pytest.mark.parametrize(
    "url",
    [
        "/orders/1/status",
        "/orders/1/edit",
        "/orders/1/delete",
        "/stock-entries/new",
        "/products/new",
        "/categories/quick",
        "/units/quick",
        "/customers/new",
        "/employees/new",
        "/employees/1/employment-status/inactive",
    ],
)
def test_employee_cannot_post_to_privileged_routes(login, url):
    assert login("employee").post(url, data={}).status_code == 403


def test_cross_site_post_is_rejected(login):
    client = login("sales")
    form = {"name": "惡意"}
    other_site = client.post("/categories/new", data=form, headers={"origin": "https://evil.test"})
    assert other_site.status_code == 403
    same_site = client.post("/categories/new", data=form, headers={"origin": "http://testserver"})
    assert same_site.status_code == 303
    assert "samesite=lax" in same_site.headers["set-cookie"].lower()


def test_malformed_url_shows_error_page(login):
    client = login("employee")
    assert client.get("/orders/99999").status_code == 404
    for url in ["/orders/abc", "/orders/99999999999999999999", "/orders?page=0"]:
        response = client.get(url)
        assert response.status_code == 422
        assert "格式不正確" in response.text
