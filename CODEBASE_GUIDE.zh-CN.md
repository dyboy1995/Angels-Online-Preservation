# 天使之恋：游戏内容与代码定位总览

> 面向后续开发会话的中文导航。核对日期：**2026-11-26**；依据为当前工作区源码、JSON 模板和只读查询的内容数据库，包含尚未提交的本地文件。
>
> 本文回答“这是什么游戏、有哪些系统、改某个系统应该从哪里找”。**存在代码、存在数据、离线测试通过、用户在游戏中确认，是四种不同的证据。** 本次整理没有启动或操作游戏，也没有重新验收所有玩法。
>
> 文内路径以仓库根目录 `D:\Angels-Online-Preservation` 为基准；链接可直接打开文件。函数名比行号更耐用，使用 `rg -n` 搜索函数或关键词即可定位。

## 1. 后续会话先读这里

推荐阅读顺序：

1. [AGENTS.md](AGENTS.md)：本仓库工作约束，特别是游戏窗口和重启由用户操作。
2. 本文的“需求快速索引”和对应系统章节。
3. 对应模块源码、数据文件、测试，再看该功能的近期修复记录。
4. 涉及客户端 UI、快捷栏、守护精灵时，先读 [Lua 技能说明](skills/angels-client-lua/SKILL.md) 和 [编写参考](skills/angels-client-lua/references/authoring.md)。

其他入口：[本机启动说明](LOCAL-RUN.md) · [中文 README](README.zh-CN.md) · [历史架构说明](AI_DEVELOPMENT_GUIDE.md) · [游玩范围核对](docs/PLAYABILITY.zh-CN.md) · [GM 指令](docs/GM_COMMANDS.zh-CN.md)。这些文档含不同日期的记录，冲突时应检查当前实现和当前配置。

章节导航：**1 快速索引 → 2 游戏内容/规模 → 3 架构/协议 → 4 任务 → 5 技能/战斗 → 6 宠物 → 7 物品/生产 → 8 地图 → 9 社交/公会/活动 → 10 客户端/Lua → 11 数据/保存 → 12 搜索/测试 → 13 差异/维护**。可直接搜索章节名、玩法中文名、文件名或函数名。

### 1.1 需求快速索引

| 想处理的事情 | 首先打开 | 接着查 |
| --- | --- | --- |
| 任务接不了、不能交、步骤跳错 | [misiones.py](server/misiones.py)、[dialogos.py](server/dialogos.py) | `dialogos_mapa.py` → `eventos.py` / `eventos_mundo.py` → `misiones_completas.json` |
| NPC 没选项、对话错误或点击崩溃 | [dialogos.py](server/dialogos.py)、[dialogos_mapa.py](server/dialogos_mapa.py) | `app.py` 的 `0x0005` / `0x000B`；`msg.xml`、地图 NPC 原型、CN 兼容 |
| 技能分支、职业、换技能、技能书 | [ramas.py](server/ramas.py)、[skills.py](server/skills.py)、[clases.py](server/clases.py) | `app.py` 的 `0x002F` 容器 10、`0x002E`；`skill.xml`、`magic` 表 |
| 技能伤害、蓝耗、冷却、范围、Buff | [combate.py](server/combate.py) | `app.py` 的 `0x0006`、`_aplicar_efectos`；`inventario.stats`；`taiwan_skills.py` |
| 怪物不反击、不追人、出生/掉落不对 | [combate.py](server/combate.py)、[app.py](server/app.py) | `Monstruo`、`_patrulla_lyceum`、`_procesar_muerte_monstruo`；地图 JSON 与 `monster` 表 |
| 宠物属性、升级、进化、亲密、喂食 | [mascotas.py](server/mascotas.py) | `mascotas.json`、`petattrib.json`、`petskills.json`、`pet_star.json`、`crianza.json` |
| 宠物装备、融合、装备宠、宠物强化栏 | [pet_equipment.py](server/pet_equipment.py)、[fusion.py](server/fusion.py)、[amplify.py](server/amplify.py) | `inventario.py`、`mejoras.py`、`app.py` 的 `_pet_*` / `_amplify_*` |
| 物品名称、图标、物品 ID 查询 | [中文道具目录](data/localization/items.zh-CN.html) | `items.zh-CN.json`；`tools/build_item_catalog_zh_cn.py`；客户端 `item*.xml` |
| 背包、装备、仓库、租赁箱、交易 | [inventario.py](server/inventario.py)、[app.py](server/app.py) | `cuentas.py`；`0x0012` / `0x002E` / `0x002F` / `0x0038` / `0x0039` |
| 地图没怪、传送不通、地图事件不触发 | [login.py](server/login.py)、[eventos_mundo.py](server/eventos_mundo.py) | `PLANTILLAS_POR_STAGE`、`portales.json`、`eventos.json`、`transitable.py` |
| 回城、天使之翼、标记石、Angels GO | [travel_items.py](server/travel_items.py)、[seguridad_comercio.py](server/seguridad_comercio.py) | `login._ficha`、`app.py` 的 `0x0151`、`jumpmap.json`、`checkpoint` |
| 采集、生产、图纸、配方、订单 | [production_sites.py](server/production_sites.py)、[house_services.py](server/house_services.py) | `app._recolectar` / `_fabricar_receta`；`producer_orders.py`；材料、制造 XML |
| 公会、领地、农场、公会战 | [gremios.py](server/gremios.py)、[league_war.py](server/league_war.py) | `granja_liga.py`、`farm_mecanicas.py`、`territorios_liga.py`、`totem_war.py` |
| 竞技场、圣战、PvP 和赛事奖励 | [competiciones.py](server/competiciones.py)、[holy_battlefield.py](server/holy_battlefield.py) | `angel_arena.py`、`pvp_liga.py`、`competicion_premios.py` |
| 房屋、家具、舞会、佣兵、捕捉怪物 | [casas.py](server/casas.py)、[house_services.py](server/house_services.py) | `furniture_items.py`、`app.py` 的 `_casa_*`、`_intentar_captura_monstruo` |
| 卡片册与套卡奖励 | [cartas.py](server/cartas.py) | `cartas.json`、`cardsets.json`、`cuentas.guardar_cardbook` |
| 装备收藏册、收藏扩格 | [album.py](server/album.py) | `album.json`；`0x0016` 子动作 `0x32/0x33`、`0x002F` 容器 `0x34` |
| 成就、称号、排名、星辰、通行证 | [logros.py](server/logros.py)、[ranking.py](server/ranking.py) | `star_blessing.py`、`estrellas.py`、`pase.py`、`bonos.py` |
| 中文乱码、名称错、提示没翻译 | [localizacion.py](server/localizacion.py)、[mensajes_zh_cn.py](server/mensajes_zh_cn.py) | `data/localization/zh_CN.json`、当前客户端语言表、`compat_npc_cn.py` |
| F1–F6 轮放、End、守护目标 | [autocombat.lua](packaging/autocombat/autocombat.lua) | `tools/autocombat_cliente.py`、`autocombat_end.py`、`autocombat_guardian.py` |
| 后台窗口不绘制、失焦停画面 | [cliente_fondo.py](tools/cliente_fondo.py) | `tools/abrir_cliente_fondo.py`、`cliente_local.py`、后台绘制文档 |
| 登录、创建角色、存档、掉线重进 | [app.py](server/app.py)、[cuentas.py](server/cuentas.py) | `login_server.py`、`personajes.py`、`lista_personajes.py`、`login.py`、`accesos.py` |

## 2. 游戏与项目是什么

**Angels Online（天使之恋 / 天使之戀 Online）**是带有天使学园、阵营与职业成长、野外打怪、任务、生产、养宠和社交内容的 MMORPG。仓库正在保存和重建它的协议及服务端行为，配合用户已有的原版系客户端运行。

角色的主要成长路线是：创建角色 → 教学与职业选择 → 天使学园 → 毕业、选择阵营 → 城市与野外任务 → 提升人物和技能等级 → 获取装备、宠物、材料 → 副本、生产、收藏、房屋及各类活动。四个阵营相关城市为 Aurora City、Breeze Woods、Iron Castle、Dark City；不要把城市名、阵营名和存档的 `faction` 值混为同一种 ID。

| 内容组 | 包含的内容 |
| --- | --- |
| 角色成长 | 经验、等级、职业组合、36 类技能分支、技能书、技能经验、荣誉/阶级、称号、外观 |
| 战斗与探索 | 普攻、物理招式、法术、Buff/Debuff、召唤、分身、怪物 AI、Boss、掉落、复活、野外地图、副本、藏宝图 |
| 任务与 NPC | 教学、毕业、阵营、主支线、重复任务、杀怪、收集、交物品、谈话、地图触发、商人和服务 NPC |
| 物品与经济 | 背包、装备、时装、坐骑、机甲、强化、宝石、融合、银行、租赁仓格、摆摊、商城、礼包 |
| 宠物 | 宠物蛋、召唤/收回、跟随/攻击、成长、进化、饲养选择、星级、喂食、装备、融合、装备宠物、Pet Amplify |
| 生产与生活 | 采集、钓鱼、挖矿、伐木、驾驶/机械、制造、配方、订单、公会农场、房屋、家具、舞会 |
| 社交与阵营 | 组队、好友、邮件、聊天室、小游戏、公会、领地、图腾战、公会战、前哨 PvP、竞技场、圣战 |
| 收集与活动 | 卡片册、装备收藏册、星辰祝福、成就、排行榜、每日活动、学园问答、在线/登录奖励、Angel Pass、奥林匹斯 |

这是**部分还原、持续修复的本地服务端**。客户端存在某个窗口、数据库存在某个道具或任务，并不能直接证明整条流程已实现。

### 2.1 本次核对的数据规模

这些数字用于认识数据量和查找来源，不是“全部内容均可玩”的统计。

