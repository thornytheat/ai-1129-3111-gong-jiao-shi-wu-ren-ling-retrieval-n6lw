> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 公交失物认领检索

公交失物招领专员通过失物登记单核对候选。线路站序与时间近邻、可公开匹配特征、认领状态。

## 开始验证

```sh
docker compose up -d --build
docker compose exec -T app pytest -q
docker compose exec -T app python -m transitclaim.cli search primary
```

本地端口为 `18210`。查询接口为 `POST /api/v1/search`，接口清单位于 `/docs`。工作台从 `/` 打开。

```sh
docker compose exec -T app python -m transitclaim.cli cases
docker compose exec -T app python -m transitclaim.cli search exception
docker compose exec -T app python -m transitclaim.cli evaluate --cutoff 5
```

## 输入和复核

- 使用 `GET /api/v1/cases` 获取完整查询样例。将 `request` 对象发送到搜索接口，可修改业务条件进行复盘。
- 若需使用新台账，将文件挂载到容器并执行 `python -m transitclaim.cli inspect 请求.json --ledger 台账.json`。
- `results` 是放行且位于截位内的候选。`alternatives` 保留同一排序中的截位外项。`rejections` 带裁决理由和证据。
- [字段及计算](docs/SPEC.md) · [模块与边界测试](docs/DEPTH.md)

| 业务模块 | 查询入口 |
|---|---|
| `claim_intake` | `/api/v1/claim_intake` |
| `found_item_register` | `/api/v1/found_item_register` |
| `route_proximity` | `/api/v1/route_proximity` |
| `custody_check` | `/api/v1/custody_check` |
| `claim_confidence` | `/api/v1/claim_confidence` |
| `handover_journal` | `/api/v1/handover_journal` |
| `index_serving` | `/api/v1/index_serving` |
