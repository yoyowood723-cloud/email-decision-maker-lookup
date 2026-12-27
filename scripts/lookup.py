#!/usr/bin/env python3
"""决策人反查主脚本 · 四步流程的确定性部分。

子命令:
  extract     Step1 从邮箱提取域名、识别国家
  candidates  Step3a 从决策人姓名+域名生成候选邮箱
  verify      Step3b 无密钥粗判（语法+MX），如实标 C 级
  verify-api  Step3b 接 ZeroBounce/Hunter 做真实验活（密钥从环境变量读）
  package     Step4 导出决策人包

仅用 Python 标准库；XLSX 读写在 openpyxl 可用时自动启用，否则降级 CSV。
"""

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from collections import OrderedDict
from datetime import date

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

# ---------- IO ----------
def read_rows(path):
    if not os.path.exists(path):
        raise FileNotFoundError("输入文件不存在: %s" % path)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        if not HAS_OPENPYXL:
            raise RuntimeError("读取 XLSX 需要 openpyxl：pip3 install openpyxl")
        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        header = [str(c).strip() if c is not None else "" for c in rows[0]]
        out = []
        for r in rows[1:]:
            d = OrderedDict()
            for i, h in enumerate(header):
                if h:
                    d[h] = r[i] if i < len(r) else None
            out.append(d)
        return out
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [OrderedDict(r) for r in csv.DictReader(f)]


def write_rows(rows, path):
    if not rows:
        raise ValueError("无数据可写: %s" % path)
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        if not HAS_OPENPYXL:
            raise RuntimeError("写出 XLSX 需要 openpyxl：pip3 install openpyxl")
        wb = openpyxl.Workbook()
        ws = wb.active
        header = list(rows[0].keys())
        ws.append(header)
        for r in rows:
            ws.append([r.get(h, "") for h in header])
        wb.save(path)
        return
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


# ---------- Step1 域名/国家 ----------
TLD_COUNTRY = {
    "de": "德国", "fr": "法国", "uk": "英国", "co.uk": "英国",
    "com.au": "澳洲", "au": "澳洲", "ca": "加拿大",
    "it": "意大利", "nl": "荷兰", "es": "西班牙",
}


def extract_domain(email):
    if not email or "@" not in str(email):
        return ""
    return str(email).split("@")[-1].strip().lower()


def country_from_domain(domain):
    parts = domain.lower().strip(".").split(".")
    if len(parts) >= 2 and ".".join(parts[-2:]) in TLD_COUNTRY:
        return TLD_COUNTRY[".".join(parts[-2:])]
    if parts and parts[-1] in TLD_COUNTRY:
        return TLD_COUNTRY[parts[-1]]
    return "待定(.com需结合注册地)"


def cmd_extract(args):
    rows = read_rows(args.input)
    for r in rows:
        email = str(r.get(args.email_col, "") or "")
        domain = extract_domain(email)
        r["域名"] = domain
        r["官网URL"] = "https://" + domain if domain else ""
        if not str(r.get("国家") or "").strip():
            r["国家"] = country_from_domain(domain)
    write_rows(rows, args.out)
    print("[extract] %d 行 -> %s" % (len(rows), args.out))


# ---------- Step3a 姓名拆分与邮箱候选 ----------
def ascii_fold(s):
    table = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss",
             "é": "e", "è": "e", "ê": "e", "à": "a", "ç": "c",
             "â": "a", "î": "i", "ô": "o", "û": "u", "ë": "e"}
    s = str(s).lower()
    for k, v in table.items():
        s = s.replace(k, v)
    return re.sub(r"[^a-z0-9]", "", s)


def split_name(full):
    if not full:
        return "", ""
    s = str(full).strip()
    if "," in s:
        last, first = [x.strip() for x in s.split(",", 1)]
        return first, last
    parts = re.split(r"\s+", s)
    return (parts[0], "") if len(parts) == 1 else (parts[0], parts[-1])