| 对象 | 当前静态数量 | 统计来源与含义 |
| --- | ---: | --- |
| 服务端 Python 文件 | 98 | `server/*.py`，含 1 个测试文件 `test_equipo_misiones.py` |
| 协议层 Python 文件 | 5 | `proto/*.py` |
| 工具目录测试文件 | 178 | `tools/test_*.py`；不表示本次运行了 178 组测试 |
| 顶层 JSON 模板 | 390 | `server/plantillas/*.json`，既有地图也有功能表 |
| 任务 | 1,506 | `misiones_completas.json` 的 `misiones`；其中 `repetibles` 668 条；数据库 `quest` 同为 1,506 行 |
| 技能分支 | 36 | `ramas.NOMBRES`；具体招式另在 `magic` 表 |
| 招式/法术定义 | 19,183 | 内容库 `magic` 行数，包括不同等级、怪物技能等 |
| 物品 ID | 83,924 | 内容库 `item`～`item9` 合并后去重 ID；并非单看 `item` 表 |
| 怪物原型 / NPC 原型 | 19,388 / 3,401 | 内容库 `monster` / `npc` 行数；不代表地图出生实体数 |
| 场景定义 | 456 | 内容库 `stage`；地图是否可进入还需检查路由、模板、实例条件 |
| 普通传送数据 | 1,148 条 | `portales.json` 的 `mapas`，涉及 305 个来源地图键；包括需要事件处理或缺信息的条目 |
| 实例地图配置 | 103 | `instancias.json` 的 `mapas` |
| 地图事件数据 | 405 个场景键 | `eventos.json` 的 `stages` |
| 宠物运行模板 | 1,808 个键 | `mascotas.json`，按外观/阶段等条目组织，不等于独立宠物种族数 |
| 宠物技能组 / 属性类型 | 164 / 23 | `petskills.json` / `petattrib.json` 的顶层键数 |
| 成就定义 | 4,443 | `logros.json` 的 `filas`；定义存在不等于事件计数全部接入 |
| 卡片 / 套卡 | 459 / 106 | `cartas.json` / `cardsets.json` 的 `filas` |

## 3. 总体结构、入口与数据流

```text
现有游戏客户端（本机主要为简体 CN 8.6.5.7）
  ├─ UI / Lua / setting/*.xml / 地图与图形资源
  └─ TCP 请求
       ↓
proto/framing.py + handshake.py + codec.py + messages.py + lzo.py
       ↓
server/session.py → server/app.py → Servidor.manejar(...)
       ├─ 登录/人物：login_server / personajes / lista_personajes / login
       ├─ 玩法模块：任务、战斗、宠物、物品、生产、社交、活动……
       ├─ 场景共享：presencia / 世界房间 / eventos_mundo
       └─ 持久化：cuentas + 各系统自己的事务/表
             ↓
        data/cuentas.db（账号、角色、系统状态）

玩法规则与静态内容
  ├─ corpus/content.db：物品、法术、怪物、NPC、任务、场景等
  ├─ server/plantillas/*.json：编译后的任务/事件/地图/各玩法模板
  └─ extracted_paks / 本地客户端 PAK：原始 XML、MPC、Lua 等证据
```

### 3.1 目录职责

| 路径 | 用途与定位方式 |
| --- | --- |
| [server/](server/) | 当前可运行的 Python 服务端与玩法模块 |
| [server/plantillas/](server/plantillas/) | `plantillas` 意为模板；地图出生表、传送、任务、对话、奖励、原始包片段等 |
| [proto/](proto/) | TCP 外层帧、加密握手、压缩与子消息编解码 |
| [corpus/](corpus/) | `content.db` 是主要静态内容库；`packets.db`、`all.db`、`igg.db`、`iggA.db` 等是其他语料/历史库，应先检查使用者 |
| [data/](data/) | 实际运行存档、备份、GM 文件队列、新闻、中文目录与翻译 |
| [extracted_paks/](extracted_paks/) | 提取的客户端资源；版本覆盖和语言目录影响读到的内容，不能任选一份同名 XML |
| [extracted_luas/](extracted_luas/) | 客户端 UI Lua 的现有使用方式、窗口编号、回调和原生 API 线索 |
| [packaging/](packaging/) | `autocombat/` Lua 插件与字节码；`zh-cn/` 启动脚本和环境自检 |
| [tools/](tools/) | 测试、抓包、分析、资源提取、数据编译、客户端安装/回滚等工具 |
| [docs/](docs/) | 协议证据、阶段性修复、功能限制和用户验收记录 |
| [skills/](skills/) | 本仓库的客户端 Lua 开发技能与参考 |
| [logs/](logs/) | 当前服务端日志、会话 JSONL、代理抓包；不要将账号/聊天内容复制进通用文档 |
| [scratch/](scratch/)、[work/](work/) | 临时研究、解包、诊断、备份与生成中间文件；先看正式代码是否已有对应实现 |
| [extracted_bgm/](extracted_bgm/) | 提取的音乐资源 |
| [快捷目录/](快捷目录/) | 本机操作入口；具体目标以 BAT/快捷方式内容为准 |

根目录还存在 `AO.db`、`content.db`、`cuentas.db`。**不能仅凭同名认定是运行数据库**：主要源码明确指向 `corpus/content.db` 和 `data/cuentas.db`。

### 3.2 运行框架模块

| 文件 | 主要责任 / 搜索锚点 |
| --- | --- |
| [app.py](server/app.py) | 约 2.2 万行；`main`、`Servidor.correr` 启动；`Servidor.cliente` 连接；`Servidor.manejar` 请求路由；同时保留大量玩法集成逻辑 |
| [session.py](server/session.py) | `Session`；`alimentar`、`parsear`、`enviar`；序号、收发、地图加载期间的消息过滤 |
| [login_server.py](server/login_server.py) | 登录服响应、世界跳转、认证字段解析 |
| [accesos.py](server/accesos.py) | `Accesos`；账号在登录→世界切换过程中的会话占用 |
| [personajes.py](server/personajes.py) | 创建请求解析、初始外观、`personaje_nuevo`、保存新角色 |
| [lista_personajes.py](server/lista_personajes.py) | 登录角色列表、账号块和角色卡片字段 |
| [login.py](server/login.py) | `Personaje`、`secuencia`、`_ficha`、`_quests`、`_barra`、`poblar`；首次入场和换图内容 |
| [presencia.py](server/presencia.py) | `entrar`、`salir`、`mover`、`clave_de_mapa`；同场景玩家、装备、宠物、召唤物的可见性与广播 |
| [cuentas.py](server/cuentas.py) | SQLite 初始化、账号验证、角色加载、各类 `guardar_*`、公会/农场数据、备份与 JSON 镜像 |
| [configuracion.py](server/configuracion.py) | 经验/金币/掉落倍率、初始设置、强化选项、客户端位置和更新端口 |
| [gm.py](server/gm.py) | GM 解析、聊天/控制台/`data/gm.txt` 队列；`parsear`、`aplicar`、`apply_app_hooks`；`app.py` 也有历史 GM 逻辑 |
| [grabador.py](server/grabador.py) | `Grabador`；服务端连接和报文记录 |
| [archivos.py](server/archivos.py) | 客户端头像文件请求、响应和保存；资源补丁另见 `parche_cliente.py` |

### 3.3 启动方式与协议定位

本机默认使用 `.venv/Scripts/python.exe` 运行 `server/app.py`。入口脚本为 [start-local.ps1](start-local.ps1)、[stop-local.ps1](stop-local.ps1)、[restart-local.ps1](restart-local.ps1)，对应根目录的启动/关闭/重启 BAT。分发包入口另在 [packaging/zh-cn/README.md](packaging/zh-cn/README.md)。

`start-local.ps1` 明确设置 `AO_CLIENT_PROTOCOL=cn-8.6.5.7`、`AO_LOCALE=zh_CN`，优先查找 `D:\天使之恋Online`。它会移除 `AO_DATOS` 环境覆盖，使用本机真实 `data/`，**不能拿它当隔离测试启动器**。

| 服务 | 本机启动脚本检查的端口 | 代码 |
| --- | --- | --- |
| 登录 | 16768 | `app.py`、`login_server.py` |
| 世界 | 16769 | `app.py`、`session.py` |
| 头像/文件服务 | 21238 | `app.py`、`archivos.py` |
| 启动器更新入口 | 2121 | `cliente_local.py` |
| HTTP 辅助/新闻 | 8280 | `cliente_local.py` |

这五个端口是启动脚本的就绪检查，并非完整监听清单：`Servidor.correr` 还会建立用于诊断客户端连接目标的 `senuelo` 邻近端口监听。审查网络暴露范围时要读该函数，不能只看 `--host`。

协议入口：[framing.py](proto/framing.py)（6 字节外层头、长度/序号/标志/校验）、[handshake.py](proto/handshake.py)（Hello 与密钥）、[codec.py](proto/codec.py)（字段/消息描述）、[messages.py](proto/messages.py)（消息注册）、[lzo.py](proto/lzo.py)（压缩）。普通 payload 中子消息为 `[LE16 sub_len][LE16 opcode][body]`；Hello 有自己的结构。

**查 opcode 必须同时注明 C2S/S2C、登录/世界阶段、子动作或容器。** 相同数字在不同方向和阶段含义不同，不能只凭旧文档的一行注释判断。

| 世界阶段 C2S | 常用定位用途 |
| --- | --- |
| `0x0004` | 移动路径、落地格事件、传送门触发 |
| `0x0005` / `0x000B` | 点击 NPC/对象；继续对话或选择选项 |
| `0x0006` | 普攻/技能施放请求 |
| `0x0012` | 物品移动 |
| `0x0016` | 通用动作；需要继续查第一个动作字节，例如收藏册、在线奖励、通行证 |
| `0x0022`～`0x0026` | 玩家摆摊 |
| `0x0027` / `0x0028` | NPC 商店购买/出售；好友模块内的同号描述要检查方向 |
| `0x002E` | 使用物品，包含大量特殊物品分流 |
| `0x002F` | 按容器分流：换技能、拆分、收藏扩格等 |
| `0x0036` / `0x0037` | 原生制造窗口请求 |
| `0x003E` / `0x015E` | 宠物命令 / 召唤或收回 |
| `0x0151` | Angels GO / Superwing |

进一步的协议证据见 [tabla_s2c.md](docs/tabla_s2c.md)、[01_HECHOS_VERIFICADOS.md](docs/01_HECHOS_VERIFICADOS.md)、[02_CODEC.md](docs/02_CODEC.md)、[03_HANDSHAKE.md](docs/03_HANDSHAKE.md)。

## 4. 任务、NPC、剧情与地图事件

### 4.1 任务并不只由一份 quest 表决定

任务由“任务元数据 + 接取条件 + NPC 对话树 + 地图事件 + 角色进度”共同驱动。中文客户端显示的任务名/文本可能来自自己的 `quest.xml` / `msg.xml`，服务端规则与内部英文名称则来自另一组已提取数据。

