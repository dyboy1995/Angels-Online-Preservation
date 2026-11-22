# Angels Online 本地化与修复会话完整导出

导出日期：2026-11-22  
仓库：`D:\Angels-Online-Preservation`  
当前分支：`feature/zh-cn-preservation`  
当前提交：`6027592`  
客户端：`D:\天使之恋Online`（用户当前使用的台服/中文客户端；不是原项目主要适配的 IGG 8.7.6.1）  
服务端脚本：`start-local.ps1`、`stop-local.ps1`、`启动服务端.bat`、`关闭服务端.bat`

> 暂停说明：用户已明确要求“暂停，先不动了，把当前会话完整导出”。因此本文件只做会话与交接记录，没有继续修改保险箱代码，没有重启服务端，没有修改角色/账号/任务数据。

---

## 一、用户请求时间线

以下保留本次会话中用户提出的主要请求（按上下文顺序整理）：

1. 拉取 `https://github.com/SoulOfKarma/Angels-Online-Preservation.git` 到 `D:\Angels-Online-Preservation`，并运行。
2. 继续此前工作。
3. 创建角色进入后报错，要求检查原因。
4. 明确要求使用台服客户端，并要求做到兼容。
5. 先启动服务端，用户准备换用 `D:\天使之恋Online`，由用户自己创建角色测试兼容性。
6. 可以进入游戏，但屏幕是暗的，要求检查原因。
7. 删除角色信息并重启服务端。
8. NPC 名字是英文，要求汉化。
9. 调整倍率：人物经验 1 倍、技能经验 100 倍、爆率 10 倍。
10. 翻译中文 `README.md`。
11. 提供中文 GM 指令说明。
12. 告知在哪里查看全部道具。
13. 看完 README 后整理“当前游戏还有什么不行、会影响游玩”。
14. 深挖并修复“影刃/轻装技能 ID 不一致”问题。
15. 编写启动服务端、关闭服务端两个脚本。
16. 清空角色任务信息等，不备份，准备从头体验。
17. 删除登录账号密码，全部从头开始。
18. 无法删除物品，日志提示需要密码，要求检查密码来源。
19. 重启服务端。
20. 服务端崩溃，要求检查原因。
21. 仍有英文文本，要求定位并汉化。
22. 编写直接执行 `angel.dat` 的客户端脚本，跳过 `START.EXE` 的更新检测。
23. 继续查找剩余英文并一起汉化。
24. 标记石头右键无效果，要求修复。
25. 还有其他物品无效果，要求修复。
26. 配方右键无法学习，要求检查。
27. 用户已关闭服务端，要求重启。
28. NPC 处无法接任务，按理应该有任务。
29. 明确说明爆率不要恢复，是特地改为 3 倍的；要求提前自查类似兼容问题，减少反复返工。
30. `Alt+R` 有时会卡顿，要求检查报文是否有错误。
31. 商城为空，要求检查商城。
32. 使用“农卡夫人的卡片”后游戏卡半天，要求查看日志；卡片问题只提交卡片加载修复到 PR，并使用原文件，因为本地文件可能已有改动。
33. 接任务处文字明显不对，要求检查并修改。
34. 已 6 级且任务已接好，但仍提示与 6 级有关的错误；要求检查其他任务是否有同类问题。
35. 保险箱显示“承租无效”，要求修复。
36. 要求把当前掌握的资料和问题写成 MD，准备换会话继续。
37. 表示“你都快核对好了，干脆修好了吧”，要求本次直接把保险箱问题修完。
38. 2026-11-22 中断当前工作：“暂停，先不动了，把当前会话完整导出就好了。导成 MD”。

用户提供过的截图文件名（保留记录，截图本体位于系统临时目录，可能被系统清理）：

