"""
服务端配置与活动倍率。

在这里即可调整人物经验、技能经验和掉落倍率，
无需改动服务端逻辑。
"""
import datetime

# 客户端时间表按服务端本地时间解释，与图腾战一致。
# 天使竞技场时长属于兼容性设置，并非已核实的官方数据。
DURACION_ANGEL_ARENA_MIN = 30

# Lyceum 服务重建：这些概率不来自公开 XML。
# 属于兼容性参数，不是 IGG 官方概率。
ASTRO_PESOS_NORMAL = (1, 1, 1)  # I / II / III 强度权重
ASTRO_PESOS_CRISTAL = (1, 1, 4)  # 提示框承诺 III 的概率更高
STRAW_DROP_PROBABILIDAD = 0.50  # 暂定值；用户记得掉落率较高


# =====================================================================
# 基础倍率（服务端默认值）
# =====================================================================
# 1.0 = 官方正常经验
# 2.0 = 双倍经验，以此类推
TASA_EXP_BASE = 1.0           # 人物经验倍率
TASA_SKILL_EXP_BASE = 1000.0     # 技能经验倍率（体力/技能）
TASA_DROP_BASE = 1.0          # 道具掉落概率倍率
PROBABILIDAD_BOTIN_NORMAL = 0.005  # 普通怪每次击杀的基础掉落概率
TASA_ORO_BASE = 5.0           # 击杀怪物获得的金币倍率

# =====================================================================
# 房屋、舞会与宠物房配置
# =====================================================================
MULTIPLICADOR_EXP_PET = 1.0           # 宠物在饲养院（地图 477..486）的经验倍率
EXP_BASE_PET_ROOM_TICK = 15           # 宠物在家训练时每个 tick（约 5 秒）的基础经验
COOLDOWN_BAILE_SEGUNDOS = 60          # 再次使用 Ball Ticket 的冷却秒数（默认 60 秒，便于快速测试）
TIEMPO_PREPARACION_BAILE_SEGUNDOS = 180 # 舞会开始前的准备时间（官方 180 秒 = 3 分钟）
DURACION_BAILE_SEGUNDOS = 60           # 舞会开始后的持续秒数（默认 60 秒）

# =====================================================================
# 周末/每周活动配置
# =====================================================================
# 为 True 时自动开启周末加成（周五、周六、周日）
EVENTO_FIN_DE_SEMANA_AUTOMATICO = False

# 如果想手动强制开启或关闭活动：
# True = 始终开启活动，False = 关闭活动。
EVENTO_DOBLE_EXP_FORZADO = False

# 活动期间额外应用的倍率
BONUS_EVENTO_EXP = 2.0
BONUS_EVENTO_SKILL = 2.0


def es_fin_de_semana() -> bool:
    """如果今天是周五（4）、周六（5）或周日（6），返回 True。"""
    if EVENTO_DOBLE_EXP_FORZADO:
        return True
    if not EVENTO_FIN_DE_SEMANA_AUTOMATICO:
        return False
    dia = datetime.datetime.now().weekday()
    return dia in (4, 5, 6)


# BUFF 提供的经验加成是“加到倍率上”，不是“再乘倍率”
# （用户要求，2026-10-21）。当 TASA_SKILL_EXP_BASE = 1000 时，一次攻击给
# 1000 技能经验；Astro Pisces III（技能经验 +300%）后是
# x1003，而不是 x4000。人物经验同理：双倍经验卡（法术值 100）是 +1，
# x5 卡（400）是 +4。百分比来自 BUFF 自身（Lyceum 的 BUFF 带
# exp_extra_pct / skill_exp_extra_pct），否则读取其 magic 表中
# “經驗加倍 / 技能經驗加倍”列。
_PCT_MAGIA = {}


def _pct_de_magia(mid, columna):
    clave = (int(mid), columna)
    if clave not in _PCT_MAGIA:
        v = 0
        try:
            import pathlib, sqlite3
            con = sqlite3.connect(pathlib.Path(__file__).parent.parent / 'corpus' / 'content.db')
            r = con.execute('select "%s" from magic where id=?' % columna, (str(int(mid)),)).fetchone()
            con.close()
            v = int(r[0]) if r and str(r[0] or '').isdigit() else 0
        except Exception:
            v = 0
        _PCT_MAGIA[clave] = v
    return _PCT_MAGIA[clave]