| 层次 | 代码 / 数据 | 关键内容 |
| --- | --- | --- |
| 任务状态机 | [misiones.py](server/misiones.py) | `info_mision`、`misiones_disponibles_npc`、`aceptar_mision`、`avanzar_paso`、`completar_mision`、`abandonar_mision` |
| 杀怪、收集、交付 | 同上 | `registrar_baja_monstruo`、`verificar_botin_mision`、`verificar_progreso_recoleccion`、`verificar_entrega_items`、`interactuar_npc` |
| 隐藏任务物品/计数 | 同上 | `slot_oculto_para_item`、`obtener_token_mision`、`fijar_token_mision`、`refrescar_tokens_mision`；不要直接当普通背包物品删掉 |
| NPC 对话包与任务选项 | [dialogos.py](server/dialogos.py) | `info_npc`、`armar_linea`、`propio`、`respuesta_a`、`info_flujo_mision`、`guion_de_mision` |
| 地图对话树 | [dialogos_mapa.py](server/dialogos_mapa.py) | `raiz_del_npc`、`raiz_de_mision`、`resolver_selector_de_mision`、`arbol_de_mision_para`；按场景和状态选分支 |
| 事件解释器 | [eventos.py](server/eventos.py) | `Contexto`、`evaluar`、`traducir`、`ejecutar`；把原始条件/动作转为规则 |
| 事件接到世界状态 | [eventos_mundo.py](server/eventos_mundo.py) | `ContextoSesion`、`EstadoDeMapa`、`al_pisar`、`al_pulsar`、`al_morir_monstruo`、`pendientes` |
| 主循环集成 | [app.py](server/app.py) | `_recorrer_dialogo_mapa`、`_procesar_muerte_monstruo`、`_entregar_botin_mision`、`_pasos_tras_botin`、`_eventos_al_pisar`、`_eventos_al_aterrizar` |
| 奖励与保存 | [cuentas.py](server/cuentas.py)、[clases.py](server/clases.py) | `guardar_quests`、`guardar_quest_kills`、`guardar_tutorial`、`guardar_faccion`；物品/金币/经验还走各自保存路径 |

核心数据在 [server/plantillas/](server/plantillas/)：

| 文件 | 组织方式 / 用途 |
| --- | --- |
| [misiones_completas.json](server/plantillas/misiones_completas.json) | `misiones["任务ID"]`；含 `nombre`、`tipo`、`stage_id`、`npc_inicio`、`pasos`、`recompensa`；还含 `npc_inicio` / `npc_pasos` / `cacerias` / `recolecciones` / `repetibles` 索引 |
| [requisitos_misiones.json](server/plantillas/requisitos_misiones.json) | 从对话与任务表提取的接取/推进条件 |
| [misiones.json](server/plantillas/misiones.json) | 旧任务模板/兼容数据；修改前查具体读取路径 |
| [tutorial.json](server/plantillas/tutorial.json)、[dialogos_guide_palace.json](server/plantillas/dialogos_guide_palace.json) | 教学与引导殿堂对话 |
| [dialogos_mapa.json](server/plantillas/dialogos_mapa.json)、[dialogos_sp.json](server/plantillas/dialogos_sp.json) | 地图对话树与特殊 NPC 对话树 |
| [dialogos_npc.json](server/plantillas/dialogos_npc.json)、[npc_por_mapa.json](server/plantillas/npc_por_mapa.json) | NPC 对话信息与地图放置；不要和运行实体 ID 混用 |
| [eventos.json](server/plantillas/eventos.json) | `acciones`、`condiciones`、`stages`；地图/副本的条件动作数据 |

生成工具：[compilar_misiones.py](tools/compilar_misiones.py)、[requisitos_misiones.py](tools/requisitos_misiones.py)、[propagar_dialogos_mapa.py](tools/propagar_dialogos_mapa.py)、[propagar_eventos.py](tools/propagar_eventos.py)、[eventos_del_cliente.py](tools/eventos_del_cliente.py)。其中一些脚本固定读 `update26/setting/eng/` 等旧路径；**重新生成前确认输入版本、输出差异和本地修正**，否则可能覆盖近期修复。

### 4.2 常见任务问题的定位顺序

1. 用任务 ID 查 `misiones_completas.json`，确认当前步骤、目标地图/NPC、所需物品与奖励。
2. 用 `misiones.info_mision`、`estado_mision`、`obtener_paso_actual` 的实现理解进度，勿直接把任务完成标记猜成某个步骤数字。
3. 找 NPC 的 **stage + entity_id + npc_type**，再追 `dialogos_mapa` 的树与 `dialogos.info_flujo_mision`。同名 NPC 不保证是同一个对象。
4. 若“杀够了不完成”，追怪物死亡 → 组队分配 → 任务计数/掉落 → 步骤检查 → 保存；相关锚点是 `app._repartir_muerte`、`misiones.registrar_baja_monstruo`。
5. 若“换图、踩点、开门才推进”，查 `eventos_mundo`，不要仅修改文字匹配。
6. 若“已完成却重登丢失”，查 `cuentas` 的保存字段和登录恢复，不要重复发奖励掩盖状态错误。

重点案例：任务 103（选择国家）对应 `completar_eleccion_de_pais` / `reparar_eleccion_de_pais`；影刃相关 ID 修复见第 5 节。测试入口：[test_quest_dialogues_cn.py](tools/test_quest_dialogues_cn.py)、[test_quest_103_eleccion_faccion.py](tools/test_quest_103_eleccion_faccion.py)、[test_flujo_npc_misiones.py](tools/test_flujo_npc_misiones.py)、[test_equipo_misiones.py](server/test_equipo_misiones.py)、[test_eventos_mundo.py](tools/test_eventos_mundo.py)。

阅读补充：[NPC 对话分析](docs/guia_analisis_dialogos_npcs.md)、[任务怪物修复](docs/guia_reparar_mobs_misiones.md)、[中文 NPC 对话](docs/CN_NPC_DIALOG_2026-11-23.md)、[CN NPC 崩溃](docs/CN_NPC_CRASH_2026-11-20.md)。

## 5. 职业、技能、战斗、怪物与召唤

### 5.1 三种不同的“技能”

| 概念 | 角色/数据字段 | 主要代码 |
| --- | --- | --- |
| 技能分支：剑术、生命、采集等 | `habilidades = [(skill_id, level, exp), ...]`；卸下的分支进度在 `banco_habilidades` | `ramas.py`、`skills.py`、`clases.py` |
| 可施放招式/法术 | `hechizos_aprendidos`、`magic` 表、快捷栏 `barra` | `skills.info_pergamino`、`clases.otorgar_hechizos`、`combate.datos_magia`、`app.py` |
| 宠物自己的技能 | 宠物模板和 `petskills.json` | `mascotas.skills_de`、宠物 AI / 连击路径 |

职业 `class_id` 根据装备的技能分支组合计算，不是只由武器决定。主入口是 `skills.calcular_class_id`、`puntos_de_clase`，客户端 `skill.xml` 提供职业点数规则。

### 5.2 36 个技能分支

ID 和英文名以 [ramas.py](server/ramas.py) 为准；中文为检索用释义，最终显示名看当前客户端 `skill.xml`。

| ID | 分支 | ID | 分支 | ID | 分支 |
| --- | --- | --- | --- | --- | --- |
| 1 | 生命 Life | 13 | 格斗 Grapple | 25 | 驾驶 Drive |
| 2 | 死灵 Wraith | 14 | 盾防 Shield | 26 | 武器制造 Weapon |
| 3 | 混乱 Chaos | 15 | 蓄劲 Reserve | 27 | 防具制造 Armor |
| 4 | 大地 Earth | 16 | 巧手 Finesse | 28 | 裁缝 Sew |
| 5 | 吟咒 Curse | 17 | 弓箭 Longbow | 29 | 工艺 Technics |
| 6 | 冥想 Meditate | 18 | 狙击 Snipe | 30 | 影刃 ShadowBlade |
| 7 | 魔导 Hit | 19 | 鹰眼 Eagle Eye | 31 | 烹饪 Cook |
| 8 | 法杖 Staff Hit | 20 | 采集 Collect | 32 | 轻装 Mantle |
| 9 | 剑术 Sword | 21 | 钓鱼 Fishing | 33 | 重装 Garment |
| 10 | 斧锤 Axe | 22 | 挖矿 Dig | 34 | 法袍 Vestment |
| 11 | 枪术 Spear | 23 | 伐木 Lumber | 35 | 幻化 Avatar |
| 12 | 强身 Enhance | 24 | 机械 Mechanism | 36 | 奇袭 Assault |

**影刃是 30，轻装是 32。** 当前仓库已经修正旧混淆，不要重新做 30↔32 存档交换。当前人物/技能全局上限常量在 `combate.NIVEL_MAXIMO = 481`；分支允许等级还要看 `ramas.tope_nivel`，其中生产分支有角色等级 +11 的上限规则，并受全局上限约束。

技能槽数量、额外槽的开放和等级规则查 `skills.ranuras_de_habilidad`、`ranura_que_se_abre`、`completar_ranuras_extra`；Aliua 的 Supreme Power 另见 [supremo.py](server/supremo.py)，不能把 PLV 显示变化当成实际角色升级或自动新增槽。

### 5.3 各模块负责什么

| 文件 | 主要责任 / 锚点 |
| --- | --- |
| [skills.py](server/skills.py) | 分支与招式映射、初始/已装备分支技能、技能书解析、技能槽、职业计算；`skill_de_magia`、`info_pergamino` |
| [clases.py](server/clases.py) | 选职业、初始装备/招式、技能树包、经验归属；`hechizos_iniciales`、`skills_que_suben`、`arbol`；也承担通用消息/聊天包构造 |
| [combate.py](server/combate.py) | `datos_magia`、`arma_valida`、`bloqueado_por_control`、`calcular_cast_time`、`cadencia_ataque`、`dano_recibido`、`Monstruo`、经验曲线、掉落与效果包 |
| [inventario.py](server/inventario.py) | `stats`、`bonos_de_habilidades`、`bonos_de_equipo`、`vida_maxima`、`mana_maximo`；装备和被动贡献属性 |
| [app.py](server/app.py) | `0x0006` 完整施放路径、目标与范围、消耗/冷却、命中、效果落地；`_aplicar_efectos`、`_procesar_triggers_buffs`、`_ejecutar_proc_subhechizo` |
| [taiwan_skills.py](server/taiwan_skills.py) | TW 高等级技能的子法术/触发逻辑；`Lanzamiento`、`execute`、`lanzar`；并非所有技能的总入口 |
| [desplazamientos.py](server/desplazamientos.py) | 地面目标位移招式、落点和过期移动检查；`lanzar`、`reubicar` |
| [invocaciones.py](server/invocaciones.py) | 召唤施法、到达效果、实体发布分阶段处理 |
| [invocaciones_pvp.py](server/invocaciones_pvp.py) | 召唤物参与 PvP 的目标和攻击循环 |
| [avatar_clones.py](server/avatar_clones.py) | 幻化分身、寿命、替身/吸收、生成与攻击；与普通宠物分开 |
| [pvp_liga.py](server/pvp_liga.py) | PvP 允许条件、伤害、减伤和击杀统计；调用各赛事/战区规则 |
| [supremo.py](server/supremo.py) | Supreme Power / Aliua 的状态、对话、授予；`app._aliua_*` 负责集成 |

