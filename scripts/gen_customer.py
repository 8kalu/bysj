# -*- coding: utf-8 -*-
"""为 md_customer 生成 CRUD（后端 + 前端 + 菜单 SQL）并落盘。"""
from __future__ import annotations

import json
import pathlib
import shutil
import urllib.parse
import urllib.request
import zipfile

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
TABLE = "md_customer"
ERP_PARENT_MENU = 1900000000000000001

ROOT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai")
GEN = ROOT / ".cache" / "gen-customer"
BACKEND = ROOT / "vendor" / "RuoYi-Vue-Plus" / "ruoyi-modules" / "ruoyi-erp"
FRONTEND = ROOT / "vendor" / "plus-ui"

TOKEN = ""


def login() -> str:
    body = json.dumps({
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    }).encode()
    req = urllib.request.Request(BASE + "/auth/login", data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("clientid", CLIENT_ID)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())["data"]["access_token"]


def call(method: str, path: str, body: dict | None = None, form: dict | None = None):
    data = None
    headers = {"Authorization": "Bearer " + TOKEN, "clientid": CLIENT_ID}
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def main() -> None:
    global TOKEN
    TOKEN = login()

    r = call("POST", "/tool/gen/importTable", form={"tables": TABLE})
    print("导入:", r.get("code"), r.get("msg"))

    rows = call("GET", "/tool/gen/list?pageNum=1&pageSize=50")["data"]["rows"]
    row = next((x for x in rows if x["tableName"] == TABLE), None)
    if not row:
        raise SystemExit(f"未找到 {TABLE}")
    tid = row["tableId"]

    detail = call("GET", f"/tool/gen/{tid}")["data"]
    info, columns = detail["info"], detail.get("rows", [])
    for col in columns:
        if col["columnName"] in ("status", "del_flag"):
            col["javaType"] = "String"
            col["htmlType"] = "radio"
        if col["columnName"] in ("create_dept", "create_by", "create_time", "update_by", "update_time"):
            col["isQuery"], col["isList"] = "0", "0"

    info.update({
        "columns": columns,
        "packageName": "org.dromara.erp",
        "moduleName": "erp",
        "dataName": "master",
        "frontendType": "vue",
        "functionAuthor": "zhanghan",
        "functionName": "客户主数据",
        "parentMenuId": ERP_PARENT_MENU,
        "tplCategory": "crud",
        "enableExport": True,
    })
    r = call("PUT", "/tool/gen", info)
    print("配置:", r.get("code"), r.get("msg"))

    GEN.mkdir(parents=True, exist_ok=True)
    zip_path = GEN / "customer.zip"
    req = urllib.request.Request(
        BASE + f"/tool/gen/batchGenCode?tableIdStr={tid}",
        headers={"Authorization": "Bearer " + TOKEN, "clientid": CLIENT_ID},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        zip_path.write_bytes(r.read())
    print("下载:", zip_path.stat().st_size // 1024, "KB")

    out = GEN / "out"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    zipfile.ZipFile(zip_path).extractall(out)

    def copy_tree(src: pathlib.Path, dst: pathlib.Path) -> int:
        n = 0
        for f in src.rglob("*"):
            if not f.is_file():
                continue
            target = dst / f.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            n += 1
        return n

    n1 = copy_tree(out / "main" / "java", BACKEND / "src" / "main" / "java")
    n2 = copy_tree(out / "main" / "resources" / "mapper" / "erp",
                   BACKEND / "src" / "main" / "resources" / "mapper" / "erp")
    n3 = copy_tree(out / "vue" / "api" / "erp", FRONTEND / "src" / "api" / "erp")
    n4 = copy_tree(out / "vue" / "views" / "erp", FRONTEND / "src" / "views" / "erp")
    print(f"落盘: java {n1} / xml {n2} / api {n3} / vue {n4}")

    sql = next(out.glob("*Menu.sql"))
    text = sql.read_text(encoding="utf-8").replace("1761400000000000003", str(ERP_PARENT_MENU))
    target = ROOT / "data" / "sql" / "erp_customer_menu.sql"
    target.write_text("USE `ry-erp`;\n\n" + text, encoding="utf-8")
    print("菜单 SQL:", target)


if __name__ == "__main__":
    main()
