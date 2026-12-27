# Email Decision Maker Lookup · 通用邮箱 → 决策人直达邮箱

> 一个面向 B2B 跨境开发的 AI Agent Skill：把 `info@ / sales@ / contact@` 这类公司总机邮箱，反查成具体采购决策人的直达邮箱，并交付可追溯、可核验的结构化决策人包。

**类型**：WorkBuddy / Agent Skill（工作流 + 确定性工具脚本） · **语言**：Python 标准库 + Markdown 规则库 · **许可证**：MIT

---

## 解决什么问题

外贸与 B2B 开发里，拿到的线索大多是企业通用邮箱：发到 `info@` 往往石沉大海，因为它没有收件人，也没有拍板权。

人工反查一个决策人，需要翻官网团队页、判断采购角色、核对邮箱命名规律、验证地址有效性，单条耗时 10–20 分钟，批量时既慢又容易凭国别猜错格式。

本 Skill 将这套经验固化为**四步可复用流水线**，产出带来源链接、置信度与验活等级的决策人数据包。

## 工作流

```mermaid
flowchart LR
    A[通用邮箱<br/>info@ / sales@] --> B[Step 1 提取域名<br/>锁定官网与国家]
    B --> C[Step 2 挖人名<br/>官网团队页优先 · 领英补位]
    C --> D[Step 3 拼邮箱 + 验活<br/>先查公司真实格式 · 再分级]
    D --> E[Step 4 决策人包<br/>XLSX + 来源 + 置信度 + 使用限制]
```

| 步骤 | 做什么 | 关键规则 |
|---|---|---|
| **1 · 提域名** | 从 `@` 后取域名，推断官网 URL 与国家 | `.com` 不硬猜国家，按注册地/Impressum 确认 |
| **2 · 挖人名** | 先扫 `/our-team`、`/about-us`、`/impressum`，再领英/企业注册库补位 | 双来源交叉验证 → 置信度「高」；按国家切换采购职位关键词 |
| **3 · 拼邮箱验活** | 先查该公司真实邮箱格式，再生成最多 6 个候选并验活 | 官网公开邮箱优先；无 API 密钥只标 C 级，绝不冒充已验活 |
| **4 · 出包** | 导出总表、高置信表与使用限制声明 | 12 个标准字段，逐条可追溯 |

## 设计上的几个关键判断

这些规则来自真实批次踩坑后沉淀，也是本项目的核心资产：

1. **官网团队页优先于领英**。Shopify 站点的 `/pages/our-team`、德语区法定的 `/impressum`，比领英更快、更权威，且常直接给出采购负责人姓名甚至邮箱。宽查询搜索有时会意外捞回官网团队页，因此检索式刻意写宽。
2. **邮箱格式先查公司真实规律，再按国别猜**。脚本默认把 `first.last@` 排在英美首位，但实测美国公司 City Home 有 **97.6%** 使用 `first@`；另一批次中 Innvision 有 **99.2%** 使用「首字母+姓」。按国别默认猜会发到不存在的地址。
3. **第三方格式库存在同名公司污染，冲突时双格式并列**。遇到不同数据库给出不同格式时，不押注单一来源：主选 + 备选格式并列，并标注置信度，用小批投递测试收敛。
4. **验活诚信分级**。无 API 密钥时仅做语法 + MX 粗判，如实标 C 级；接 ZeroBounce / Hunter 时按服务商结果分级；SMTP RCPT 探测配阴性对照（550）与阳性对照（250）才标 A 级。catch-all 域名标注「无法确认」。
5. **合规前置**。只用公开 B2B 商务信息，不碰私人手机 / 家庭邮箱 / 私信；每包附《数据使用限制声明》，遵循 GDPR / CAN-SPAM 与退订义务。

## 快速开始

仅需 Python 3 标准库；如需直接写出 XLSX，安装 `openpyxl` 即可（否则自动降级 CSV）。

