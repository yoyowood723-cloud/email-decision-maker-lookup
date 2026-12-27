---
name: email-decision-maker-lookup
description: 把企业通用邮箱（info@/sales@/contact@）反查成具体采购决策人的直达邮箱。按"提取域名→官网领英挖人名→拼邮箱格式并验活→输出决策人包"四步作业，产出姓名、职位、邮箱、来源链接、置信度的结构化包。当用户要求反查邮箱、找采购负责人、把通用邮箱升级成决策人邮箱、查某个域名的采购经理、或批量挖掘企业决策人联系方式时使用本 Skill。
agent_created: true
---

# Email Decision Maker Lookup · 决策人反查

## Overview

把"公司总机邮箱"变成"具体拍板人的直达邮箱"。这是数据资产化里增值最高的一道工序：一条通用邮箱只值几毛，反查到决策人后能翻数倍。

核心四步（严格按此顺序执行）：

> 提取域名 → 挖出人名 → 拼邮箱验活 → 决策人包

## Workflow Decision Tree

| 用户给的东西 | 从哪步开始 |
|---|---|
| 一个通用邮箱 | Step 1 全走 |
| 一个公司域名/官网 | 从 Step 2 开始 |
| 已知决策人姓名，只要邮箱 | 从 Step 3 开始 |
| 只要把现有结果整理成包 | 直接 Step 4 |
| 批量邮箱反查 | 逐条走 Step 1→4，最后统一 Step 4 导出 |

## Step 1 · 提取域名，锁定公司官网

从邮箱 `@` 后取域名，作为后续所有反查的锚点。

1. 运行 `scripts/lookup.py extract --input emails.csv --out with_domain.csv`
2. 域名 → 官网：补 `https://` 前缀打开；打不开就试 `www.` 前缀或搜索引擎查 "公司域名 官网"。
3. 记录 `域名`、`官网URL`。域名后缀对应的国家判断见 `references/country_rules.md`。

字段产出：`域名`、`官网URL`、`国家`。

## Step 2 · 官网+领英挖人名（核心）

目标是拿到"具体某个人 + 他的职位"，不是任何邮箱。

### 2a. 先扫官网团队页（前置动作，优先于领英）

**实战证明：官网团队页比领英更快、更权威，且常直接给出采购负责人职位。** 务必先做这一步，不要一上来就搜领英。

按顺序直接尝试这些路径（以 `cityhomepdx.com` 为例）：

| 优先级 | URL 路径 | 说明 |
|---|---|---|
| 1 | `/pages/our-team`、`/team`、`/our-team` | Shopify 站常见；**本次实战就是在这里找到采购负责人** |
| 2 | `/about-us`、`/about`、`/pages/about-us` | "Our Story" 段落常直接写老板姓名 |
| 3 | `/impressum` | 德语区法定页，命中率最高 |
| 4 | `/contact`、`/leadership`、`/staff` | 兜底 |

- 官网打不开时，用 WebFetch 抓上面路径；或用 WebSearch 搜 `site:域名 team OR "our team" OR about`。
- **看公司画像再定找谁**：零售连锁通常找"老板 + 采购负责人"两个决策点；进口商找采购经理；小公司找 Owner。
- 找到人名后，**用第二个页面交叉验证**（如 Team 页 + About 页同时出现），双来源确认置信度=高。

### 2b. 领英补位（官网找不到时才用）

1. 用 WebSearch 搜 `"公司名" (Purchasing OR Sourcing OR Einkauf OR achats) (Manager OR Director OR Head OR Leiter)`。
2. **查询要写得宽**：带上公司名+已知人名+职位+平台多个词，搜索引擎常把官网 Team 页等意外金矿一起捞出来（本次实战：搜领英却搜到了官网 Our Team 页）。
3. 职位关键词按国家切换：见 `references/role_keywords.md`。重点找 `Purchasing/Sourcing/Einkauf/Achats` 类采购决策人，以及 `Owner/Geschäftsführer/CEO` 最终拍板人。
4. 对每条结果记录四要素：`决策人姓名`、`职位`、`来源链接`（URL）、`置信度`（高/中/低，判定见下）。

**置信度判定**：
- 高：官网/Team页/Impressum 明确列出姓名+职位（双来源更高）
- 中：领英公开资料可确认在职
- 低：第三方站点、无法确认在职