def pct_buffs(buffs, campo, columna):
    """汇总当前生效 BUFF 的经验（或技能经验）百分比。"""
    import time
    ahora = time.time()
    total = 0.0
    for clave, e in (buffs or {}).items():
        if not isinstance(e, dict) or e.get('fin', 0) <= ahora:
            continue
        if e.get(campo):
            total += float(e[campo])
            continue
        mid = e.get('id') or (e.get('mag') or {}).get('id') or clave
        if str(mid).isdigit():
            total += _pct_de_magia(mid, columna)
    return total


def multiplicador_exp(buffs: dict = None) -> float:
    """人物经验：基础倍率（周末活动时再乘活动倍率）+ BUFF 百分比。"""
    m = TASA_EXP_BASE
    if es_fin_de_semana():
        m *= BONUS_EVENTO_EXP
    if buffs:
        if buffs.get('doble_exp'):
            m += 1.0
        if buffs.get('triple_exp'):
            m += 2.0
        # 房屋清洁度属于房屋法术索引。Eilian 的 2292..2295
        # 影响装备强化，绝不影响人物经验。
        m += pct_buffs(buffs, 'exp_extra_pct', '經驗加倍') / 100
    return m


def multiplicador_skill_exp(buffs: dict = None) -> float:
    """技能经验：基础倍率（周末活动时再乘活动倍率）+ BUFF 百分比。"""
    m = TASA_SKILL_EXP_BASE
    if es_fin_de_semana():
        m *= BONUS_EVENTO_SKILL
    if buffs:
        if buffs.get('doble_skill_exp'):
            m += 1.0
        m += pct_buffs(buffs, 'skill_exp_extra_pct', '技能經驗加倍') / 100
    return m


def multiplicador_drop(buffs: dict = None) -> float:
    """计算掉落总倍率。"""
    m = TASA_DROP_BASE
    if es_fin_de_semana():
        m *= 1.5
    m += pct_buffs(buffs, 'drop_extra_pct', '\u6389\u5bf6\u52a0\u500d') / 100
    return m


# =====================================================================
# 测试/调试模式
# =====================================================================
# 为 True 时，NPC 商店中每件道具都只卖 1 金币。
# 为 False 时按 item.xml 的正常价格收费。
FLAG_ORO = False
COMPRAS_1_DE_ORO = FLAG_ORO

# 角色进入游戏时的功勋等级。
#
# 角色面板显示 "Credit:"，上方是等级：对应 string.xml 的 1700 至 1719，
# 从 "Growing Power" 到 "God's Mouthpiece"。2026-09-28 的截图中角色有
# 4,610,115 功勋，面板显示 "Order founder"，即 1716，也就是把
# "Growing Power" 算作第 1 级时的第 17 级。
#
# 已找到（2026-10-05）：等级之间的分界线确实在客户端里，是
# setting/level.xml 的“功勳”列，正好 20 个值，每级一个：
#
#   1:0        2:1000      3:2400      4:4500      5:8500
#   6:17000    7:33000     8:60000     9:103000   10:170000
#  11:280000  12:457000   13:730000   14:1130000  15:1690000
#  16:2745000 17:4250000  18:6380000  19:9370000  20:15750000
#
# 与实测吻合：4,610,115 落在 17 与 18 之间，截图面板显示
# "Order founder"，即第 17 级。该表由 combate.creditos_de_rango() 直接读取
# XML，没有手工复制；升级时服务端会写入对应功勋。
#
# 为 0 时不发送任何内容，角色面板保持原样。
CREDITOS_INICIALES = 0

# 银行仓库初始拥有的物品，格式为 {槽位: item_id}。
#
# 保留此项是因为仅靠阅读无法确定：仓库数据包（0x004E）与背包结构相同——
# 一个 LE32 条目数，后面是条目；普通物品 86 字节，可装备物品 119 字节——
# 而真实服务器抓包里是 8 条。我们的角色没存任何东西所以是 0 条，
# 仓库窗口因此打不开。
#
# 客户端中创建仓库窗口的两个函数只在第一个 LE32 / 1000 等于 2 或 3 时
# 才创建窗口，但抓包里的值是 8，按该算法得到 0。所以窗口不是靠这个数字
# 打开的：要么是客户端选择对话选项时自行打开，此时需要有内容可显示；
# 要么还有一条尚未发现的路径。
#
# 这里先验证第一种可能。如果放一件物品后仓库能打开，说明问题就是空列表；
# 一旦确认，这段配置就多余，可以删掉。
ALMACEN_INICIAL = {}

