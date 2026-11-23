# 领地资源（Territory Areas I–IV）material 修复移植（2026-11-23）

上游 `SoulOfKarma/Angels-Online-Preservation` 的新提交 **06eda17**
（`fix(territorios): agrega nombre_visible y material a los recursos de
Territory Areas I-IV`）是纯数据修复，已原样移植到本地分支
`feature/zh-cn-preservation`。

## 修了什么

- `server/plantillas/territory_area_1..4.json`：每个可采集资源补上
  **`material`**（`material.xml` 的编号）并把 `nombre_visible` 改成材料表中
  的真实名称（带 (L)/(M) 档位，如 `Obsidian` → `Iron (L)`、
  `Wisteria` → `Poplar(M)`）。
- 影响：`app._veta_de()` 优先用资源自带的 `material`；以前没有该字段时会退回
  `materiales.json` 的 `vetas` 映射，部分矿点因此给出错误材料。修复后
  Territory Areas 地图 50/100/117/377 的采集产出按官方资源表走。

## 客户端差异核对（CN 8.6.5.7）

上游用的 `material` 编号在本地 CN 客户端里**同名同号**，不需要重映射：

| id | 名称 | id | 名称 |
|---|---|---|---|
| 283 | Iron (L) | 41 | Viburnum(M) |
| 284 | Obsidian (L) | 44 | Melaleuca(M) |
| 286 | Bauxite (L) | 32 | Poplar(M) |
| 285 | Steel(L) | 71 | Bright Bush(M) |
| 287 | BlackSilver(L) | 74 | Leafy Bush(M) |

（取自本仓库 `server/plantillas/materiales.json`，该文件由 CN 客户端
`update29` 的 material 表生成。）

## 数据体检

- 4 张图共 **153** 个资源：150 个带 `material`，全部能在 `materiales.json`
  中找到；其余 3 个是装饰物 `sprite 60300`（上游同样留空）。
- 7 个 `nombre_visible` 比材料名短，是**16 字节名牌字段**的截断
  （`Flat-bellied Fish` → `Flat-bellied Fis` 等），属预期，`objeto_nombrado()`
  也按 `limite=16` 编码。
- 新增回归 `tools/test_territorios_material.py`：
  - 每个可采集资源都有合法 `material`，且 `app._veta_de(stage, eid)` 返回同一 id；
  - `nombre_visible` 是材料名的前缀（含截断），长度 ≤16。

## 测试

- `tools/test_territorios_material.py`：2 passed。
- 常规套件（tw_exchanges / recent_mall / lyceum / item_mall / spawn_63 /
  tres_npcs）：全部通过。
- **无关的既有失败**：`test_holy_walk_reentry_allies.py` 依赖客户端 112 图
  `.mpc`（`mapa_del_cliente.mapa(112)` 返回 None）——把领地改动临时还原后
  同样失败，属环境问题，与本次无关。

## 未合并上游 main

上游另外两条是 `5cf93c8 fix(banco)`（dyboy1995 的 PR，本地已有等价实现
`00d10c1`）和合并提交 `b17d1cf`，没有新内容需要移植，所以本次**不做 merge**，
只移植领地数据。