怪物原型在 `corpus/content.db: monster`，每张图摆放在哪由地图模板的 `spawns` 等字段决定。怪物 AI 与宠物/召唤物推进仍有不少逻辑位于 `app.Servidor._patrulla_lyceum`，函数名带 Lyceum 不代表仅处理学园。死亡流程以 `app._procesar_muerte_monstruo` 为中心，连到经验、掉落、任务、成就、通行证和活动。

掉落查 `combate.botin` / `botin_items`，以及 [drops_monstruos.json](server/plantillas/drops_monstruos.json)、[oro_monstruos.json](server/plantillas/oro_monstruos.json)、内容库 `drop_table`。礼包掉落另由 `bolsas.py` 处理。

测试入口：[test_skills_and_buffs.py](tools/test_skills_and_buffs.py)、[test_shadowblade_branches.py](tools/test_shadowblade_branches.py)、[test_shadowblade_runtime.py](tools/test_shadowblade_runtime.py)、[test_taiwan_skills.py](tools/test_taiwan_skills.py)、[test_summon_cast.py](tools/test_summon_cast.py)、[test_dano_y_regen.py](tools/test_dano_y_regen.py)、[test_drops.py](tools/test_drops.py)。专题：[影刃分支修复](docs/SHADOWBLADE_BRANCH_FIX_2026-11-20.md)、[Buff 与碰撞](docs/BUFFS_MP_Y_COLISIONES_2026-10-21.md)、[Aliua 技能槽](docs/ALIUA_SIN_RANURAS_EXTRA_2026-10-21.md)。

## 6. 宠物完整定位

### 6.1 宠物数据的分工

| 文件 / 字段 | 含义 |
| --- | --- |
| [mascotas.json](server/plantillas/mascotas.json) | 运行时宠物模板；如 `sprite`、`tipo`、`nombre`、`clase`、`etapa`、`exp_tipo`、`rama1`、`rama2`、速度等 |
| [petattrib.json](server/plantillas/petattrib.json) | 按宠物属性类型与等级查基础数值；内容库另有原始 `petattrib` 表 |
| [petskills.json](server/plantillas/petskills.json) | 宠物技能组对应的法术 ID 列表 |
| [pet_star.json](server/plantillas/pet_star.json) | 星级相关数据 |
| [crianza.json](server/plantillas/crianza.json) | 饲养/性格分支问答和成长选择 |
| [level_curves.json](server/plantillas/level_curves.json)、[exp_mascota.json](server/plantillas/exp_mascota.json) | 宠物经验相关数据；实际取哪条曲线以 `mascotas.cargar_tablas_exp` 为准 |
| [mascotas_nombres_zh.json](server/plantillas/mascotas_nombres_zh.json) | 中文宠物名映射；`nombre_mostrado` / `abreviar_nombre_pet` 还处理显示长度 |
| [pets.json](server/plantillas/pets.json) | 另一份提取数据，含 `pets` / `skills` / `por_sprite`；不能把它的数量或键当成 `mascotas.json` 的同义统计 |
| `Personaje.mascota` / `mascotas` | 当前宠物状态 / 按物品槽位关联的所有宠物状态；保存走 `cuentas.guardar_mascota` |

宠物的物品 ID、外观 `sprite`、世界 `entity_id`、宠物属性类型和技能组 ID 含义不同。先查 `inventario.datos_mascota`、`mascotas.ficha_de_sprite` / `entidad_mundo`，再定位规则。

### 6.2 生命周期与各功能入口

| 功能 | 代码位置 / 搜索词 |
| --- | --- |
| 宠物蛋/新生宠物 | `inventario.es_mascota`、`datos_mascota` → `mascotas.recien_nacida`、`entrada` |
| 面板、属性、HP 与伤害换算 | `mascotas.leer`、`armar`、`stats_de`、`totales`、`hp_max_eff`、`hp_eff`、`dano_a_base`、`defensa_efectiva`、`defensas_elementales` |
| 召唤、收回、命令 | `app._pet_alternar`；C2S `0x015E`、`0x003E`；`mascotas.paquete_orden` |
| 跟随、追击、战斗、换图同步 | `app.Servidor._patrulla_lyceum`、`combate.paso_mascota` / `tramo_mascota`、`presencia.notificar_mascota_*` |
| 宠物连击 | [pet_combos.py](server/pet_combos.py)：`programar_subgolpes`；不会直接决定玩家连击 |
| 经验、等级、回复、证书 | `mascotas.dar_exp`、`exp_para_subir`、`regenerar`、`aplicar_certificado`；`app._pet_subir` |
| 进化、分支、饲养问答 | `mascotas.evolucionar`、`crianza_necesaria`、`criar`、`responder_crianza`、`rama_por_crianza` |
| 星级、随机增量、强化喂食 | `mascotas.calcular_estrellas_total`、`sortear_bonos`、`subir_estrella`、`mejorar_mascota`、`alimentar`；也查 `mejoras.py` |
| 宠物药水、亲密、复活护符 | `inventario.uso_en_mascota` / `intimidad_sobre_mascota`、`mascotas.poner_buff_objeto`、`app._amuleto_mascota` |
| 给宠物穿装备 | `app._pet_equipo_guardar` / `_pet_equipo_cargar` / `_pet_equipo_cambiar`；`inventario.bonos_equipo_mascota` |
| 把宠物装备给人物 | [pet_equipment.py](server/pet_equipment.py)：`error_equipar`、`bonos`；人物 Gear **558 槽**，与宠物自己的装备不同 |
| Pet Amplify 强化栏 | [amplify.py](server/amplify.py)：`Estado`、`es_ranura`、`coste`、`paquete`；`app._amplify_*`；相关槽位 **559～598** |
| 宠物融合、外形融合 | [fusion.py](server/fusion.py)：`_fusion_mascota`、`exito_mascota`、`resultado_forma`、`aceptar_forma`、`aplicar_forma` |
| 房屋训练/展示、捕捉怪物 | `casas.py`、`house_services.py`、`app._casa_abrir_pets` / `_casa_tick_monstruos` / `_intentar_captura_monstruo`；是相邻系统，不能直接当普通宠物进化处理 |

**普通宠物、死灵召唤物、幻化分身、房屋佣兵和捕捉怪物分别有不同状态和行为入口。** 修复一种对象时要确认另一种是否共用底层属性/广播函数。

测试入口：[test_pet_progression.py](tools/test_pet_progression.py)、[test_pet_release_regressions.py](tools/test_pet_release_regressions.py)、[test_pet_equipment.py](tools/test_pet_equipment.py)、[test_pet_equipment_stats.py](tools/test_pet_equipment_stats.py)、[test_pet_combos.py](tools/test_pet_combos.py)、[test_mascotas_nombres_zh.py](tools/test_mascotas_nombres_zh.py)、[test_captured_pets.py](tools/test_captured_pets.py)。

证据与限制：[宠物交付范围](docs/ENTREGA_PETS_2026-10-21.md)、[星级审计](docs/PETS_ESTRELLAS_AUDITORIA_2026-10-21.md)、[装备与成长](docs/PET_EQUIP_Y_CRECIMIENTO_2026-10-21.md)。部分融合成功率、强化系数仍含项目兼容公式，不能按存在实现就宣称等同官服。

## 7. 物品、装备、经济与生产

### 7.1 物品与经济

| 模块 | 内容 / 入口 | 数据与关联 |
| --- | --- | --- |
| [inventario.py](server/inventario.py) | 物品槽位、实例、堆叠、装备资格、属性、绑定、时效、耐久、重量、银行包；`movimiento`、`es_ranura_valida`、`puede_equipar`、`stats`、`fila_item` | `item`～`item9`，`inventario.json`、`inventario_inicial.json`、`gemas.json` |
| [app.py](server/app.py) | `_meter`、`_sacar`、`_refrescar`、`_guardar_bolsa`；购买、出售、物品使用、银行租赁与玩家摆摊 | `cuentas.py`；C2S `0x0027/28`、`0x002E`、`0x0038/39`、`0x0022..26` |
| [mejoras.py](server/mejoras.py) | 强化、随机绿字、打孔、镶嵌/拆宝石；`aplicar`、`perforar`、`engarzar`、`sacar_gema`、`tirar_verde` | `verdes.json`、`gemas.json`；扩展属性保存在角色 `mejoras` |
| [fusion.py](server/fusion.py) | 装备、消耗品、宠物融合；`procesar`、`_fusion_equipo`、`_fusion_consumible` | 客户端融合相关 XML，由模块加载 |
| [bolsas.py](server/bolsas.py) | 礼包、幸运袋、蛋、礼物、部分消耗品 Buff；`es_bolsa`、`abrir`、`buff_de` | `drops_bolsas.json`、物品说明与内容表 |
| [item_mall.py](server/item_mall.py) | AG 商城、账户级余额、购买/赠送、商城仓库；`comprar`、`retirar`、`procesar` | `item_mall.json`；独立交易/发货状态 |
| [recent_mall.py](server/recent_mall.py) | 较新礼包、兑换券、相关 NPC/摆摊卡服务；`canjear`、`usar` | `recent_mall.json`、`tw_exchanges.json` |
| [tarjetas_puesto.py](server/tarjetas_puesto.py) | 摆摊卡回调代数，避免重登后旧回调作用于新角色对象 | `registrar`、`vigente`；摆摊主体在 `app.py` |
| [seguridad_comercio.py](server/seguridad_comercio.py) | CN 角色包兼容、交易密码请求兼容、标记石/重生点字段 | `ajustar_ficha`、`actualizar_checkpoint`、`procesar`；文件名不能覆盖它当前所有职责 |

人物有独立的 `inventario`（槽→物品）、`cantidades`（槽→数量）、`instancias`（物品实例标识）和 `mejoras`（扩展属性），不要只改一个字典。出售、移动、拆分中有些请求传的是 **8 字节物品实例**，并非槽号或物品 ID。

槽位应查 `inventario.es_ranura_valida`、`ranura_equipo_de`、`ranuras_posibles` 和相关子系统常量。旧架构文档中的装备栏位置与当前代码存在差异，不宜复制旧槽位表作为实现依据。已明确的专用槽：装备宠 558、Amplify 559～598、聊天泡泡装备 616、泡泡库存 617～666；背包从 20 起，扩展栏须按当前规则检查。