# =====================================================================
# HP 与 MP 恢复
# =====================================================================
# 以前是固定值：无论什么情况，每个 tick 恢复 +6 MP 和 +12 HP。低等级
# 时还明显，但 300 级有 121,440 MP 时，每秒 6 点要五个半小时才能回满。
#
# 现在改为按最大值百分比恢复，且百分比随等级提高。保留以前的固定下限，
# 使 1 级时的恢复量不低于原来。
#
# 站立时需要静止 2 秒且脱离战斗；坐下（Insert 键）时每秒一个 tick，
# 百分比也高得多。
#
#   每 tick = 最大值 * (基础值 + 等级 * 每级增量) / 100
#
# 1 级站立每 2 秒 0.5%，坐下每秒 2%。300 级时分别为 2% 和 8%：
# MP 条站立约 70 秒回满，坐下约 13 秒。
REGEN_PIE_BASE = 0.5          # 1 级站立时占最大值的百分比
REGEN_PIE_POR_NIVEL = 0.005   # 每级增加的百分比
REGEN_SENTADO_BASE = 2.0
REGEN_SENTADO_POR_NIVEL = 0.02
REGEN_MINIMO_HP_PIE = 6       # 以前的固定值，作为下限
REGEN_MINIMO_MP_PIE = 6
REGEN_MINIMO_HP_SENTADO = 12
# 坐下时 MP 原本和站立一样是下限 6，导致 1 级坐下回蓝毫无意义。
# 现提高到 12，与 HP 一致。
REGEN_MINIMO_MP_SENTADO = 12


def regenera(maximo: int, nivel: int, sentado: bool, es_hp: bool) -> int:
    """每个 tick 恢复多少。"""
    if sentado:
        pct = REGEN_SENTADO_BASE + nivel * REGEN_SENTADO_POR_NIVEL
        piso = REGEN_MINIMO_HP_SENTADO if es_hp else REGEN_MINIMO_MP_SENTADO
    else:
        pct = REGEN_PIE_BASE + nivel * REGEN_PIE_POR_NIVEL
        piso = REGEN_MINIMO_HP_PIE if es_hp else REGEN_MINIMO_MP_PIE
    return max(piso, int(round(maximo * pct / 100.0)))

# =====================================================================
# 装备强化（研磨剂、锤子、饲料和宝石）
# =====================================================================
# 为 True 时所有强化必定成功：研磨剂、坐骑与宠物饲料、打孔锤都适用。
# 用于不想消耗上百个道具的测试。
#
# 为 False 时使用 mejoras.probabilidad()，该概率并非实测：没有任何失败
# 抓包，是自创曲线，从安全值开始，到最后一次强化降到 20%。一旦有真实
# 数据，就改那里。
MEJORAS_SIEMPRE_EXITO = True

# 为 True 时绿色锤子直接给所有属性的最大值，而不是在每个属性的范围内
# 随机。游戏界面会显示这些范围，例如
# "Attack 0 (0-210), Rigor 3 (0-54), Movement Speed 37 (0-40)"。
MARTILLO_VERDE_TODOS_LOS_STATS = True

# 角色进入游戏时的等级：1 是 "Growing Power"，20 是 "God's Mouthpiece"。
# 它随 0x0002 报文第 93 字节与功勋一起发送，但并不由功勋计算：
# 等级分界线不在客户端数据中，因此由服务端决定。
RANGO_INICIAL = 1

# 自定义消耗品 ID（晋升勋章，基于 General's Medal 5873 的精灵 8921）。
# 台服真实的 83266 是“机兵蛋”，所以自定义物品必须避开该 ID。
ITEM_MEDALLA_RANGO = 89992


# =====================================================================
# 弓箭手弹药（弓 + 箭 / 弹弓 + 弹丸）
# =====================================================================
# 为 True（与当前 Global 服务器一致）时，装备在左手（槽位 4）的箭和
# 弹丸/子弹无限，攻击时不消耗。
# 为 False 时，每次用弓或弹弓射击消耗 1 个弹药。
FLECHAS_INFINITAS = True