def generate_candidates(first, last, domain, country=""):
    f, l = ascii_fold(first), ascii_fold(last)
    if not f or not l or not domain:
        return []
    pats = ["{f}.{l}@{d}", "{f}{l}@{d}", "{f[0]}.{l}@{d}",
            "{f[0]}{l}@{d}", "{f}@{d}", "{l}@{d}"]
    if country in ("德国", "奥地利", "瑞士"):
        pats = ["{f}.{l}@{d}", "{f[0]}.{l}@{d}", "{f}{l}@{d}", "{f}@{d}"] + pats
    out = []
    for p in pats:
        try:
            c = p.format(f=f, l=l, d=domain)
        except (IndexError, KeyError):
            continue
        if c not in out:
            out.append(c)
    return out


def cmd_candidates(args):
    rows = read_rows(args.input)
    out = []
    for r in rows:
        full = str(r.get(args.name_col, "") or "")
        last = str(r.get("姓氏", "") or "")
        first, auto_last = split_name(full)
        if last:
            first2, _ = split_name(full)
            first = first2
        else:
            last = auto_last
        domain = str(r.get(args.domain_col, "") or extract_domain(str(r.get(args.email_col, ""))))
        cands = generate_candidates(first, last, domain, str(r.get("国家", "") or ""))
        nr = OrderedDict(r)
        nr["候选邮箱"] = " | ".join(cands)
        nr["候选数"] = len(cands)
        out.append(nr)
    write_rows(out, args.out)
    print("[candidates] %d 行 -> %s （每行最多6个候选）" % (len(out), args.out))


# ---------- Step3b 验活 ----------
def mx_host(domain):
    try:
        r = subprocess.run(["nslookup", "-type=MX", domain],
                           capture_output=True, text=True, timeout=6)
        m = re.search(r"mail exchanger = ([\w.-]+)", r.stdout)
        return m.group(1).rstrip(".") if m else ""
    except Exception:
        return ""


def pick_email(row, candidate_col="候选邮箱", fallback_col="email"):
    """优先取用户选中的 决策人邮箱，否则取候选列表第一个。"""
    chosen = str(row.get("决策人邮箱", "") or "").strip()
    if chosen:
        return chosen
    cands = str(row.get(candidate_col, "") or "").strip()
    if cands:
        return cands.split("|")[0].strip()
    return str(row.get(fallback_col, "") or "").strip()


def cmd_verify(args):
    rows = read_rows(args.input)
    for r in rows:
        email = pick_email(r)
        domain = extract_domain(email)
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            r["验活状态"], r["验活说明"] = "C", "语法不合法"
        elif not mx_host(domain):
            r["验活状态"], r["验活说明"] = "C", "域名无MX记录(未验活)"
        else:
            r["验活状态"], r["验活说明"] = "C", "语法+MX通过(未做真实投递测试)"
        r["验活方式"] = "粗判(MX)"
        r["验活日期"] = date.today().isoformat()
        r["决策人邮箱"] = email
    write_rows(rows, args.out)
    print("[verify] %d 行 -> %s （粗判，全部标C级，未冒充已验活）" % (len(rows), args.out))


