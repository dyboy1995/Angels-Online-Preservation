# ZH 分享包启动脚本（打包源）

这里放的是 `D:\Angels-Online-Preservation-ZH` 分享包里的启动/关闭/自检脚本，
作为唯一源文件维护；改动后复制到分享包根目录。

## 文件对应

| 分享包里的文件 | 这里的源文件 |
| --- | --- |
| `启动服务端.bat` | `启动服务端.bat` → `start-server.ps1` |
| `关闭服务端.bat` | `关闭服务端.bat` → `stop-server.ps1` |
| `启动游戏.bat` | `启动游戏.bat` → `start-server.ps1 -LaunchClient` |
| `环境自检.bat` | `环境自检.bat` → `check-env.ps1` |
| `server-common.ps1` | `server-common.ps1` |
| `Client\启动客户端.bat` | `client\启动客户端.bat` |
| `启动手册.md` | `启动手册.md` |

## 编码规则（重要）

- **`.bat` 只能是纯 ASCII，且必须用 CRLF 换行。** 2026-11-21 的分享包里这些
  `.bat` 是 UTF-8 + LF 换行，有人的机器上 cmd.exe 解析时把
  `powershell.exe` 读成了 `ershell.exe`，后面的 if/else 也被当成命令执行。
  中文提示全部放在 `.ps1` 里，PowerShell 能正确读带 BOM 的 UTF-8。
- `.ps1` 用 UTF-8 **带 BOM** + CRLF；PowerShell 5.1 没有 BOM 会把中文当 GBK。
- `.md` 用 UTF-8（无 BOM）+ CRLF，方便老版记事本打开。

## 同步到分享包

把本目录的 `.bat` / `.ps1` / `.md` 复制到 `Angels-Online-Preservation-ZH` 根目录，
把 `client\启动客户端.bat` 复制到该包的 `Client` 目录，覆盖同名文件即可。