- `codex-clipboard-69a09179-e16d-4f37-8605-a2f437dfe7f5.png`
- `codex-clipboard-072398c3-935e-466b-af36-e3d266bacadb.png`
- `codex-clipboard-73bf2a58-464b-40c8-ae66-576c874ea624.png`
- `codex-clipboard-3e75bcb8-2e1e-46b2-bc4d-8c47d6d0a6c4.png`
- `codex-clipboard-29268224-5210-4421-b022-79e51ab6afc1.png`
- `codex-clipboard-a6ab0347-5f24-4425-8903-b0b2c6780df2.png`
- `codex-clipboard-872e1f79-ba31-4c02-bdfe-c5e55943486f.png`
- `codex-clipboard-6257b914-519f-4282-b326-b1aaea5fc7e7.png`
- `codex-clipboard-43b98b07-b4e7-4083-b5cb-cfcb78cb12e4.png`
- `codex-clipboard-ef2d1f54-f6c1-453d-8dfa-0fd4ab60be1d.png`
- `codex-clipboard-4d967bce-79a0-44b8-9078-76bf597e62ec.png`
- `codex-clipboard-fb09fa40-1d60-43c2-8629-0fdb458a36db.png`
- `codex-clipboard-d0266ffa-7724-42b1-807a-b48bc88c061b.png`
- `codex-clipboard-17dad230-8b1b-4340-a1dd-0dc65e15f826.png`
- `codex-clipboard-7163c37f-91b9-4df3-9795-a9d64313e9e8.png`

---

## 二、当前运行与数据状态

### 2.1 服务端

最后一次确认：

- Python 服务端进程 PID：`32204`
- 监听地址：`127.0.0.1:16768`、`127.0.0.1:16769`
- 进程启动时间：`2026-11-21 22:25:23`
- 本轮中断后没有重启服务端

常用命令：

```powershell
cd D:\Angels-Online-Preservation
.\start-local.ps1
.\stop-local.ps1
```

### 2.2 当前角色与账号

- 账号：`dyboy`
- 角色：`HHDMX`
- `char_id`：`1001`
- 当前银行槽位记录：`1, 2, 6, 7, 11, 12, 17, 24, 25`
- 背包中已发现：
  - 槽 36：物品 `2734`，中文名含 `(永久)`，保险箱钥匙
  - 槽 83：物品 `16242`，`超空间铁铺(永久)`
  - 槽 84：物品 `16243`，`超空间银行(永久)`

其他保险箱钥匙物品：

- `1999`：`(1日)`
- `2000`：`(7日)`
- `2001`：`(30日)`
- `2734`：`(永久)`
- `35771`：保险箱钥匙 `(永久)`
- `79742`：永久
- `79744`：一日

### 2.3 当前倍率

来自 `server/configuracion.py`：

- `TASA_EXP_BASE = 1.0`：人物基础经验 1 倍
- `TASA_SKILL_EXP_BASE = 100.0`：技能基础经验 100 倍
- `TASA_DROP_BASE = 3.0`：掉落基础倍率 3 倍

暴击伤害仍为 1.5 倍，金币基础倍率为 8 倍；周末自动加倍关闭。

注意：人物经验 1 倍不代表全局完全官服节奏。任务、固定奖励、活动、Holy、公会农场等仍有各自规则和经验入口。

### 2.4 工作区状态

- 分支：`feature/zh-cn-preservation`
- 工作区有大量未提交改动和未跟踪测试文件，`git status --short` 约 59 项。
- **不要执行** `git reset`、`git checkout`、覆盖工作区改动或删除现有数据。
- 不要修改卡片 PR 独立工作区：`D:\Angels-Online-Preservation-card-use`。
- 本轮没有创建 git commit。

---

## 三、本轮重点：保险箱“承租无效”

### 3.1 用户现象

用户点击个人保险箱的“承租 永久”后，客户端没有租赁成功，服务端也没有有效回包，日志出现类似：

```text
banco: movimiento 0 -> 3 no resuelto
```

### 3.2 已确认的客户端请求

客户端点击承租时实际发送：

```text
opcode: 0x002F
body: 17 00 00 00 00 03 00 00 00
总长度: 11 字节（opcode 2 字节 + body 9 字节）
```

解析：

```text
[u8 0x17][LE32 保险箱索引][LE32 租期]

0x17：承租命令标记
保险箱索引：0
租期：3
```

租期常量：