def api_verify_zerobounce(email, api_key):
    url = "https://api.zerobounce.net/v2/validate?api_key=%s&email=%s" % (
        urllib.parse.quote(api_key), urllib.parse.quote(email))
    with urllib.request.urlopen(url, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    status = data.get("status", "unknown")
    grade = "A" if status == "valid" else ("C" if status in ("invalid", "unknown") else "B")
    return grade, "ZeroBounce:%s" % status


def api_verify_hunter(email, api_key):
    url = "https://api.hunter.io/v2/email-verifier?email=%s&api_key=%s" % (
        urllib.parse.quote(email), urllib.parse.quote(api_key))
    with urllib.request.urlopen(url, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    result = data.get("data", {}).get("result", "unknown")
    grade = "A" if result == "valid" else ("C" if result in ("invalid", "unknown") else "B")
    return grade, "Hunter:%s" % result


def cmd_verify_api(args):
    key = os.environ.get(args.key_env, "")
    if not key:
        raise RuntimeError("未找到环境变量 %s，请先 export %s=你的密钥" % (args.key_env, args.key_env))
    fn = api_verify_zerobounce if args.provider == "zerobounce" else api_verify_hunter
    rows = read_rows(args.input)
    ok = 0
    for r in rows:
        email = pick_email(r)
        r["决策人邮箱"] = email
        try:
            grade, method = fn(email, key)
        except Exception as e:
            grade, method = "C", "%s调用失败:%s" % (args.provider, str(e)[:60])
        r["验活状态"], r["验活方式"] = grade, method
        r["验活日期"] = date.today().isoformat()
        if grade == "A":
            ok += 1
    write_rows(rows, args.out)
    print("[verify-api] %d 行 -> %s，验活通过 %d 条" % (len(rows), args.out, ok))


# ---------- Step4 打包 ----------
FIELDS = ["原邮箱", "公司", "域名", "国家", "决策人姓名", "职位",
          "决策人邮箱", "来源链接", "置信度", "验活状态",
          "验活方式", "验活日期", "采集日期"]


def cmd_package(args):
    rows = read_rows(args.input)
    os.makedirs(args.output, exist_ok=True)
    norm = []
    for r in rows:
        nr = OrderedDict()
        nr["原邮箱"] = r.get("email", "") or r.get("原邮箱", "")
        for f in FIELDS[1:]:
            nr[f] = r.get(f, "")
        if not nr["采集日期"]:
            nr["采集日期"] = date.today().isoformat()
        norm.append(nr)
    write_rows(norm, os.path.join(args.output, "decision_makers.xlsx"))
    high = [r for r in norm if str(r.get("置信度", "")).strip() == "高"
            and str(r.get("验活状态", "")).strip() == "A"]
    if high:
        write_rows(high, os.path.join(args.output, "high_confidence.xlsx"))
    notice = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "..", "assets", "usage_notice.txt")
    if os.path.exists(notice):
        with open(notice, encoding="utf-8") as f:
            content = f.read()
        with open(os.path.join(args.output, "README_使用限制.txt"), "w", encoding="utf-8") as f:
            f.write(content)
    print("[package] 总表 %d 行，高置信+验活 %d 行 -> %s" % (len(norm), len(high), args.output))


# ---------- CLI ----------
def build_parser():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")

    def common(sp):
        sp.add_argument("--input", required=True, help="输入 CSV/XLSX")
        sp.add_argument("--email-col", default="email", help="邮箱列名")

    sp = sub.add_parser("extract"); common(sp); sp.add_argument("--out", required=True); sp.set_defaults(fn=cmd_extract)
    sp = sub.add_parser("candidates"); common(sp)
    sp.add_argument("--out", required=True); sp.add_argument("--name-col", default="决策人姓名")
    sp.add_argument("--domain-col", default="域名"); sp.set_defaults(fn=cmd_candidates)
    sp = sub.add_parser("verify"); common(sp); sp.add_argument("--out", required=True); sp.set_defaults(fn=cmd_verify)
    sp = sub.add_parser("verify-api"); common(sp)
    sp.add_argument("--out", required=True); sp.add_argument("--provider", choices=["zerobounce", "hunter"], required=True)
    sp.add_argument("--key-env", default="ZEROBOUNCE_KEY", help="存放密钥的环境变量名")
    sp.set_defaults(fn=cmd_verify_api)
    sp = sub.add_parser("package"); common(sp); sp.add_argument("--output", required=True); sp.set_defaults(fn=cmd_package)
    return p


def main():
    p = build_parser()
    args = p.parse_args()
    if not getattr(args, "cmd", None):
        p.print_help()
        sys.exit(1)
    args.fn(args)


if __name__ == "__main__":
    main()
