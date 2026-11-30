# 官方 update29 选择性移植（2026-11-26）

## 范围

来源为 `D:\天使之恋OL\update29.pak`：

- 83,100,470 bytes，2,187 项
- SHA-256 `0d952e0b5794d8f62caa224068d28792f4b5c2ad4171dc73a05441929ddccb9e`

本次只移植资源和服务端静态数据，**没有安装官方新 `angel.dat`**。当前客户端
继续使用本地 8.6.5.7 可执行文件，避免破坏 `autocombat_end.py` 和富文本补丁
依赖的 Lua/二进制地址。

## 已安装

- `D:\天使之恋Online\update29.pak`
  - 87,173,676 bytes，2,187 项
  - SHA-256 `6cef23ef9fa61d7eeaf77cd5fe237fd1c3906deaebe413b9f7f85b7a321d26b0`
  - 以新官方包为基础，保留本地道具出售补丁、`89992` 晋升勋章、Angel Pass
    第 4 季延长期和本地新闻地址 `127.0.0.1:8280`。
- `D:\天使之恋Online\update29.pak.bak`
  - 新官方原包，SHA-256 与来源一致。
- `extracted_paks/update29/`
  - 重新解包 2,187 项；兑换、在线奖励、Angel Pass、家具、字符串和新增
    `shape` 资源均已刷新。
- `corpus/content.db`
  - `item9`：新增 625 行，覆盖 843 个“本次新 ID、库中已有旧行”的冲突行。
  - `magic`：新增 57 行，无同 ID 冲突。
  - `drop_table`：新增 296 行，覆盖 140 个本次新 ID 的旧行。
  - `quick_check=ok`。

迁移工具为 `tools/migrar_update29_oficial.py`。无参数运行只生成并验证工作包；
`--aplicar` 才备份并写入正式客户端和数据库。

## 经济与旧数据策略

- `item.xml`～`item9.xml` 只插入缺失 ID；旧官方已经存在的 ID 不批量覆盖。
  例如 `80541` 的 `價格` 仍为 `9935`，没有跟随官方改成 `9935000`。
- 本次官方新增、但数据库里已有同 ID 的 `item9` 行必须覆盖，否则客户端显示
  新名称、服务端却读旧属性。`82270` 已从旧 Halloween 福袋行改为
  `血影万圣福袋`。
- `drop_table` 的本次新增 ID 同样覆盖旧行；旧 ID 不批量改写。
- 官方对旧 `item1`～`item8` 的少量价格/字段变化、5 个旧法术小调整和 3 个旧
  掉落数量变化没有套用，保留本地原有经济与行为。

## 已验证

- `python -I tools\pak_tool.py verify D:\天使之恋Online\update29.pak`：
  `2187 entradas OK`。
- 对 1,358 个本次新增 `item9` ID、5 个新 `magic` ID 和 400 个新
  `drop_table` ID 逐字段比对客户端 XML，缺失为 0、字段差异为 0、
  `_pak=update29` 异常为 0。
- 兑换组 `719` 有 3 条配方 `35108`～`35110`，奖励为 `87667`、`87668`、
  `84118`；服务端 `action 73` 能打开该组。
- `onlinegift.xml` 第 8 档为在线 80 分钟，奖励 `87662 x2`、`87661 x2`；
  `bonos.filas_online()` 已读取。
- `battlepass.xml` 第 4 季有效期为 `2601010000`～`2912312359`；
  `pase` 可解析 35 级奖励和 45 个任务。
- 新法术 `23603`～`23607` 已进入 `magic.xml` 和战斗法术读取表。

## 已知限制

- 新物品 `83750` 类别为 `經驗球`，原型名为“测试-”，目前没有发现活动入口；
  服务端只自动识别 `經驗卷`，暂未接入该测试类别。
- 兑换组 `719` 的配方带 `限量類型=月`、`動態參數2=1`。通用兑换路径能够
  扣材料并发奖励，但目前没有强制月限；这是现有通用兑换路径的限制，不是
  本次资源移植失败。
- 官方新 `angel.dat`/8.6.5.8 二进制没有移植。
- 客户端必须重启后才会加载新包；服务端也需重启以清除旧 XML 缓存。

## 回滚

成功备份位于：

`work/backup/update29_oficial_20261126_235300/`

其中包含原客户端 `update29.pak`、`update29.pak.bak`、`angel.dat`、
`reg.ini`、`midage.ini`、旧 `extracted_paks/update29/`、旧
`corpus/content.db`、`client_tables.json` 和 `RESTAURAR.txt`。
回滚前先关闭客户端和服务端，再按 `RESTAURAR.txt` 复制。