```text
0 = 1 日
1 = 7 日
2 = 30 日
3 = 永久
```

### 3.3 已确认的服务端根因

服务端在 `server/app.py:16082` 处理 `0x002F`，但把首字节 `0x17` 当成普通容器 ID，继续走银行拖拽分支。

在 `server/app.py:16236` 的 `_contenedor in (14, 23)` 拖拽逻辑中，该包最终被解释成“从槽 0 移动到槽 3”，于是走到 `server/app.py:16319`：

```text
banco: movimiento 0 -> 3 no resuelto
```

当前服务端没有识别：

```text
len(body) == 9
body[0] == 0x17
index < 24
duration <= 3
```

这是一个“承租请求被误当拖拽请求吞掉”的协议兼容问题。

### 3.4 客户端 Lua 证据

`extracted_luas/bank.lua`：

- `bank.lua:639`

```lua
game.sendrentbank(RENT_BANK_INDEX, sel)
```

- `bank.lua:478`

```lua
if game.isbankrent(nth) then
```

- `bank.lua:590`

```lua
b1 = game.hasbankkey(RENTBANK_1_DAY)
b7 = game.hasbankkey(RENTBANK_7_DAY)
b30 = game.hasbankkey(RENTBANK_30_DAY)
bforever = game.hasbankkey(RENTBANK_FOREVER)
```

- `bank.lua:648`

```lua
window.settitle(dwID, game.getbankbagmsg(index))
```

`isbankrent` 决定保险箱是否已租；`hasbankkey` 决定租期按钮是否显示；`getbankbagmsg` 决定箱子标题。

### 3.5 客户端保险箱结构

`extracted_luas/bank.lua` 的扩展仓库模式：

- `MAX_BANKBAG_NUM = 24`
- 主银行与 24 个可租赁保险箱
- `CreateBankWnd(nBankType)` 创建银行窗口
- `game.initbankwnd(WND_BANK, CUR_BANK_TYPE, nth)` 切换主箱/保险箱子
- `OnOpenBankBag` 根据 `game.isbankrent(nth)` 决定是否启用承租按钮
- 每个租赁箱通过 `RES_BANKBAGS[nth]` 创建独立窗口

当前已知：只回一个“成功”包不够，必须同时让客户端收到租赁记录，否则 `isbankrent` 仍返回未租。

### 3.6 REA 反汇编结论

分析目标：

```text
scratch/angel-cn-unpacked.exe
SHA256: 23e5c6831f8597dd76be16c560f4ed9f4aa02066403d20801809e6388c517e93
```

已确认：

- 发包函数：`0x613700`
  - opcode `0x002F`
  - 总长度 11 字节
  - body `[u8 0x17][u32 index][u32 duration]`
- Lua 注册函数：
  - `sendrentbank`：`0x58E5C0`
  - `isbankrent`：`0x58E960`
- 租赁状态读取：`isbankrent` → `0x58B530`
- 保险箱标题：`getbankbagmsg` → `0x58B1F0`
- 账号数据读取：`0x5F77A0`
  - 类型 2 返回账号数据块 `[ecx + 0x61D0]`

`isbankrent(index)` 的索引规则：

```text
index 0..5   -> 账号数据数组偏移 0x74 + index
index 6..23  -> 账号数据数组偏移 0x186 + index
```

指针非零表示已租赁。

账号数据记录：

- 记录对象 ID：`record + 8`
- 到期时间：`record + 0x2E`
- 永久判断函数：`0x5D4050`
- 永久标题字符串：`919`
- 限时标题格式字符串：`867`
- 未租赁标题字符串：`362`

### 3.7 账号数据包解析函数

`0x5F7810` 是账号数据记录解析入口，结构：

```text
[u16 opcode][u32 记录数量][记录...]
```

记录从 `param_1 + 6` 开始：

- Tag `1`：
  - 账号类型在 `+0x21`
  - 记录索引 LE16 在 `+0x26`
  - 额外长度 LE16 在 `+0x33`
  - 记录大小 `0x56 + extra_len`
