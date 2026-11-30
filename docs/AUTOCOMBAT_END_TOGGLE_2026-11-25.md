# End 启停自动战斗

后续 v2 已补充守护当前目标读取和显式目标施法，详见 [守护目标修复及安装状态](AUTOCOMBAT_GUARDIAN_TARGET_2026-11-25.md)。本文原先的目标栏限制和一个新增接口描述对应 v1；v2 保留 End 行为，增加两个守护接口及安全升级/上一版回退。

## 使用方式

用户明确要求键盘操作，不接受鼠标点击 F1 技能格启动。当前交付采用 End 开关。

安装 End 桥接后，客户端每次启动默认暂停。游戏在真实前台时按一次独立 End 开启，再按一次暂停。长按只切换一次；Ctrl、Shift、Alt 与 End 的组合不触发。聊天内容区显示 `AutoCombat: ON (End: OFF)` 或 `AutoCombat: OFF (End: ON)`，这些是客户端本地提示，不发送聊天消息。聊天内容区隐藏时提示可能不可见。

开启后沿用原来的目标限制：选中怪物才按当前快捷栏页轮转 F1–F6，最小间隔 550 ms。取消目标、怪物目标栏消失或死亡界面出现时停止调用技能；开关仍保持开启，重新选择有效怪物会从 F1 开始。按 End 暂停后，直到再次按 End 才恢复。暂停不会取消已经提交给游戏的技能，也不关闭守护精灵自己的自动攻击设置。

F1–F12 的原生按键分发保持原样。End 的系统编辑行为没有被吞掉，例如输入文字时仍可移动光标；需要暂停或恢复自动战斗时，退出文本编辑后使用。键状态由 UI 更新回调采样，极短按键或客户端长时间卡顿时可能漏掉；应正常按下并松开 End。观察到后台状态或获得焦点时已经按住 End，都不立即切换，需要松开后重新按。

## 为什么需要原生桥接

原客户端 Lua 原生接口表没有任意键状态查询，XML 事件列表也没有通用键盘回调。仅在 Lua 中定义 `OnKeyDown` 不会产生按键通知。键盘 F1 直接进入原生快捷栏函数，详见 [F1 调用路径](AUTOCOMBAT_MANUAL_TRIGGER_2026-11-25.md)。

新增的 `window.autocombatendstate()` 返回三个布尔值：End 是否按下、本客户端是否真实前台、Ctrl/Shift/Alt 是否按下。接口无法解析时不返回值，Lua 关闭自动轮转。Lua 使用两个现有更新回调和共享的按下状态去重。

桥接做法：在 CN 8.6.5.7 解包 PE 中增加只读可执行 `.achkey` 节，复制全部原有 `window` 注册表条目并追加这一个函数。原表的唯一引用改指向新表。原有技能处理代码、输入分发代码、入口点及其他接口不变。不注入运行中进程，不依赖常驻外部程序，不发送按键，也不修改后台绘制工具。

## 静态证据与适用范围

核查镜像：`scratch/angel-cn-unpacked.exe`，原版解包 SHA256：

`23e5c6831f8597dd76be16c560f4ed9f4aa02066403d20801809e6388c517e93`

同样支持此前安装的富文本修复版本，解包 SHA256：

`006f55ee2d6315616c58ca49a6322b79a48009d7b4b657f9fc2730039f4d1328`

其他版本拒绝构建，不按相似地址猜测兼容性。

- `0x5192BD` 的 `push 0x8BF810` 将 `window` 原生表传给注册函数 `0x7F3A60`；仅改动 `0x5192BE` 的四字节指针。
- `0x8BF810..0x8BFB78` 是完整 `(函数名指针, 原生函数指针)` 表，`0x8BFB78` 的双零是结束标志。复制后原条目逐字节保持一致。
- `0x7F2200` 是客户端使用的 `lua_pushboolean` 路径，原脚本原生包装已有调用证据。
- IAT `0x8BC274` / `0x8BC264` 为 `GetModuleHandleA` / `GetProcAddress`；从已加载 `user32.dll` 解析只读 `GetAsyncKeyState`。
- IAT `0x8BC40C` 为 `GetForegroundWindow`。客户端 `0x4FEF68..0x4FEF7A` 同样把真实前台 HWND 与主对象 `+4` 比较；主对象全局指针为 `0x961F48`。
- 只读取 `VK_END=0x23`、`VK_SHIFT=0x10`、`VK_CONTROL=0x11`、`VK_MENU=0x12`，只使用返回值高位，忽略不可靠的异步低位。

