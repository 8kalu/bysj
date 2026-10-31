# vendor 版本锚点

> 本项目采用**三仓库**结构：后端、前端各保留上游 git 历史，本项目自己的资产单独成库。
> 恢复时按本文件记录的 commit 检出即可还原到同一状态。
>
> 最近更新：2026-10-31

## 仓库一览

| 仓库 | 路径 | 分支 | 当前 commit | 说明 |
|---|---|---|---|---|
| 后端（含 ERP 模块） | `vendor/RuoYi-Vue-Plus` | `6.X` | `7c847b84c6` | 上游 RuoYi 6.X + 我们的 ruoyi-erp 模块与裁剪 |
| 前端 | `vendor/plus-ui` | `6.X-Vue` | `892106ee0d` | 上游 6.X-Vue + 全部 ERP 页面 |
| 项目资产 | `erp-ai/`（本仓库） | master | 见 `git log` | 文档、SQL、助理、部署脚本、验收脚本 |

## 为什么不是一个仓库

`vendor` 下有两个**上游仓库**（各带完整历史），把它们并入一个库会：
- 丢失上游历史，无法再对照官方代码
- 把 `node_modules` / `target` 等产物拖进来（合计 600MB+）

因此采用：**vendor 各自提交 + 主库存自己的资产 + 本文件做版本锚点**。

## 提交与恢复

一键提交三处：`powershell -ExecutionPolicy Bypass -File scripts\commit-all.ps1 "M2-03 T5 入库红冲"`

恢复到某个状态：

`ash
# 后端
cd vendor/RuoYi-Vue-Plus && git checkout 7c847b84c6
# 前端
cd vendor/plus-ui && git checkout 892106ee0d
# 项目资产
git checkout <commit>
`

## 变更记录

| 日期 | 后端 | 前端 | 说明 |
|---|---|---|---|
| 2026-10-31 | `7c847b84c6` | `892106ee0d` | baseline：ERP 模块 + 系统裁剪 + 全部页面 |