- Tag `2`：
  - 8 字节记录
  - `[0x02][账号类型][4 字节未知值][u16 索引]`

两条关键客户端逻辑：

- `0x5F7BF0`：
  - 读取记录对象
  - 当对象 `+0x20 == 2` 且对象 `+0x25` 在 `0x74..0x7D` 范围时
  - 调用 `CreateBankWnd(2, index)`
- `0x5F7DC0`：
  - 在保险箱相关对象上触发承租提示

目前尚未确认：

1. `0x5F7810` 对应的 S2C opcode 是哪一条。
2. 承租成功后服务端应发送的完整账号数据包格式。
3. 保险箱记录如何从资源/对象定义创建。
4. 24 个保险箱与服务器银行槽位的精确映射。

### 3.8 服务端当前银行实现

相关位置：

- `server/app.py:16082`：`0x002F` 总入口
- `server/app.py:16105`：技能分支
- `server/app.py:16168`：联盟银行分支
- `server/app.py:16236`：个人银行拖拽分支，目前误吞承租包
- `server/app.py:16319`：未解析移动日志
- `server/app.py:4190`：`_paquete_banco_personal`
- `server/app.py:20305`：对话框中打开个人银行时替换 `0x004E`
- `server/app.py:8377`：超空间银行物品使用
- `server/inventario.py:2612`：构造 `0x004E` 银行数据
- `server/login.py:74`：角色字段，目前只有 `banco`、`banco_oro`
- `server/cuentas.py:722`：加载 `banco`
- `server/cuentas.py:1233`：保存 `banco`

当前银行槽位逻辑大量硬编码为 `1..48`，没有实现 24 个租赁箱各自的 15 格映射。

### 3.9 修复建议（尚未执行）

建议按以下顺序实现：

1. 在 `0x002F` 分支、普通拖拽判断之前识别承租包：

```python
len(body) == 9
body[0] == 0x17
ses.banco_activo == "personal"
index < 24
duration <= 3
```

2. 新增持久化字段：

```python
banco_alquileres: dict
# {index: {"permanente": bool, "expira": unix_time}}
```

同时修改：

- `server/login.py` 的 `Personaje`
- `server/cuentas.py` 的角色加载/保存

3. 校验并消耗对应钥匙：
   - 已有同箱永久租赁：拒绝或直接成功
   - 限时续租：处理剩余时间/到期时间
   - 成功时清空并刷新对应背包槽

4. 同步客户端租赁状态：
   - 发送账号数据记录包
   - 必要时发送银行窗口重建包
5. 限制未租保险箱不可存取。
6. 扩展已租保险箱的槽位映射。
7. 增加回归测试：
   - 承租请求识别
   - 永久/限时/缺钥匙/重复承租
   - 租赁状态保存与重新登录
   - 原有存入、取出、交换不回归

8. 测试通过后：

```powershell
.\stop-local.ps1
.\start-local.ps1
```

再让用户实际点击验证。

---

## 四、其他已处理或已确认的问题

### 4.1 影刃/轻装技能 ID

用户曾指出该问题“有点大”，要求深挖并一起修复。

当前结论：

- 三种语言的技能表中，影刃 `30` 与轻装 `32` 曾存在混淆。
- 工作区已有修正及隔离测试：`tools/test_shadowblade_branches.py`。
- 已修改初始技能、武器、经验归属/上限、职业、属性、奖励等关联逻辑。
- 不做存档中 `30 ↔ 32` 的自动迁移。
- 本轮暂停前没有再重新运行该测试。

相关文档：

- `docs/SHADOWBLADE_BRANCH_FIX_2026-11-20.md`

### 4.2 客户端兼容与启动

- 当前客户端为 `D:\天使之恋Online`。
- 已存在直接启动客户端、尽量绕过 `START.EXE` 更新检测的脚本/路径。
- `start-local.ps1` 会优先使用 `D:\天使之恋Online`，存在 `angel.dat` 时使用该目录，否则回退项目内 `client-local`，并设置 `AO_CLIENTE`。

### 4.3 汉化

已做或已有工作区改动：