桥接没有共享可写状态，每个游戏进程的启停状态在自己的 Lua 中。切换期间如果游戏没有收到任何 UI 更新，无法观测完整的离开/返回焦点过程；不声称键状态轮询能捕获所有窗口切换或极短按键。

## 构建、安装与恢复

源码是 `packaging/autocombat/autocombat.lua`，实际加载的是编译后的 `script/autocombat.l`。未安装桥接的旧客户端继续保留原自动模式，以免普通 Lua 更新改变旧版行为；End 功能需要同时安装桥接与新 Lua。

```powershell
scratch/lua51_compile.exe packaging/autocombat/autocombat.lua packaging/autocombat/autocombat.l
scratch/lua51_run.exe packaging/autocombat/test_autocombat.lua
.venv/Scripts/python.exe -m pytest tools/test_autocombat_end.py tools/test_autocombat_cliente.py -q
.venv/Scripts/python.exe tools/autocombat_end.py build
```

生成目录：`work/autocombat_end/`，包含打包客户端、解包校验副本、Lua 字节码及 SHA256 清单。构建以当前已安装客户端为基线，保留富文本修复，并进行 UPX 压缩—解压逐字节校验。

用户自行关闭客户端后，双击仓库根目录的 `安装End启停快捷键.bat`，或运行：

```powershell
.venv/Scripts/python.exe tools/autocombat_end.py install
.venv/Scripts/python.exe tools/autocombat_end.py status
```

安装前备份 `angel.dat`、`script/autocombat.l`、`setting/globalwnd.xml` 到客户端目录 `autocombat_end_backup/<时间>/`，核对客户端基线哈希，原子写入并核对结果。运行中的游戏不关闭，文件被占用则安装拒绝继续。普通写入失败会回退已完成的写入。整个多文件安装不是断电事务；遇到异常掉电应保留备份并逐项核查。

恢复时先自行关闭客户端，再双击 `恢复End启停快捷键.bat`，或运行 `tools/autocombat_end.py restore`。恢复安装前的三个文件，包括原来的自动模式。安装后文件若被其他补丁修改，恢复会拒绝覆盖；不覆盖后加插件。

## 已完成的离线验证与剩余实机验证

- 原有目标门控/技能轮转回归和新增 End 状态测试均在源码及 Lua 5.1 32 位字节码上通过。
- Unicorn 实际执行新增 x86 桥接：验证 End 高位、后台、三个修饰键、空主对象、API 解析失败、返回参数、栈平衡及被调用者保存寄存器。
- PE 检查验证原有注册表和技能代码保持一致、富文本修复仍存在、新节无写权限。
- 临时目录测试覆盖安装、重复安装、恢复、后续修改保护、版本不匹配、构建被改动、写入失败回退和运行中客户端拒绝安装。
- 共 14 项 Python 测试通过；打包产物完成压缩往返校验。

这些不是实机按键验收。安装后由用户自行启动现有角色，先确认默认不轮转，再选怪按 End 开启，长按不重复开关，再按 End 暂停；检查原 F10 技能仍可手动使用，以及切到别的应用按 End 不切换游戏状态。不要把“已构建/离线通过”记成“用户已确认游戏内可用”。

## 本次部署记录

2026-11-25 已安装到 `D:/天使之恋Online`，三个安装文件及备份哈希均已核对。备份目录为 `D:/天使之恋Online/autocombat_end_backup/20261125_153830_581296/`，完整安装清单在其上一级 `state.json`。最终压缩文件解包后的机器码也已重新仿真；14 项 Python 测试及两种 Lua 产物测试再次通过。未关闭、启动、重启或操纵游戏窗口，下一次客户端启动才加载新版本；实机验收仍待用户完成。
