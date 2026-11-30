# 客户端失焦后继续刷新画面

Fecha: 2026-11-25

## 现象

- 文件夹、浏览器或其他程序在前台时，游戏后台仍在正常打怪、获得经验，说明战斗、网络和计时逻辑没有停。
- 游戏窗口里可见的部分完全定格；点回游戏窗口后画面恢复。
- 所以停掉的是 **绘制/呈现**，不是游戏逻辑，也不是服务器掉线。

## 原因

`angel.dat` 是 DirectDraw 老客户端。失去前台焦点时，Windows 会给它发
`WM_ACTIVATEAPP FALSE`，客户端据此停止绘制；战斗和网络线程继续运行。

## 方案

`tools/cliente_fondo.py` 是一个独立的后台小工具：

- 枚举类名为 `_MIDAGEONL_`、进程为 `angel.dat` / `Angel.exe` 的可见窗口。
- 对不是前台、也没有最小化的客户端窗口发送 `WM_ACTIVATEAPP TRUE`。
- 不调用 `SetForegroundWindow`，不抢焦点，不改键鼠归属。
- 不修改 `angel.dat`，不修改服务端协议和存档。

实测：

- 失焦时连续 11 帧窗口抓图完全相同。
- 发送 `WM_ACTIVATEAPP TRUE` 后 11 帧全部不同，画面恢复动画。
- 测试期间前台窗口始终没有变化。

## 使用

- `快捷目录\3.启动客户端.bat` 现在指向 `start-client-background.bat`：先启动助手，再打开客户端。
- 服务器面板的 1-10 开按钮会在 `server/cliente_local.py` 里自动启动助手。
- 手动打开客户端并带后台画面：双击 `start-client-background.bat`。
- 只启动助手：

      .venv\Scripts\pythonw.exe tools\cliente_fondo.py

- 查看状态：

      .venv\Scripts\python.exe tools\cliente_fondo.py --status

- 停止（会恢复正常的失焦暂停）：

      stop-client-background.bat

  或：

      .venv\Scripts\python.exe tools\cliente_fondo.py --stop

- 日志：`logs/cliente_fondo.log`。

## 性能

后台画面按游戏原本帧率绘制，没有额外限帧。本机实测单开约 11% 单核
（`GetProcessTimes`，5 秒采样，无截图），多开会线性增加。用 `PrintWindow`
连续抓图时会升到约 36%，因为抓图会强制重绘，不是常驻开销。这个工具本身
只是每 0.2 秒枚举一次窗口，开销可以忽略。

如果多开时 CPU 过高，先运行 `stop-client-background.bat`；后续可以再加
后台限帧（当前没有限帧）。

## 边界

- 只处理可见、非最小化的窗口。最小化时默认定格，避免无意义的绘制。
- 不改变真实前台窗口，也不把按键送给游戏；如果发现后台按键异常，停止
  助手即可。
- 后台绘制可能让游戏音效继续播放；不需要时可在 Windows 音量合成器里
  单独静音。
- 直接双击 `angel.dat` 不会自动带助手；请用快捷方式 3、面板，或
  `start-client-background.bat`。

## 回滚

- 停止助手：`stop-client-background.bat`。
- 原快捷方式备份在 `快捷目录\3.启动客户端.bat.lnk.bak`；把它改回原名即可
  恢复原来的启动方式。
- 本项目没有修改 `D:\天使之恋Online` 里的任何客户端文件。