- NPC/怪物名称
- 部分系统提示
- 中文 README
- 中文 GM 指令
- 中文道具目录
- 任务/配方相关中文测试

仍可能存在的问题：

- 服务器自写英文对话/提示未全部翻译。
- 角色名、公会名、聊天输入等路径没有全面完成中文编码适配。
- 客户端自身残留英文、不同窗口的文本来源可能不同。

相关文件：

- `README.zh-CN.md`
- `docs/GM_COMMANDS.zh-CN.md`
- `docs/LOCALIZATION_ZH_CN.md`
- `data/localization/items.zh-CN.html`
- `tools/item_catalog_zh_cn.html`

### 4.4 道具目录

- 道具目录：`data/localization/items.zh-CN.html`
- 旧 README 的 78,089 条统计已过时。
- 当前文档记录数据库去重后约 83,923 个数字 ID；根目录旧 HTML 约 80,327 条。

### 4.5 卡片加载问题

- 用户使用“农卡夫人的卡片”后游戏卡顿。
- 卡片加载修复只提交到独立 PR。
- 用户明确要求使用原文件，因为本地文件可能已有其他改动。
- 不要修改或删除工作区：`D:\Angels-Online-Preservation-card-use`。

### 4.6 任务文字与等级提示

用户报告过：

- 接任务处文字明显不正确。
- 角色已 6 级且任务已接，但仍弹出与 6 级条件有关的错误。

工作区已有相关测试/修改：

- `tools/test_quest_dialogues_cn.py`
- `server/dialogos.py`
- `server/misiones.py`

但仍需要在重新启动服务端后做客户端实机验证。

### 4.7 物品删除密码

用户遇到删除物品时提示需要密码。

已确认方向：

- 这是客户端/服务端的交易或删除保护路径，不是用户忘记登录密码。
- 需要继续检查对应 opcode、提示条件和密码来源。
- 本轮没有修改该逻辑。

### 4.8 `Alt+R` 卡顿与商城为空

用户报告：

- `Alt+R` 有时会卡一下。
- 商城窗口为空。

需要继续核对：

- `Alt+R` 触发的报文是否有错误/超长/重复。
- 商城目录包是否发送、商品表是否为空、客户端是否接受该版本商城协议。

工作区已有商城相关测试：

- `tools/test_item_mall.py`
- `tools/test_item_catalog_zh_cn.py`
- `tools/mall_tw.py`

### 4.9 标记石头和其他物品右键无效

用户报告标记石头右键无效果，并有其他物品同样无效果。

已确认需要排查：

- 物品使用 opcode
- 物品 ID 与客户端 item.xml 是否一致
- 服务端是否把该物品交给正确的使用处理器
- 是否需要特定地图/目标/状态

本轮暂停前没有完成最终定位。

---

## 五、当前游戏可玩性与已知限制

参考 `docs/PLAYABILITY.zh-CN.md` 的结论：

**可以作为内容相当多的本地怀旧服游玩，但不能视为完全还原、全功能、长期平衡已验证的正式服。**

主要限制：

1. 简体/台服中文客户端并非原项目主要测试的 IGG 8.7.6.1，部分高级道具、特殊窗口、活动包、技能树、客户端补丁不保证完全兼容。
2. 转阵营/转国籍未实现，Census Angel 路线不能当作完整功能。
3. Arena/Holy 正式自动赛事和官方完整奖励未完全复原。
4. Olympus 周排行奖励缺完整表。
5. 部分活动兑换箱/配方缺少原始产物表。
6. 部分传送门缺少目的地或依赖未还原事件条件。
7. 宠物强化/融合等平衡使用兼容公式，不一定等同官服。
8. 中文仍有服务端自写文本和特殊窗口残留英文。
9. 部分高级物品法术缺定义，不能断言简体客户端完全不崩溃。
10. 社交小游戏可玩，但不是官方完整规则。
11. 显示问题仍需逐项实机验证，例如换图音乐、装备面板残留槽、部分面板重登刷新。

GM/运维注意：