道具查询使用 [items.zh-CN.html](data/localization/items.zh-CN.html) / [items.zh-CN.json](data/localization/items.zh-CN.json)。生成器 [build_item_catalog_zh_cn.py](tools/build_item_catalog_zh_cn.py) 以**当前简体客户端 `setting/gb/item*.xml`**为名称/说明等主数据，内容库用于英文对照及补旧 ID；图标由 [shp_icon.py](tools/shp_icon.py) 解码。不要把旧根目录 `items.html` 的数量或名称直接当当前目录。

相关测试：[test_extended_inventory_slots.py](tools/test_extended_inventory_slots.py)、[test_banco_alquiler.py](tools/test_banco_alquiler.py)、[test_item_mall.py](tools/test_item_mall.py)、[test_bolsas.py](tools/test_bolsas.py)、[test_item_catalog_zh_cn.py](tools/test_item_catalog_zh_cn.py)。专题：[银行租赁修复](docs/BANCO_ALQUILER_FIX_2026-11-22.md)、[商城抓取](docs/CN_MALL_CAPTURE_2026-11-22.md)、[GM 发物品](GM_ITEM_COMMAND_FOR_AI.md)。

### 7.2 生产、资源与配方

| 文件 | 职责 / 锚点 |
| --- | --- |
| [app.py](server/app.py) | `_herramienta_para`、`_recolectar`、`_sacar_de_veta`、`_parar_recoleccion`；采集工具/机甲、技能与资源数量；`_fabricar_receta` 接入制造 |
| [production_sites.py](server/production_sites.py) | 配方学习、制造设施、距离/场地校验、材料和成品事务；`use_plan`、`open_station`、`context`、`craft` |
| [house_services.py](server/house_services.py) | 原始 XML 读取、配方/资源/订单内容；`xml_rows`、`recipe`、`resource_for`、`producer_order_plan` |
| [gathering_nodes.py](server/gathering_nodes.py) | 资源耗尽与恢复后，对同场景玩家同步显隐；`depleted`、`hidden`、`scene` |
| [gathering_rewards.py](server/gathering_rewards.py) | 采集得到生产订单的池和概率；`pool`、`roll`；包含本地规则 |
| [producer_orders.py](server/producer_orders.py) | 订单交付数量与奖励进度计算；`reward_progress`、`apply_delivery` |

材料表见 [materiales.json](server/plantillas/materiales.json)，地图资源在各地图模板的 `recursos` 等字段中。配方来源还包括客户端制造/兑换/图纸相关 XML；具体名称以 `house_services` 与 `production_sites` 调用为准。

生产跨越“技能→工具/机甲→资源节点→材料→配方→设施→成品→经验/保存”。只改产物表无法解决未学配方、设施距离或材料扣除问题。

测试：[test_producers.py](tools/test_producers.py)、[test_producer_orders.py](tools/test_producer_orders.py)、[test_gathering_lifecycle.py](tools/test_gathering_lifecycle.py)、[test_recipe_books_cn.py](tools/test_recipe_books_cn.py)。文档：[配方书](docs/CN_RECIPE_BOOKS_2026-11-21.md)、[生产与好友修正](docs/PRODUCTION_FRIENDS_WOLAY_2026-10-25.md)、[采集/梦魇/广播](docs/GATHERING_NIGHTMARE_LOVE_2026-10-26.md)。

## 8. 地图、实例、传送与探索

| 模块 / 数据 | 内容与关键入口 |
| --- | --- |
| [login.py](server/login.py) | `PLANTILLAS_POR_STAGE` 是场景→地图 JSON 的主索引；`poblar`、`spawn_de`、`_npc_spawn`、`_monster_spawn`、`objeto_de_mapa` 生成可见内容 |
| [app.py](server/app.py) | `MAPAS_APARTE`、`mapas_poblados` 补充特殊地图；`_monstruos_de`、`_sala_para`、`_sala_de`、`_entrar_en_sala` 组织世界房间 |
| [presencia.py](server/presencia.py) | `clave_de_mapa` 将场景与并行空间隔离；不是同一个 `stage` 就必然互相可见 |
| [transitable.py](server/transitable.py) | 地图碰撞、线段与路径；`se_pisa`、`linea_libre`、`paso_hacia`、`camino`；读取 `transitable.bin` |
| [eventos_mundo.py](server/eventos_mundo.py) | `grupo_de_instancia`、`corrida_de`、`estado_de`；任务、组队实例与地图状态 |
| [portales.json](server/plantillas/portales.json) | 地面旋风门、目的地、菜单和特殊标记；运行查门在 `app._portal_en` / `_viajar_por_portal` |
| [instancias.json](server/plantillas/instancias.json) | 地图实例配置；并行/权限还需查使用者 |
| [travel_items.py](server/travel_items.py) | 城市卷轴、记录点和队伍旅行书；`usar`、`pulsar`；和原生 NPC 传送分开 |
| [jumpmap.json](server/plantillas/jumpmap.json)、[angels_go.json](server/plantillas/angels_go.json) | Angels GO / Superwing 的目的地数据；`app._angels_go` 和 C2S `0x0151` |
| [mapa_tesoro.py](server/mapa_tesoro.py)、[tesoros.py](server/tesoros.py) | 藏宝图碎片、图鉴页、随机藏宝点、私人宝箱；`usar_pieza`、`al_llegar`、`pulsar`、`borrar`；`mapas_tesoro.json` |
| [nightmare_cave.py](server/nightmare_cave.py) | 梦魇洞穴 NPC、付费通行与 Dream Piece；`before_dialogue`、`choose`、`created` |
| [olympus.py](server/olympus.py) | 奥林匹斯分层波次、私人挑战、成绩排行；`generar`、`registrar`、`clasificacion`；`olympus_tower.json` |

常见场景定位样例：

| 地图/内容 | 数据文件与附加代码 |
| --- | --- |
| 天使学园，stage 41 | [lyceum.json](server/plantillas/lyceum.json)、`lyceum_services.py`、教学/毕业分支 |
| 教学与毕业 | [training_palace.json](server/plantillas/training_palace.json)、[graduation_palace.json](server/plantillas/graduation_palace.json)、`tutorial.json` |
| 四城 | [aurora_city.json](server/plantillas/aurora_city.json)、[breeze_woods.json](server/plantillas/breeze_woods.json)、[iron_castle.json](server/plantillas/iron_castle.json)、[dark_city.json](server/plantillas/dark_city.json) |
| Devil Kitchen / Magic Kichen Path | [magic_kichen_path.json](server/plantillas/magic_kichen_path.json) 及 `_2` / `_3`；文件名原本拼作 `kichen`；查任务 611 与地图事件 |
| Gulp Room | [gulp_room.json](server/plantillas/gulp_room.json) 及 `_2` / `_3` / `_4`；门、迷宫和 Boss 条件在事件与 `app.py` |
| 梦魇洞穴，stage 61 | [nightmare_cave.json](server/plantillas/nightmare_cave.json)、`nightmare_cave.py` |
| 公会农场，stage 501 | [league_farm.json](server/plantillas/league_farm.json)、`granja_liga.py`、`farm_mecanicas.py` |
| 圣战，stage 112 | [holy_battlefield.json](server/plantillas/holy_battlefield.json)、`holy_battlefield.py` |
| 领地区域 | `territory_area_1.json`～`territory_area_4.json`、`territorios_liga.py` |

新增地图不能只写 `stage` 表：还需检查地图模板注册、出生对象、AI 载入、碰撞、门、事件及实例规则。`portales.json` 的旧 `desactivado` 标记不必然是当前运行开关，应读 `_portal_en` 的实际判断。

工具：[poblar_mapa.py](tools/poblar_mapa.py)、[poblar_del_cliente.py](tools/poblar_del_cliente.py)、[mapa_del_cliente.py](tools/mapa_del_cliente.py)、[instancias_de_stage.py](tools/instancias_de_stage.py)、[cobertura_mapa.py](tools/cobertura_mapa.py)。这些含生成/写入工具，先看参数和来源再使用。

测试：[test_map_loading.py](tools/test_map_loading.py)、[test_portales_con_evento.py](tools/test_portales_con_evento.py)、[test_instancias_mecanicas.py](tools/test_instancias_mecanicas.py)、[test_gulp_room.py](tools/test_gulp_room.py)、[test_travel_items.py](tools/test_travel_items.py)、[test_checkpoint_cn.py](tools/test_checkpoint_cn.py)、[test_angels_go_cn.py](tools/test_angels_go_cn.py)。专题：[标记石](docs/CN_MARK_STONE_2026-11-21.md)、[天使之翼重生点](docs/CN_ANGEL_WINGS_CHECKPOINT_2026-11-25.md)、[Angels GO](docs/CN_ANGELS_GO_2026-11-21.md)。

## 9. 社交、公会、战争、生活与活动

### 9.1 组队、好友、邮件与聊天

| 文件 | 玩法 / 锚点 |
| --- | --- |
| [equipos.py](server/equipos.py) | 组队邀请、接受、退出、踢人、转队长、成员状态；`grupo_de`、`invitar`、`aceptar`、`accion`；西文 `equipo` 也可指装备，注意上下文 |
| [amigos.py](server/amigos.py) | 好友同意、互相关系、在线状态、名单同步；`sincronizar`、`procesar` |
| [correo.py](server/correo.py) | 原生文字邮件与邮箱所有权校验；`loaded`、`procesar` |
| [chatrooms.py](server/chatrooms.py) | 公共聊天室、私聊群、成员/房主、断线清理；`Room`、`procesar`、`desconectar` |
| [chat_filtros.py](server/chat_filtros.py) | 按角色/聊天标签保存过滤掩码；`guardar`、`paquetes` |
| [social_state.py](server/social_state.py) | `loaded`：地图加载完成后恢复社交 UI 状态 |
| [love_broadcasting.py](server/love_broadcasting.py) | 爱心广播道具与原生窗口请求；C2S `0x004D` |
| [minigames.py](server/minigames.py)、[minigame_rules.py](server/minigame_rules.py) | 五子棋、黑白棋、Bingo、牌类小游戏；房间/回合、落子与牌型规则 |

公共/私聊/队伍/公会等消息包构造还在 `clases.chat_*`，世界聊天入口在 `app.Servidor._procesar_chat_mundo`。不能看到 `clases.py` 就认定文件只处理职业。

### 9.2 公会、领地、农场与 PvP

