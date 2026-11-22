# 官方 CN 商城目录抓包与本地复刻（2026-11-22）

本文记录从**仍在运营的官方 CN 服**（雅典娜合并服，`203.107.63.42`，登录
22000 / 文件服 22007）抓取商城实时目录、并在本地服务端复刻的完整过程。
抓包只读不改官方数据；抓包文件含账号名与聊天，按惯例不外发，分析产物已脱敏。

## 抓包方法

`tools/capturar_mall_cn.py`（根目录 `启动CN抓包.bat`）：

1. 客户端选择：优先 `D:\天使之恋OL`（2026-11-22 新下载的官方客户端，
   8.6.5.7，`server.xml` 本就直连官方）；旧安装 `D:\天使之恋Online` 作为
   备选（可用 `--cliente` 指定）。游戏服务器地址只来自 `server.xml`
   （`midage.ini`/`reg.ini` 无地址）。
2. 把官方配置写入 `server.xml`，再交给 `tools/proxy.py --server-xml` 改写为
   `127.0.0.1:22000/22007` 并转发到官方服；redirect（0x0004/0x000C）同步改写，
   世界服会话也过代理。
3. Ctrl+C 后自动恢复 `server.xml`（还原点存 `work/server.xml.local.<客户端名>.bak`），
   并报告 `logs/proxy/` 新增文件数（为 0 = 游戏流量没走代理，通常是游戏先于
   代理启动，或从另一个客户端目录启动——第一次抓包就因此空手而归）。

**踩坑记录：**对 `D:\天使之恋OL` 这类"无 server_bak.xml"的全新客户端，脚本
最初把它的 `server.xml` 同时当作"官方模板"，`copy2` 自己复制自己，Python 3.13
的 `_winapi.CopyFile2` 对同一路径报 WinError 32（共享冲突）。与文件改名、
游戏占用均无关（都用同一路径复现过）。修复：同文件跳过复制；另加游戏进程
预检（`angel.dat`/`midage.exe`/`START.EXE`）与占用重试。

## 会话与触发

用户在官方服进入世界并打开商城（约 1 分钟，只打开、翻页，未购买）。
世界服会话 `logs/proxy/mundo_212414_498628`（s2c 69 KB / c2s 406 B）。

- 客户端请求：`C2S 0x012D`（空体）打开商城；会话里另有 `0x015E`（宠物召唤）
  与 `0x0139`，与商城目录无关，官方对二者无目录应答。
- 官方应答（s2c 帧序实测）：**两个 `S2C 0x005F` → `0x0062` → `0x0061`**：
  - 批次 1：flags=0x01（清表）+ **1052 行**
  - 批次 2：flags=0x04（刷新 UI）+ **182 行**（全部是更高商品 id 的新品，
    含 40 号分类 3 行，价格上限 20000，部分带限时窗口）
  - `0x0062` AG 余额（官方账号为 0）、`0x0061` 赠礼列表（空）
- 目录帧是 **LZO 压缩帧**：proxy 的 `_orden.jsonl` 跳过压缩帧，所以 jsonl 里
  看不到 0x5F；用 `tools/extraer_mall_cn.py` 从 `s2c.bin` + 会话密钥重解，
  LZO（`proto/lzo.py`）一次解压成功。

## 行格式（再次验证）

`FUN_0061f700`（`scratch/rea-results/mall-61f700.json`）就是 0x5F 行解析器，
wire 布局与本地编码器一致：`<9I11siIH`（id + item/flags/sort/category/
quantity/price/special_price/duration 共 8×u32 + end 11 字节 + limit i32 +
gift u32 + gift_quantity u16）= 57 字节，行进 0x39。id ≥ 0x9C41（40001）整行丢弃。

**`end` 字段语义（重要）：**客户端只在 `strlen(row+36)==10` 时拷贝该字符串，
再由 `FUN_00620d30` 校验 10 位数字并格式化为 `20yy/mm/dd hh:mm`。官方服在
"无截止日"的行里留的是**未初始化垃圾字节**（抓包里可见 `98 63 e2 1f` 等），
客户端整段忽略。重建时只保留 `^\d{10}$` 的值，其余清空。

