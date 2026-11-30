# 简体客户端标记石技能丢失修复（2026-11-29）

## 现象

简体客户端右键使用标记石记录位置后，角色技能列表（技能面板/技能栏）全部
变成问号图标。退出重新登录后恢复正常。

## 根因

CN profile 下标记石使用后会热发一份完整的 `0x0002` 角色包，以便客户端
立即更新标记石提示（`docs/CN_REA_CLIENT_FINDINGS_2026-11-21.md`）。但该
包的原生处理器 `FUN_005E74B0` 会重建角色 UI，不只清空背包和装备窗口，
还会清空：

- 技能快捷栏（`0x005B` 的 24 格数据）；
- 技能树面板（`0x001C` 的 36 分支表）；
- 已学法术列表（`0x001D kind=9` 的法术授予记录）。

此前只补发了 `0x001A`（背包/装备），没有重新同步技能数据，所以客户端
技能列表一直为空，直到重新登录时服务端重新发送完整的登录序列。

## 修复

`server/travel_items.py` 的热发序列在 `0x0002` 后按顺序补发：

1. `0x001A` 背包/装备（原有逻辑不变）；
2. `0x005B` 技能快捷栏（含物品快捷键，`login._barra`）；
3. `0x001C` 技能树（含装备分支等级/经验与 banco 分支，`clases.arbol`）；
4. `0x001D kind=9` 已学法术（初始法术 + `hechizos_aprendidos`，
   `clases.otorgar_hechizos`）。

技能分支为空的角色只补发前三项；没有已学法术的角色不发第 4 项。
繁体/英文 profile（非 CN）不热发 `0x0002`，行为不受影响。

## 验证

离线测试（`.venv\Scripts\python.exe -m pytest`）：

```powershell
python -m pytest tools/test_travel_items.py -q            # 17 passed
python -m pytest tools/test_checkpoint_cn.py tools/test_trade_password_cn.py tools/test_angels_go_cn.py -q  # 19 passed
```

专项新增断言覆盖：CN 标记石使用后 `s.packets` 中 `0x0002` 后紧随
`0x001A` → `0x005B`（快捷栏含物品类型）→ `0x001C` → `0x001D kind=9`
（实体 ID + 法术数量），且标记石坐标字段正确。

游戏内验证仍需用户操作：重启服务端、进入游戏、使用标记石记录位置后，
检查技能面板和快捷栏是否保持完整。此文档记录的是离线测试证据，不等同
于游戏内验收。