| 文件 | 玩法 / 锚点 | 关联 |
| --- | --- | --- |
| [gremios.py](server/gremios.py) | 公会创建、邀请、成员/权限、贡献、公告、银行；`procesar_crear_gremio`、`procesar_comando_gremio` | `cuentas.db_*gremio*`、`app._banco_liga_*` |
| [granja_liga.py](server/granja_liga.py) | 公会农场进入、并行空间、返回点、地块、作物展示和种植 | `league_farm.json`、`cuentas` 的农场数据 |
| [farm_mecanicas.py](server/farm_mecanicas.py) | 浇水、施肥、收获、配额、成长、害虫与奖励；`accion`、`recompensa`、`programar_cultivo` | `crops.xml`、农场状态 |
| [territorios_liga.py](server/territorios_liga.py) | 占领领地对应的区域、并行空间、权限和出口 | `autorizado`、`clave`、`sala` |
| [totem_war.py](server/totem_war.py) | 阵营图腾战、领地归属、图腾等级/供奉、战争时钟；`iniciar`、`capturado`、`terminar`、`reloj` | `ofrendas_totem.json`、公会/领地持久化 |
| [league_war.py](server/league_war.py) | 独立公会战报名、匹配、房间、积分、奖励、佣兵/机器人；`register`、`enter`、`finish`、`redeem` | `league_war.json`，含本地平衡配置 |
| [outpost_pvp.py](server/outpost_pvp.py) | 47/48 前哨地图常驻阵营 PvP、原生门；非定时比赛奖励系统 | `al_entrar`、`resolver_portal` |
| [pvp_liga.py](server/pvp_liga.py) | 各战区共用的攻击许可、目标、伤害与击杀转发 | `permitido`、`dano_pvp`、`atacar`、`_contar_baja` |

**图腾战、公会战、圣战、竞技场、前哨 PvP 是不同系统**。相似地图或阵营标记不能用来复用整套比赛状态；先明确是哪一种模式。

### 9.3 竞技场与圣战

| 文件 | 职责 |
| --- | --- |
| [competiciones.py](server/competiciones.py) | 轮次、报名/收费、传送、隔离、死亡/结束、通行证、日程、GM；`entrada`、`antes_de_viajar`、`baja`、`terminar`、`cron` |
| [angel_arena.py](server/angel_arena.py) | 淘汰赛等待、准备、轮次推进；`tick`、`esperando`、`abrir_menu` |
| [holy_battlefield.py](server/holy_battlefield.py) | 圣战两队、建筑、城门、矿点、水晶、携带者、碰撞、聊天；`construir`、`tick_cristales`、`bloquear_paso` |
| [competicion_dialogos.py](server/competicion_dialogos.py) | 赛事 NPC 原生对话与服务端报名事务 |
| [competicion_identidad.py](server/competicion_identidad.py) | 在旧非全局唯一 `char_id` 条件下安全匹配账户角色 |
| [competicion_logros.py](server/competicion_logros.py) | 比赛成就、每轮去重、计数和发布 |
| [competicion_premios.py](server/competicion_premios.py) | 奖励配置、选择、准备、事务发放、重复领取防护 |
| [arena_premios_compat.py](server/arena_premios_compat.py) | 401+ 竞技场临时兼容奖励；不能当官方高等级奖励表 |

主配置：[competiciones_config.json](server/plantillas/competiciones_config.json)。当前静态值 `modo_pruebas=true`；正式自动赛事和完整官方奖励仍有限制。Holy 自定义经验和 Arena 兼容奖励存在，不等于完全没有奖励，也不等于官方流程完整。

### 9.4 房屋、家具、收藏与星辰

| 文件 | 玩法 / 锚点 | 数据 |
| --- | --- | --- |
| [casas.py](server/casas.py) | 房屋所有权、室外放置、装修布局、宠物/怪物槽、投票/排行榜、回收；`CasaData`、`obtener_o_crear_casa`、`parse_save_layout` | `casas.json`、城市与房屋地图模板 |
| [house_services.py](server/house_services.py) | 家具/房屋周边的原始表、佣兵、怪物蛋、捕捉概率、清洁、祝福、制作 | 客户端 XML；`mercenaries`、`capture_chance`、`blessing_profile` |
| [furniture_items.py](server/furniture_items.py) | 家具作为可交易背包物品，到登记装修时再消费；`plan_layout`、`usar`、`protegido` | 关联 `casas.py` 和物品事务 |
| [app.py](server/app.py) | `_casa_*`；房屋进出/制作/清洁/宠物/佣兵；`_activar_baile_casa`、`_secuencia_baile` 为舞会 | 房屋与库存共同保存路径 |
| [cartas.py](server/cartas.py) | **卡片册 Alt+C**：登记卡片、套卡条件和奖励；`registrar`、`canjear` | `cartas.json`、`cardsets.json` |
| [album.py](server/album.py) | **装备收藏册 Ctrl+B**：装备收藏、分类、扩格、积分/增益；`registrar`、`expandir`、`bonos` | `album.json` |
| [estrellas.py](server/estrellas.py) | 星辰卡片静态定义、加成、升级成本 | `estrellas.json` |
| [star_blessing.py](server/star_blessing.py) | 星辰祝福运行状态、抽取、Auto Divine、矩阵/仓储移动、Bingo、兑换；`accion`、`exchange` | `star_blessing.json`、角色 `star_blessing` |
| [logros.py](server/logros.py) | 成就规则、计数、授予、称号、声望与排名成就；`medir`、`comprobar`、`otorgar` | `logros.json`；`app._logros_*` 集成 |
| [ranking.py](server/ranking.py) | 城市 Rank List，人物/公会/活动分类排行榜 | `lista`、`paquete`、`respuesta` |

### 9.5 每日、签到、问答与通行证

| 文件 | 玩法 / 锚点 | 数据 |
| --- | --- | --- |
| [daily_events.py](server/daily_events.py) | 每日活动日历、等级组、报名、房间、波次、宝箱、PvP、结算；`iniciar_evento`、`entrar`、`cron` | `daily_schedule.json`、`daily_*.json` |
| [daily_experience.py](server/daily_experience.py) | 每日活动中的周期人物经验/技能经验奖励 | `tick`；与普通杀怪倍率不同 |
| [elementary.py](server/elementary.py) | 天使小学问答、报名、题目、答案、成绩、奖励；`start`、`enter`、`claim`、`cron` | `elementary.json` |
| [elementary_codec.py](server/elementary_codec.py) | 问答题目/回答的原生编码；不用于账号密码或 TCP 传输安全 | `Cipher`、`question`、`answer` |
| [bonos.py](server/bonos.py) | Event Overview 的登录/在线奖励，天数/分钟数、已领取掩码 | `logingift.xml`、`onlinegift.xml`；`app._bonos_*` |
| [pase.py](server/pase.py) | Angel Pass 季节、日/周任务、经验、免费/付费奖励、状态包 | `battlepass.xml`、`battlepasstask.xml`；`app._pase_*` |
| [lyceum_services.py](server/lyceum_services.py) | 学园占星、Login Rewarder、Green Angel、Party 祝福、Straw 掉落/兑换 | `mostrar`、`confirmar`、`canjear`；不是 `bonos.py` 的同义模块 |

主要专题文档：

| 主题 | 文档 |
| --- | --- |
| 社交/收藏/问答/公会战 | [SOCIAL_ALBUM_QUIZ_GVG](docs/SOCIAL_ALBUM_QUIZ_GVG_2026-10-25.md)、[公会战与生产修复](docs/GVG_SOCIAL_PRODUCTION_FIXES_2026-10-25.md) |
| 公会/领地/农场 | [公会系统状态](docs/ESTADO_SISTEMA_LIGAS.md)、[领地材料](docs/TERRITORIOS_MATERIAL_2026-11-23.md)、[农场交互](docs/FARM_INTERACCIONES_2026-10-21.md) |
| 竞技场/圣战 | [GM 控制与限制](docs/COMPETICIONES_GM_2026-10-22.md)、[运行与通行证](docs/HOLY_RUNTIME_Y_PASES_2026-10-22.md)、[奖励审计](docs/HOLY_AUDITORIA_PREMIOS_EXP_2026-10-23.md) |
| 房屋 | [系统说明](docs/HOUSE_SYSTEM_IGG.md)、[服务证据](docs/HOUSE_SERVICES_IGG_NOTES.md)、[所有权](docs/HOUSE_OWNERSHIP_2026-10-26.md) |
| 卡片册 | [CARD_BOOK_IGG](docs/CARD_BOOK_IGG.md)、[CN 卡册/农场修复](docs/CN_CARDBOOK_FARM_FIX_2026-11-24.md) |
| 商城/星辰/家具/每日 | [来源与限制](docs/MALL_STAR_FURNITURE_DAILY_2026-10-24.md) |
| 奥林匹斯 | [OLYMPUS_ITEM_MALL_RANKINGS](docs/OLYMPUS_ITEM_MALL_RANKINGS_2026-10-24.md) |
| 通行证和活动待办 | [PENDIENTE_EVENTOS_Y_PASE](docs/PENDIENTE_EVENTOS_Y_PASE.md)，属于历史待办，需要与当前代码复核 |

## 10. 客户端、中文化、Lua 与守护扩展

### 10.1 服务端兼容与客户端资源

| 文件 | 职责 / 锚点 |
| --- | --- |
| [cliente_local.py](server/cliente_local.py) | 本地客户端查找、PAK/启动器适配、季节、文字表发布、FTP/HTTP、启动入口；`ruta_cliente`、`_archivo_vigente_cliente`、`publicar_tablas_texto`、`abrir_clientes` |
| [paks_cliente.py](server/paks_cliente.py) | 客户端 PAK 编号、目录与资源提取；`asegurar_extraidos` |
| [parche_cliente.py](server/parche_cliente.py) | 启动器补丁登记、索引、描述和 PAK 生成；`registrar`、`crear_pak`、`resolver` |
| [localizacion.py](server/localizacion.py) | 名称映射、编码/解码、包级显示翻译；`traducir`、`codificar`、`decodificar`、`paquete` |
| [mensajes_zh_cn.py](server/mensajes_zh_cn.py) | 服务端自写提示的中文翻译；`traducir_mensaje` |
| [compat_npc_cn.py](server/compat_npc_cn.py) | CN 表中缺少服务 NPC 时的发包原型兼容；避免直接假定 IGG 原型在 CN 存在 |
| [seguridad_comercio.py](server/seguridad_comercio.py) | CN 完整角色包长度/扩展字段、重生点、旅行标记、交易密码请求兼容 |
| [house_services.py](server/house_services.py) | 多个系统共用的 XML 定位；`idioma_tabla`、`ruta_tabla`、`xml_rows`、`xml_row_variants` |

客户端通常涉及 `setting/gb/`（简体）、`setting/eng/`（英文）和其他语言表；XML **字段名仍可能是繁体中文**。名称、ID、列名、编码是不同问题，不能全局简繁替换后直接当服务端规则表。