本次抓包的有效窗口只有三个：`2611231930`（2026-11-23 19:30）、
`2611261000`（2026-11-26 10:00）、`2612171000`（2026-12-17 10:00）。

## 数据重建

`tools/actualizar_mall_cn.py`：1234 行（batch=1/2）替换 `item_mall.json`，
清理 end，保留 `initial_angel_gold`/`top_sale`/`purchases_enabled`/
`historical_rows`（1075）。全部 870 个道具在 CN 客户端 item 表有简体名
（0 缺名）；商品 id 1..20650 全部 < 40001 且唯一；两个包 59,971 B + 10,381 B
（单帧 u16 上限内）。**人工可读报告：`work/mall_cn_captura.csv`**（含中文名、
价格、特价、时长、截止窗口）。旧目录备份：
`data/backups/item_mall.pre-captura-cn-20261122_214436.json`。

价格对比：与旧目录（客户端静态 `setting/gb/mall.xml` 编译）共有的 461 个道具
中 233 个价格不同——客户端 XML 只是展示底表，**实价以服务器下发为准**，
这正是抓包的价值。

## 服务端改动（server/item_mall.py）

- `catalogo()` 改为返回**消息列表**：带 `batch` 的行拆成两个 0x005F
  （0x01 + 0x04），与官方一致；1234 行 × 57 B 超过单帧 u16 上限，必须拆。
  旧格式（无 `batch`）仍走单包 0x05。
- `procesar` 0x012D/0x012E 应答顺序对齐官方：目录包 → `0x0062` 余额 →
  `0x0061` 赠礼。
- `disponibles()`：带 `batch` 的目录不做"按本地购买记录重排 Top Sale"——
  官方批次已是服务器实序；旧格式仍走原 `_top_sales` 路径。

**踩坑记录（当晚实测）：`ses.enviar()` 把它的全部参数打包进同一个帧，而帧长
是 u16。**把两个目录包 + 0x0062 + 0x0061 一次 `enviar(*catalogo(), ...)` 发出，
总载荷 70,371 B > 65,535，帧长字段回绕成 4,835，客户端校验失败、打开商城
瞬间掉线（服务端日志 `0x012D` 之后紧跟 `desconectado`，22:04:40）。修复：
**每个 0x005F 单独一帧**（官方正是逐帧发的），余额+仓库合一个小帧；并在
`test_catalog_wire...` 加了"每条消息独立成帧 ≤65535"的回归断言。旧目录
57,480 B 是压线通过所以此前未暴露。

## 测试

- `tools/test_item_mall.py`：目录断言改为抓包口径（1234 行、batch 集合、
  分类含 40、双包 0x01/0x04、锚点行 id=1=角色卡 300 AG、id=52=速行卷轴
  3 AG——官方目录恰好沿用该样例常量）；Top Sale 改为"官方顺序不被购买重排"；
  应答顺序改为 [5F,5F,62,61]。购物/赠礼/仓库/限时交付用例不变，全部通过。
- `tools/test_recent_mall.py`：目录来源断言改为抓包；81972/80489..80495 等
  旧补充商品不再上架（备份可回滚），81972 的开盒行为仍按背包道具保留。
- `pytest tools/test_item_mall.py tools/test_recent_mall.py`：46 通过；
  另有 5 个失败为**遗留问题**（`test_daily_clerk_blue_stall_card_exchange_then_native_use`
  等五个 NPC 兑换用例，换回旧目录同样失败，与本次改动无关）。

## 限制

- 官方账号 AG 为 0，未抓购买/赠礼的实际发货包；本地购买流程沿用此前
  IGG 抓包验证的实现（`0x012B/0x012C` → 仓库 0x0061 + 0x0062）。
- 目录是 2026-11-22 的快照：限时窗口到期后这些行会从本地商城消失
  （`disponibles()` 按 end 过滤），与官方行为一致；要更新需重新抓包
  （重跑 `启动CN抓包.bat` → `extraer_mall_cn.py` → `actualizar_mall_cn.py`）。
- `tools/build_item_mall_cn.py`（客户端 mall.xml 编译路线）保留但不再使用；
  其"道具 < 40001、单包 7+57n 上限"的校验口径已并入本路线。