- GM 分派没有管理员权限隔离，新账号自动注册，不应直接公开到公网。
- `data/cuentas.db` 是主数据源，`data/cuentas.json` 是镜像。
- 强制杀进程可能丢失尚未落盘的经验/位置，尽量先正常退出到登录界面。
- 自动备份在 `data/backups/`。

---

## 六、重要文件和证据路径

### 服务端

- `server/app.py`
- `server/inventario.py`
- `server/cuentas.py`
- `server/login.py`
- `server/dialogos.py`
- `server/misiones.py`
- `server/configuracion.py`
- `server/cliente_local.py`

### 客户端 Lua

- `extracted_luas/bank.lua`

### 本轮 REA 结果

- `scratch/rea-results/bank-sendrentbank-packet.json`
- `scratch/rea-results/bank-isbankrent.json`
- `scratch/rea-results/bank-getbankbagmsg.json`
- `scratch/rea-results/bank-account-data-get.json`
- `scratch/rea-results/bank-caller-5f7810.json`
- `scratch/rea-results/bank-account-fn5f7bf0.json`
- `scratch/rea-results/bank-account-fn5f7dc0.json`
- `scratch/rea-results/bank-callers-5f7810.json`
- `scratch/rea-results/bank-xrefs-5f7810.json`
- `scratch/rea-results/bank-refs-5f7810.json`
- `scratch/bank-caller-5f7810.c`

### 日志

- `logs/local-server.stderr.log`
- `logs/hestia.log`
- 日志时间点：`2026-11-21 23:13:16` 附近开始出现承租无效相关记录
- 服务端每次点击都收到同一 9 字节包，且没有有效回包

---

## 七、工作区改动快照

导出时工作区有约 59 项变更，主要包括：

- `README.zh-CN.md`
- `corpus/content.db`
- `docs/GM_COMMANDS.zh-CN.md`
- `docs/LOCALIZATION_ZH_CN.md`
- `docs/MIGRACION_TAIWAN_UPDATE32.md`
- `docs/OLYMPUS_ITEM_MALL_RANKINGS_2026-10-24.md`
- `docs/PLAYABILITY.zh-CN.md`
- `server/` 下大量兼容与汉化修改
- `tools/` 下多个中文目录、任务、配方、商城、影刃测试
- 新增 `docs/CN_RECIPE_BOOKS_2026-11-21.md`
- 新增 `tools/test_card_use_route.py`
- 新增 `tools/test_quest_dialogues_cn.py`
- 新增 `tools/test_recipe_books_cn.py`

接手者必须先查看 `git status` 和 `git diff`，不要覆盖这些已有工作。

---

## 八、下一次会话建议入口

如果继续修复保险箱，建议从以下顺序开始：

1. 先用 REA 查清账号数据包对应的 S2C opcode。
2. 用现有抓包/corpus 搜索 `[u16 opcode][u32 count][record 1/2...]` 结构。
3. 反编译 `0x5F7BF0`、`0x5F7DC0` 的调用者和记录创建路径。
4. 确认 24 个保险箱与服务器槽位的映射。
5. 设计 `banco_alquileres` 持久化。
6. 实现承租识别、钥匙消耗、状态同步、未租限制。
7. 补测试并在独立测试数据库验证。
8. 最后才重启真实服务端，让用户实机点击“承租 永久”验证。

如果暂时不继续保险箱，优先处理：

1. 物品删除密码。
2. 标记石头及其他无效果物品。
3. 配方右键学习。
4. 任务文字与 6 级提示。
5. `Alt+R` 卡顿与空商城。
6. 剩余英文文本。

---

## 九、暂停时的明确结论

- 保险箱问题已定位到服务端误解析 `0x002F`，不是客户端没有发请求。
- 客户端确实发出了“永久承租保险箱索引 0”的合法请求。
- 只返回成功包不足以让客户端显示已租，必须同步账号数据记录。
- 当前尚未写入任何保险箱修复代码。
- 当前服务端没有被本轮操作重启。
- 当前角色、账号、任务和银行数据没有被本轮操作修改。
- 本导出完成后，工作停留在“等待用户决定是否继续修复”的状态。