```bash
S=scripts/lookup.py

# Step 1：从邮箱列提取域名、官网与国家
python3 "$S" extract --input emails.csv --out step1.csv

# Step 2：联网查官网团队页 / 领英，把「决策人姓名 / 职位 / 来源链接 / 置信度」补进 step1.csv → step2.csv

# Step 3a：按公司真实格式确认后，生成候选邮箱
python3 "$S" candidates --input step2.csv --out step3.csv --name-col 决策人姓名 --domain-col 域名

# Step 3b：无密钥粗判（全部标 C 级，不冒充已验活）
python3 "$S" verify --input step3.csv --out step3v.csv

# 有 API 密钥时改为真实验活（密钥从环境变量读取，不落盘）
# export ZEROBOUNCE_KEY=你的密钥
# python3 "$S" verify-api --provider zerobounce --key-env ZEROBOUNCE_KEY --input step3.csv --out step3v.csv

# Step 4：导出决策人包（decision_makers.xlsx / high_confidence.xlsx / README_使用限制.txt）
python3 "$S" package --input step3v.csv --output ./out
```

输入最少一列邮箱（默认列名 `email`，可用 `--email-col` 指定），其余列有则增强。合成演示样例见 `examples/`。

## 目录结构

```text
email-decision-maker-lookup/
├── SKILL.md                        # Skill 定义：触发条件、四步流程、置信度与合规要求
├── scripts/
│   └── lookup.py                   # 确定性流水线：extract / candidates / verify / verify-api / package
├── references/
│   ├── role_keywords.md            # 各国采购/决策职位关键词、官网路径优先级与搜索式
│   ├── email_patterns.md           # 各国邮箱格式习惯、重音折叠与候选纪律
│   ├── country_rules.md            # 域名后缀 → 国家识别与歧义处理
│   └── compliance.md               # 合规红线、验活诚信原则与风险自查清单
├── assets/
│   └── usage_notice.txt            # 交付包必附《数据使用限制声明》模板
└── examples/
    ├── synthetic_demo_input.csv    # 合成演示输入（RFC 2606 保留域名，非真实客户）
    └── synthetic_demo_output.csv   # 合成演示输出（展示标准字段）
```

## 实战验证（脱敏摘要）

已在酒店家具与跨境 B2B 线索场景跑通多条真实批次，以下仅脱敏描述方法与结论，不公开客户邮箱：

| 场景 | 起点 | 反查路径 | 结果 |
|---|---|---|---|
| 美国酒店管理集团 | 采购负责人线索 | 官网 Capital Projects / Design 页直接公开邮箱 + 格式库 88.3% 交叉印证 | 定位采购高级总监，置信度高 |
| 美国酒店 FF&E 采购服务商 | `sales@` | 官网 About 页领导层 + 第三方格式库冲突处理 | 识别 4 位决策人（项目管理 / 销售运营 / 总裁 / 物流），双格式并列 |
| 英国酒店用品供应商 | `sales@` | 公司注册库董事名单 + SMTP RCPT 阴性对照探测 | 确证董事长与董事邮箱至 A 级，排除 catch-all |
| 批量线索筛查 | 多国通用邮箱池 | 官网团队页 → 领英补位 → 格式与验活 | 公开信息不可得时如实标「无法确认」，保留通用邮箱，不编造 |

## 合规与边界

- 仅处理**公开 B2B 商务信息**；禁止私人手机、家庭邮箱、私信内容与二次转售个人隐私。
- 不承诺 100% 送达、打开、回复或成交，仅承诺交付时如实标注的置信度与验活状态。
- 面向欧盟 / 美国收件人时须遵守 GDPR / CAN-SPAM，提供真实发件信息、准确主题与有效退订方式。
- 使用前请阅读 `references/compliance.md` 与 `assets/usage_notice.txt`。

## 安装为 Agent Skill

将本仓库复制到 Agent 的 Skills 目录即可（WorkBuddy 用户级路径为 `~/.workbuddy/skills/email-decision-maker-lookup/`），对话中提出「反查通用邮箱决策人 / 把 info@ 升级成采购负责人邮箱」即自动触发。

---

MIT © 2026 yoyowood723-cloud