> 合规：只取公开 B2B 商务信息，不碰私人手机/家庭邮箱/私信。见 `references/compliance.md`。

字段产出：`决策人姓名`、`职位`、`来源链接`、`置信度`。

## Step 3 · 拼邮箱格式并验活

1. **先查该公司的真实邮箱格式规律（不要直接按国别猜）**：用 WebSearch 搜 `公司名 email format` 或 `site:rocketreach.com 公司名 email format` / Hunter.io 域名页。
   - 实战教训：脚本默认按英美习惯把 `first.last@` 排第一，但 City Home 实测 **97.6% 用 `first@`**——按默认猜就会发到不存在的地址。
   - 拿到格式规律后，把符合该公司规律的地址设为首选，其余候选降级为备选。
2. 再按国别格式习惯生成候选邮箱：运行 `scripts/lookup.py candidates --input step2.csv --out step3.csv`。
   - 德国 `vorname.nachname@` / `v.nachname@`；英美 `first.last@` / `flast@`。完整规则见 `references/email_patterns.md`。
   - 德语/法语重音字符自动折叠（Müller→mueller）。
3. **验活**（决定能不能卖高价）：
   - 有 API 密钥时：运行 `scripts/lookup.py verify-api --provider zerobounce|hunter --key-env ZEROBOUNCE_KEY --input step3.csv --out step3v.csv`（密钥从环境变量读，不写进文件）。
   - 无密钥时：运行 `scripts/lookup.py verify --input step3.csv --out step3v.csv`，只做语法+MX 粗判，如实标 C 级，绝不冒充已验活。
4. 记录 `选中邮箱`、`验活状态`、`验活方式`、`验活日期`。

字段产出：`决策人邮箱`、`验活状态`、`验活方式`、`验活日期`。

## Step 4 · 输出决策人包

整理成可交付的结构化包：

1. 运行 `scripts/lookup.py package --input step3v.csv --output ./out`，导出：
   - `decision_makers.xlsx`：总表，每行含全部字段
   - `high_confidence.xlsx`：置信度高 + 验活通过的条目
   - `README_使用限制.txt`：从 assets 复制的使用声明
2. 总表字段顺序：原邮箱 / 公司 / 域名 / 国家 / 决策人姓名 / 职位 / 决策人邮箱 / 来源链接 / 置信度 / 验活状态 / 验活方式 / 采集日期。

## Quick Start

```bash
S=~/.workbuddy/skills/email-decision-maker-lookup/scripts/lookup.py
python3 $S extract    --input emails.csv --out _1.csv
# （Step 2 挖人名需联网查官网/领英，把姓名职位补进 _1.csv）
python3 $S candidates --input _1.csv --out _2.csv --name-col 决策人姓名 --domain-col 域名
python3 $S verify     --input _2.csv --out _3.csv
python3 $S package    --input _3.csv --output ./out
```

输入最少一列邮箱（默认 `email`，可用 `--email-col` 指定），其余列有则增强。

## 与其他 Skill 的关系

本 Skill 是"原子反查能力"，只做决策人升级这一件事。`furniture-lead-enricher`（家具线索增值）在其 Step 2/3 会调用同款逻辑做批量加工。两者可独立使用：本 Skill 适合任意行业的单条/批量决策人反查。

## 合规红线

1. 只处理公开 B2B 联系方式，禁止私人手机/家庭邮箱/私信内容。
2. 每条带来源链接与置信度，可追溯。
3. 验活状态如实标注，未验活一律 C 级，不冒充。
4. 不承诺 100% 送达/回复，只承诺交付时的验活状态。
5. 交付包附使用限制声明（assets/usage_notice.txt）。

详见 `references/compliance.md`。

## Resources

### scripts/
- `lookup.py`：extract / candidates / verify / verify-api / package 五个子命令，Python 标准库实现。

### references/
- `email_patterns.md`：各国邮箱格式与重音折叠规则。
- `role_keywords.md`：各国采购/决策职位关键词与搜索式。
- `country_rules.md`：域名后缀→国家识别。
- `compliance.md`：合规红线与风险自查。

### assets/
- `usage_notice.txt`：交付包附带的《数据使用限制声明》模板。