# =====================================================================
# 客户端季节模式与本地更新器（START.EXE）
# =====================================================================
# 控制 Angel Lyceum（场景 41）和几座城市的视觉主题。服务端每次启动时
# （cliente_local.aplicar_modo_estacion）改的不是 map041.mpc —— 那是所有
# 季节共用的基础地图 —— 而是客户端最新 pak 里的 SETTING\GB\stage.xml：
# 给对应 <場景> 加/换 裝飾地圖檔 并改 天氣。CN 8.6.5.7 的 stage.xml 在
# update29.pak；TW 客户端在 update26.pak。服务端自己找编号最大的那个 pak。
#   - 'normal'    ：不加装饰，天氣="無"（客户端默认就是这样）
#   - 'navidad'   ：041xmas.mpc，天氣="小雪"
#   - 'halloween' ：041halloween.mpc，天氣="無"
#   - 'sakura'    ：041sakura.mpc，天氣="無"
#   - 'verano'    ：041matsuri.mpc，天氣="無"
# 装饰地图取自 server/plantillas/mapas_estacion，写到客户端 map\ 目录
# （散装文件优先于 pak）。已核对：041xmas/041halloween/041sakura 等与
# CN 客户端 data1.pak 里的同名文件逐字节一致；只有 041matsuri 是 TW
# 客户端独有、CN 包里没有，verano 模式只能靠仓库模板。
MODO_ESTACION = 'normal'

# 客户端所在位置，用于同步季节模式和启动器 START.EXE。
# 注意：start-local.ps1 会设置 AO_CLIENTE=D:\天使之恋Online，环境变量
# 优先于这里；换客户端目录时两处都要改。路径不对也没关系，服务端会自行
# 查找（cliente_local.ruta_cliente）：只要目录里有 angel.dat（或 Angel.exe）
# 和至少一个 .pak 就会被接受。查找顺序为：AO_CLIENTE、此路径、常见安装
# 位置、仓库旁边的目录。留空也可以。
RUTA_CLIENTE = r'D:\天使之恋Online'
PUERTO_UPDATE_FTP = 2121
# 在某些 Windows 安装中 8080 落在系统保留的 TCP 端口范围内
# （例如 8067-8166），即使没有进程监听也会产生 WinError 10013。
# 8280 在补丁后的 START.EXE URL 中长度相同，且不在该范围内。
PUERTO_UPDATE_HTTP = 8280
# 本地更新器补丁只针对 IGG/Global 的 START.EXE（固定的文件大小和偏移）。
# CN 8.6.5.7 的 START.EXE 是另一个二进制，服务端检测到后只会跳过，不会
# 再往里面写偏移；CN 客户端用 启动客户端.bat 直接跑 angel.dat 即可。


# 新宠物出现时的等级。属性由 petattrib 按职业和该等级计算，已验证：
# Battlemaid（道具 20012）在 246 级时攻击 12100、防御 15755、
# 魔法攻击 3137、魔法防御 4431、韧性 1947、敏捷 1127、生命 18775、
# 魔法 9074，与游戏面板完全一致。
#
# 1 级宠物毫无用处，所以这里设置 /item 命令生成的宠物出现等级。
MASCOTA_NIVEL_INICIAL = 1

# 打开客户端时清空 logo 画面。
# 只修改 UPDATE21.PAK，且总会先留一个 .bak 备份。
QUITAR_LOGO_ARRANQUE = True

# 移除技能分支之间的 11 条互斥规则（Life<->Wraith、Chaos<->Earth、
# Meditate<->Enhance、Grapple<->Snipe，以及 Mantle/Garment/Vestment 三系）。
# 它们是 setting/eng/skill.xml 中的“互斥N”属性；服务端从未检查这些规则，
# 拒绝的是客户端选择器。会在客户端留一个独立的 skill.xml，删除即可还原。
RAMAS_SIN_EXCLUSION = True

# 使用 UPDATE21.PAK 的名称过滤器，而不是 update25.pak 的过滤器；后者不允许
# 创建带 "e" 或其他普通名字（Danny、Jude）。见
# cliente_local.restaurar_filtro_nombres。要还原，删除客户端中独立的
# setting/eng/strfilter.xml。
FILTRO_NOMBRES_UPDATE21 = True

# 服务端把改过的文件（item9.xml、skill.xml、strfilter.xml、logo……）作为
# 普通启动器补丁发给客户端：打开 START.EXE 的人会自动下载，启动器会将其
# 写入 pak。见 parche_cliente.py 和 docs/ACTUALIZADOR_LAUNCHER_IGG.md。
# 为 True 时从 START.EXE 移除“已是最新版本”的快捷判断，让更新器真正运行；
# 为 False 时一切照旧（仅本地客户端）。
ACTUALIZAR_CLIENTE_POR_LAUNCHER = True
