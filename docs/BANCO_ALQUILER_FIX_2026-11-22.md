# 保险箱承租修复（banco personal "承租无效"）

日期：2026-11-22  
分支：`feature/zh-cn-preservation`  
客户端：`D:\天使之恋Online`（CN 客户端，`scratch/angel-cn-unpacked.exe`，SHA256 23e5c683...）

## 1. 现象

点击个人保险箱的"承租 永久"无任何反应；服务端日志反复出现
`banco: movimiento 0 -> 3 no resuelto`，没有有效回包。

## 2. 根因（本轮 REA + 会话录制确认）

客户端"承租"按钮发的是 **C2S 0x002F，9 字节 body**：

```
[u8 0x17][LE32 箱子 0..23][LE32 租期 0..3]
0=1天 1=7天 2=30天 3=永久
```

- 发包函数 `game.sendrentbank` = 客户端 0x613700。**它是整个 CN 客户端里唯一的
  C2S 0x002F 构造器**（全部 190 个发包缓冲逐一核对过）。
- 旧代码把 0x17 当容器 23 落进 `(14, 23)` 拖拽分支 → 被解析成"槽 0 → 槽 3"。
- **会话录制**（logs/sesiones/127_0_0_1_16769_20261121_222627）证明真实银行拖拽
  全部用容器 14（0x0e），存入 17、取出 16：**没有任何合法拖拽用 23**。

## 3. 客户端"已租"状态的来源（关键结论）

客户端不靠"承租回包"判断是否已租，而是查**账号数据记录数组**（stage+0x61d0）：

- `game.isbankrent`（0x58b530）读数组槽位：
  - 箱子 k（Lua 1 基，1..6）→ `0x73 + k`（即 0x74..0x79）
  - 箱子 k（7..24）→ `0x185 + k`（即 0x18C..0x19D）
- 记录由 S2C **0x001B / 0x004E** 携带（同一个 86/119 字节 entrada 格式），
  `FUN_00511a50` 按记录内 `e[38:40]`（槽位 LE16）把记录存进对应数组位。
- 0x004E 的 `tipo = LE32/1000`：tipo 1/2 时客户端**清空整个账号记录数组**
  （FUN_005117a0）再逐条装入；tipo 2/3 才会开银行窗口 → **承租记录必须混在
  0x004E 里一起发**，否则一开银行就被清掉。
- 标题（`game.getbankbagmsg` 0x58b1f0）：
  - `+9` = 钥匙物品 ID：`0x5d4050` 硬编码判永久（2734/79742；箱子 7..24 还
    接受 35771..35788 区间）
  - `+47` = 到期时间戳（与佣兵凭证同一套，绝对时间）
- 钥匙清单（客户端硬编码）：
  - 1 天：1999、79744
  - 7 天：2000、19243
  - 30 天：2001、79743
  - 永久：2734、79742（+35771）
- Lua 侧 `OnUpdateBankBag` 每秒重查 `getbankbagmsg` 刷新标题，`isbankrent`
  决定承租按钮是否禁用——记录进了数组 UI 会自动刷新，无需重建窗口。

## 4. 实现

- `server/login.py`：`Personaje.banco_alquileres = {箱号: {'clave': 钥匙ID, 'expira': epoch|None}}`
- `server/cuentas.py`：加载（JSON 字段 `banco_alquileres`）+ `guardar_banco_alquileres`
- `server/inventario.py`：
  - `registro_alquiler_banco(char_id, cofre, item_clave, expira)`：86 字节承租记录
    （e[33]=2 账号类型、e[38:40]=槽位、e[9:13]=钥匙、e[47:51]=到期）
  - `registros_alquiler_banco(...)`：过滤掉已过期的
  - `almacen(..., extra=None)`：0x004E 支持追加现成记录
- `server/app.py`：
  - `_alquilar_banco(ses, addr, cofre, periodo)`：校验（箱子未租、背包有对应
    钥匙）→ 消耗 1 把钥匙 → 持久化 → 发 `0x001B(1)+承租记录` + 背包刷新 + 通知
  - 0x002F 分发里挂在 liga 分支之后：`0x17 + len==9` 时尝试承租；形状/钥匙
    不匹配则回落拖拽路径（保持旧行为）
  - `_paquete_banco_personal`：把在租记录混入 0x004E（对话框、hyper space、
    事件三条开银行路径都走它）
- `server/mensajes_zh_cn.py`：3 条新通知的中文

## 5. 测试

`tools/test_banco_alquiler.py`（9 个用例，全部通过）：记录布局、永久/限时/7天/
30天、已租拒绝、无钥匙不租也不影响拖拽、容器 14 不误判、0x004E 混入且排除
过期、存取往返。邻域回归 96 个全过（商城、影刃分支、商店、配方、任务、卡片）；
`test_banco_liga*` 的 9 个失败为该文件自身的 Windows 临时库锁问题（tearDown
WinError 32），与本次改动无关（测试体全部通过，且不经过改动路径）。

## 6. 已知边界（后续工作）

- 承租箱内存放物品：租赁箱的格子（每箱 15 格）在客户端由窗口控件映射本地
  记录数组，服务端尚无对应存储与 C2S 通道——等用户实际租出箱子抓包后再做。
- 到期不会主动向客户端发 tag-2 记录（8 字节 `[0x02][类型][4B][槽位]`）；
  到期后重开银行会自然显示为未租。
- 公会（liga）银行承租沿用旧分支，未动。
