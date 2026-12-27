# 各国邮箱格式习惯与候选生成规则

## ⚠️ 第一原则：先查公司真实格式，再按国别猜

国别格式只是"先验假设"，**实际必须以该公司真实规律为准**。实战案例：City Home（美国公司）脚本按英美习惯首选 `first.last@`，但 RocketReach 显示其 **97.6% 用 `first@`**，按默认猜会发到不存在的地址。

查真实格式的方法：
- WebSearch 搜 `"公司名" email format`
- 或直接看 RocketReach / Hunter.io 的该公司域名页
- 拿到规律后把符合的地址设为首选，国别候选降级为备选

反查决策人邮箱时，在无法确定公司规律的前提下，才按下列国别优先级生成候选。

## 格式优先级表

| 国家/地区 | 高频格式 | 示例（Thomas Weber @ nordholz.de） |
|---|---|---|
| 德国 | `vorname.nachname@` / `v.nachname@` / `vorname@` | `thomas.weber@`、`t.weber@`、`thomas@` |
| 法国 | `prenom.nom@` / `p.nom@` / `prenom@` | `thomas.weber@`、`t.weber@` |
| 英国/美国/澳洲/加拿大 | `first.last@` / `flast@` / `first@` | `thomas.weber@`、`tweber@`、`thomas@` |
| 通用兜底 | `firstname@` / `lastname@` | `thomas@`、`weber@` |

## 重音字符折叠（德法必做）

欧洲姓名常含重音，邮箱几乎总是 ASCII。生成候选前先折叠（脚本 ascii_fold 已实现）：

| 原字符 | → | 原字符 | → |
|---|---|---|---|
| ä | ae | é/è/ê | e |
| ö | oe | à/â | a |
| ü | ue | ç | c |
| ß | ss | î/ï | i |

例：Müller → mueller，François → francois。

## 候选纪律

1. 每条最多 6 个候选，过多易被判为撞库。
2. 候选必须验活才出售；未验活标 C 级。
3. 官网/Impressum 直接公开的邮箱优先于猜出来的，猜的要标"推断"来源。
4. 德语区 Impressum 页常直接列负责人邮箱，优先挖这里，比猜格式更准。