离线资源工具：[pak_tool.py](tools/pak_tool.py)、[paks.py](tools/paks.py)、[extract_content.py](tools/extract_content.py)、[build_zh_cn_catalog.py](tools/build_zh_cn_catalog.py)、[extraer_dialogos_cn.py](tools/extraer_dialogos_cn.py)、[compilar_dialogos_cn.py](tools/compilar_dialogos_cn.py)、[nombres_mascota_zh.py](tools/nombres_mascota_zh.py)。

中文化专题：[LOCALIZATION_ZH_CN](docs/LOCALIZATION_ZH_CN.md)、[CN_REA_CLIENT_FINDINGS](docs/CN_REA_CLIENT_FINDINGS_2026-11-21.md)、[地图亮度](docs/CN_MAP_LIGHTING_2026-11-20.md)、[交易密码兼容](docs/CN_TRADE_PASSWORD_2026-11-20.md)、[附魔装扮兑换对话树](docs/CN_FUMOS_SPMSG_2026-11-22.md)。守护精灵物品处理配置的文本解析补丁另查 [parchear_angel_parser_texto.py](tools/parchear_angel_parser_texto.py)、[test_angel_parser_texto.py](tools/test_angel_parser_texto.py) 和 [limpiar_items_angel.py](tools/limpiar_items_angel.py)。

### 10.2 Lua、快捷栏与自动战斗

先读 [skills/angels-client-lua/SKILL.md](skills/angels-client-lua/SKILL.md)。已知加载路径为客户端散文件 `setting/globalwnd.xml` → `script/*.l`，要求匹配 **32 位 Lua 5.1 字节码 ABI**。修改 UI/触发逻辑优先检查已有 API 和回调；伤害、奖励、冷却、保存等权威规则仍在服务端。

| 文件 | 作用 |
| --- | --- |
| [packaging/autocombat/autocombat.lua](packaging/autocombat/autocombat.lua) | F1–F6 轮放逻辑；`OnAutoCombatTick`，组合原有 `OnUpdateCharMagicState` / `OnUpdateMessage` 回调；目标验证、节流、End 状态、诊断全局 |
| [packaging/autocombat/autocombat.l](packaging/autocombat/autocombat.l) | 实际部署的编译产物；源码改后需按技能参考重新编译和测产物 |
| [packaging/autocombat/test_autocombat.lua](packaging/autocombat/test_autocombat.lua) | Lua 源码/字节码的原生 API mock 回归 |
| [tools/autocombat_cliente.py](tools/autocombat_cliente.py) | Lua 载入配置、安装、备份、dry-run、卸载恢复 |
| [tools/autocombat_end.py](tools/autocombat_end.py) | End 原生桥接与当前整套安装/升级/回滚；`build`、`install`、`rollback`、`restore` |
| [tools/autocombat_guardian.py](tools/autocombat_guardian.py) | CN 守护目标/显式施法桥接构造；`append_guardian` |
| [tools/cliente_fondo.py](tools/cliente_fondo.py)、[abrir_cliente_fondo.py](tools/abrir_cliente_fondo.py) | Windows 后台绘制辅助与启动包装；属于独立模块 |

原生 UI 线索：[autofight.lua](extracted_luas/autofight.lua)、[autoassist.lua](extracted_luas/autoassist.lua)、[autopet.lua](extracted_luas/autopet.lua)、[autosupply.lua](extracted_luas/autosupply.lua)、[skills.lua](extracted_luas/skills.lua)、[quest.lua](extracted_luas/quest.lua)、[petinfo.lua](extracted_luas/petinfo.lua)、[collection.lua](extracted_luas/collection.lua)。还可查 `server/plantillas/nativas_lua.json`、`opcodes_nativas.json`、`opcodes_cliente.json`，以及 [nativas_lua.py](tools/nativas_lua.py)、[lua51_constantes.py](tools/lua51_constantes.py)。

当前版本关系必须看完整记录：

1. [目标门控证据](docs/AUTOCOMBAT_TARGET_GATE_2026-11-25.md)：手选怪物栏与悬停/PvP 栏不同；这是最初版本的证据。
2. [End 开关](docs/AUTOCOMBAT_END_TOGGLE_2026-11-25.md)：后续加入原生输入桥接，不能再沿用“只改 XML/Lua”的旧安装范围描述。
3. [守护目标桥接](docs/AUTOCOMBAT_GUARDIAN_TARGET_2026-11-25.md)：守护攻击不保证产生手选目标 UI。
4. [v3 轮放](docs/AUTOCOMBAT_ROTATION_V3_2026-11-25.md)：当前记录含守护/手选回退、跨怪保留序号、短时间命令空档；**文档仍标记用户实机验收待完成**。
5. [后台绘制](docs/CLIENTE_FONDO_RENDER_2026-11-25.md)：与 Lua 轮放问题分别诊断。

`pcall` 成功、显示 `requested`、离线 CPU 测试通过，都不能单独证明服务器已接受技能。安装版本/可执行文件地址必须与当前客户端匹配。按照本仓库约束，游戏操作和重启由用户完成。

## 11. 数据、持久化与跨模块关系

### 11.1 静态内容数据

当前 `corpus/content.db` 表清单为：`doll`、`drop_table`、`item`～`item9`、`level`、`magic`、`monster`、`npc`、`petattrib`、`quest`、`shop`、`simpleai`、`stage`。

其中**没有 `skill`、`pet`、`recipe` 或 `achievement` 同名表**；相关功能需查客户端 XML 或 JSON 模板。SQL 查询前使用 `PRAGMA table_info(...)`，不要根据文档英文概念猜列名。例如 `magic.name`、`monster.name` 是英文字段，任务名称列是 `quest.任務名稱`。

`client_tables.json` 是另一条运行时数据路径，包含 `magic_xml`、`skill_names`、`npc_sprites`、`item_cats` 等。改内容库后若表现没变，要检查 JSON 缓存和模块缓存，而非假定 SQL 没写成功。

### 11.2 账号与角色数据

默认真源是 **`data/cuentas.db`**。`cuentas.BASE` 可由 `AO_DATOS` 改到隔离目录，`data/cuentas.json` 是可读镜像，备份位于 `data/backups/`。主要角色表结构为 `personajes(usuario, char_id, ranura, nombre, datos, ...)`，`datos` 保存角色 JSON；登录账号和系统状态还有独立表。

`char_id` 不能一概认为跨账号全局唯一；匹配身份时参考 `competicion_identidad.py`。`cuentas.py` **导入时会执行 `_init_db()`**；仅为文档检查应使用 AST、文本读取或只读 SQLite，避免通过导入启动数据库初始化。

| 状态 | 内存与保存入口 |
| --- | --- |
| 人物基础状态 | `login.Personaje`；`cuentas.personaje_de`、`guardar_progreso`、`guardar_posicion`、`guardar_mapa` |
| 技能与快捷栏 | `habilidades`、`hechizos_aprendidos`、`banco_habilidades`、`barra`；对应 `guardar_habilidades`、`guardar_hechizos`、`guardar_banco_habilidades`、`guardar_barra` |
| 任务 | `quests`、`quest_kills`、`tutorial`、`permisos`；`guardar_quests`、`guardar_quest_kills`、`guardar_tutorial`、`guardar_sistemas` |
| 道具与装备 | `inventario`、`cantidades`、实例/扩展属性；`guardar_inventario`、`guardar_mejoras`；不要忽略 `ses` 与 `personaje` 两侧状态同步 |
| 银行 | `banco`、`banco_oro`、`banco_alquileres`；对应 `guardar_banco*` |
| 宠物 | `mascota`、`mascotas`；`guardar_mascota`，并保持对应物品槽关系 |
| 重生点 | `checkpoint` 及加载后的 `checkpoint_stage/x/y`；`guardar_checkpoint`；与当前地图、旅行标记分开 |
| 收藏与成就 | `album`、`cartas`、`cartas_canjes`、`logros` 等；`guardar_sistemas`、`guardar_cardbook` 及系统专用事务 |
| 房屋 | `casa` / `CasaData`；`guardar_casa*`，与背包联动时用共同保存路径 |
| 商城、社交、比赛等 | 部分状态由各系统的 `_schema` / `_esquema` 和 SQLite 事务管理，不能只检查角色 JSON |

### 11.3 改动时应一起追踪的链路

| 触发 | 下游关联 |
| --- | --- |
| 杀死怪物 | 战斗 → 经验/技能经验/宠物经验 → 物品/金币 → 组队分配 → 任务 → 成就 → 通行证 → 活动统计 → 保存 |
| 装备或换技能 | 槽位/分支 → 资格/职业 → 可用招式 → 属性/HP/MP → 外观广播 → 技能树/人物包 → 保存 |
| NPC 交任务/兑换 | 对话状态 → 条件 → 背包容量/材料/金币 → 奖励 → 任务/领奖记录 → 持久化 → 客户端增量包 |
| 换图 | 退出旧房间 → 权限/实例解析 → 地图与角色包 → 地图加载完毕 → 实体发布 → 社交/宠物/活动状态恢复 |
| 宠物成长/融合 | 宠物模板与增量 → 星级/属性 → 物品和宠物状态关联 → 面板/世界实体 → 装备宠/Amplify 属性 → 保存 |

奖励和消耗应作为完整事务考虑；已有奖励模块中的幂等/回滚逻辑比“发完物品再补记领取标志”更适合作为参考。

## 12. 搜索、测试与证据怎么用

### 12.1 常用搜索命令

以下在仓库根目录执行，仅查询文件：

```powershell
# 先找模块和相关测试
rg --files server tools docs | rg 'misiones|quest|mascotas|pet|skills'

# 找某个函数的定义和调用
rg -n 'def registrar_baja_monstruo|registrar_baja_monstruo\(' server tools

# 看世界处理器的入口和多用途容器分流
rg -n 'def manejar|opcode == 0x002F|_contenedor == 10' server/app.py

# 任务 103：优先限定数据文件，避免扫到巨大的抓包和存档
rg -n '"103"|Choosing country' server/plantillas/misiones_completas.json

# 查地图主索引和特殊地图
rg -n 'PLANTILLAS_POR_STAGE|MAPAS_APARTE|def mapas_poblados' server/login.py server/app.py

# 查宠物 / Lua 目标入口
rg -n 'def evolucionar|def dar_exp|def calcular_estrellas_total' server/mascotas.py
rg -n 'OnAutoCombatTick|autocombatguard|OnUpdateCharMagicState' packaging/autocombat tools/autocombat_guardian.py
```

任务 JSON 很大时，结构化读取比整行搜索更适合。例：

```powershell
@'
import json
from pathlib import Path
q = json.loads(Path('server/plantillas/misiones_completas.json').read_text(encoding='utf-8'))
print(json.dumps(q['misiones']['103'], ensure_ascii=False, indent=2))
'@ | .\.venv\Scripts\python.exe -X utf8 -
```

内容库只读查询示例，不打开账号存档：

```powershell
@'
import sqlite3
from pathlib import Path
db = Path('corpus/content.db').resolve()
with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as con:
    print(con.execute('PRAGMA table_info(magic)').fetchall())
    print(con.execute('SELECT id, name FROM magic WHERE id=?', (601,)).fetchall())
'@ | .\.venv\Scripts\python.exe -X utf8 -
```

### 12.2 按模块选择已有测试

本表给出回归入口，不表示所有脚本都可无条件整批运行。部分历史测试依赖本地抓包、客户端 XML、旧绝对路径或在线服务，先读测试头部和 fixture。

| 领域 | 优先查看的测试文件 |
| --- | --- |
| 协议/登录 | `tools/test_framing.py`、`test_lzo.py`、`test_login.py`、`test_empty_accounts.py` |
| 任务/教学/NPC | `tools/test_quest_dialogues_cn.py`、`test_quest_103_eleccion_faccion.py`、`test_training_palace.py`、`test_guide_palace_flow.py`、`test_cn_npc_crash.py` |
| 技能/战斗 | `tools/test_shadowblade_runtime.py`、`test_skills_and_buffs.py`、`test_passive_stats_and_sp.py`、`test_taiwan_skills.py`、`test_summon_cast.py` |
| 宠物 | `tools/test_pet_progression.py`、`test_pet_release_regressions.py`、`test_pet_equipment_stats.py`、`test_pet_combos.py` |
| 物品/银行/商城 | `tools/test_extended_inventory_slots.py`、`test_banco_alquiler.py`、`test_banco_liga_transacciones.py`、`test_item_mall.py` |
| 制作/采集 | `tools/test_recipe_books_cn.py`、`test_producers.py`、`test_producer_orders.py`、`test_gathering_lifecycle.py` |
| 地图/旅行 | `tools/test_map_loading.py`、`test_instancias_mecanicas.py`、`test_travel_items.py`、`test_checkpoint_cn.py`、`test_angels_go_cn.py` |
| 公会/战争/赛事 | `tools/test_guilds_and_teams.py`、`test_totem_war.py`、`test_league_war.py`、`test_competiciones.py`、`test_competition_account_isolation.py`、`test_holy_battlefield.py` |
| 社交 | `tools/test_mail_native.py`、`test_chatrooms_native.py`、`test_chat_filter_persistence.py`、`test_minigames.py` |
| 房屋/收藏 | `tools/test_house_system.py`、`test_house_ownership.py`、`test_house_services.py`、`test_cardbook.py`、`test_album_native.py` |
| 星辰/活动/排名 | `tools/test_star_blessing.py`、`test_daily_events.py`、`test_elementary.py`、`test_olympus.py`、`test_rank_list.py` |
| 中文/客户端/Lua | `tools/test_localizacion.py`、`test_system_notices_zh_cn.py`、`test_launcher_cn.py`、`test_autocombat_cliente.py`、`test_autocombat_end.py`、`test_autocombat_guardian.py`；另测实际 Lua 字节码 |

离线测试应在**导入服务端模块之前**设置 `AO_DATOS` 指向独立测试目录。部分 fixture 只在测试函数阶段替换 `cuentas.DB_PATH`，无法阻止此前 import 时的初始化。对客户端安装测试，也应检查是否使用临时客户端目录，不能假定 `AO_DATOS` 会隔离客户端文件。

下面是未来修改技能时可用的隔离命令模板，**本次文档整理未执行该测试命令**：

```powershell
$previousAoDatos = $env:AO_DATOS
$testDataDir = Join-Path $env:TEMP ('ao-guide-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testDataDir | Out-Null
try {
    $env:AO_DATOS = $testDataDir
    .\.venv\Scripts\python.exe -m pytest tools/test_shadowblade_branches.py tools/test_shadowblade_runtime.py -q
} finally {
    if ($null -eq $previousAoDatos) {
        Remove-Item Env:AO_DATOS -ErrorAction SilentlyContinue
    } else {
        $env:AO_DATOS = $previousAoDatos
    }
}
```

该示例保留临时测试数据便于排查；它不调用本机启动 BAT，也不重启游戏。完整端到端或在线测试按用户授权单独安排。

### 12.3 证据与工具入口

| 证据 | 文件 / 工具 |
| --- | --- |
| 当前服务端输出 | `logs/local-server.stderr.log`、`logs/local-server.stdout.log` |
| 服务端会话 | `logs/sesiones/`，写入器 `server/grabador.py` |
| 代理抓包 | `logs/proxy/`；[proxy.py](tools/proxy.py)、[correlacionar.py](tools/correlacionar.py)、[analizar_captura.py](tools/analizar_captura.py)；运行代理前检查其是否改写客户端配置 |
| 客户端反汇编/窗口线索 | [disasm_client.py](tools/disasm_client.py)、[ghidra.py](tools/ghidra.py)、[search_client_wnd.py](tools/search_client_wnd.py)、`scratch/` 诊断文件 |
| 原始内容来源 | `extracted_paks/` 与本地客户端最高有效版本资源，结合 `house_services.ruta_tabla` / `cliente_local._archivo_vigente_cliente` |
| 离线回归结果 | 相应 `tools/test_*.py` 和专题文档；历史“通过”只覆盖当时版本与条件 |
| 用户游戏内反馈 | 对应日期的 `docs/` 记录，关注“确认”“待验收”“已回滚”是否清楚区分 |

### 12.4 西班牙文命名速查

| 关键词 | 含义 | 关键词 | 含义 |
| --- | --- | --- | --- |
| `misiones` / `paso` | 任务 / 步骤 | `mascotas` / `crianza` | 宠物 / 饲养成长 |
| `habilidades` / `ramas` | 技能 / 分支 | `hechizos` / `magia` | 招式/法术 / 魔法 |
| `inventario` / `ranura` | 背包 / 槽位 | `cantidades` / `instancias` | 数量 / 实例（物品或地图，按上下文） |
| `mejoras` / `bonos` | 强化 / 加成或奖励 | `recompensa` / `premio` | 奖励 |
| `monstruo` / `botin` | 怪物 / 战利品 | `muerto` / `baja` | 死亡 / 击杀 |
| `gremio` / `liga` | 公会 | `equipo` | 队伍或装备（按上下文） |
| `granja` / `cultivo` | 农场 / 作物 | `recoleccion` / `veta` | 采集 / 资源点 |
| `cuentas` / `personajes` | 账号 / 角色 | `guardar` / `cargar` | 保存 / 加载 |
| `poblar` / `presencia` | 填充场景实体 / 在线可见性 | `aviso` / `paquete` | 提示 / 数据包 |
| `entrar` / `salir` | 进入 / 离开 | `comprobar` / `procesar` | 检查 / 处理 |

## 13. 已知差异、边界与维护方式

### 13.1 当前代码与旧说明的差异

| 旧信息/常见误读 | 当前定位结论 |
| --- | --- |
| `app.py` 顶部写“游戏逻辑尚不存在” | 过时注释；当前已经有大量玩法模块和主循环逻辑 |
| 任务引擎注释写 1,489 条任务 | 当前模板/内容库为 1,506；以本次统计来源为准 |
| 技能等级上限是 300 或人物是 471 | 当前 `combate.NIVEL_MAXIMO` 是 481；仍要检查各分支、客户端与内容兼容 |
| 架构文档写文件/补丁端口 16767/16765 | 本机启动检查为 16768/16769/21238/2121/8280；另有诊断监听 |
| 旧文档写掉落 3 倍，LOCAL-RUN 写 10 倍 | 本次磁盘 `configuracion.py` 为人物 1、技能 100、掉落 1、金币 5；普通怪基础掉落概率 0.5%，Boss 保底 100%；**不是对已启动进程内存配置的确认** |
| 项目文档提到 Rust 服务端 | 本工作区未找到 `Cargo.toml` 或 Rust 源码；本机启动的是 Python。`docs/PORT_RUST.md` 是历史移植资料，不代表这里有可编译 Rust 项目 |
| 只需改根目录 `cuentas.db` / JSON | 当前真源是 `data/cuentas.db`，`AO_DATOS` 可覆盖目录；JSON 是镜像 |
| 名为 `test_*` 就一定无副作用 | 有历史绝对路径、抓包依赖、在线测试；尤其注意导入时数据库初始化 |
| 所有客户端版本地址和字段通用 | IGG、TW、CN 的可执行文件/数据表不同；按当前协议 profile 和证据选实现 |
| 玩家、宠物、怪物都用同一血量数值格式 | 需要分别查发包和换算函数，不能把宠物基础 HP、有效 HP 或百分比直接混写 |

### 13.2 仍需逐项确认的功能

当前代码明确保留或文档已指出的范围限制包括：Census 转国/公会转阵营动作未完整实现；Olympus 周奖未配置；Arena/Holy 正式自动赛事与高等级官方奖励不完整；部分掉落、礼包、融合、活动概率采用本地或兼容规则；部分任务、地图门和高级物品仍需按客户端验证。当前自动战斗 v3 的记录仍保留用户验收待完成状态。

检查这些问题的入口分别是 `app._recorrer_dialogo_mapa` 中 `SET_ALIGNMENT/GUILD_CHANGE_ALIGN`、`olympus.antes_dialogo` 的周奖分支、`competiciones_config.json`、对应奖励/概率模块和近期专题文档。不要把旧待办全部当成今天仍缺，也不要把离线测试结果扩大到全部玩法。

### 13.3 给后续会话的使用约定

1. 先用第 1 节定位系统，再查对应章节的函数、数据与测试。`app.py` 是集成入口，不必每次从第一行读完整文件。
2. 按“规则代码 → 数据来源 → 请求/响应 → 内存状态 → 保存/重载”追完整路径。出现 UI 问题时再加客户端 Lua、XML 和协议 profile。
3. 修改前查看 `git status`；本仓库当前有多项未提交改动，不要用整体覆盖或恢复文件的方式清掉其他工作。
4. 新增模块、替换入口、改变数据来源或完成用户验收后，同步更新本文对应行；详细实验过程保留在日期专题文档。
5. 本文保留路径、符号与统计来源，不记录账号、密码、真实角色存档内容或抓包中的私人聊天。

**本次整理的验证范围：**源码/AST 静态检查、JSON 结构与数量核对、内容库只读查询、文档本地链接与模块覆盖检查。未开展新的游戏实机测试；未因文档整理修改游戏规则、账号或客户端文件。
