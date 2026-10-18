#!/usr/bin/env python3
"""invoice_fields_checker.py (LITE) — 批量检查发票CSV/JSON记录是否满足开票合规字段要求。

用法:
    python3 invoice_fields_checker.py invoices.csv
    python3 invoice_fields_checker.py invoices.json
    python3 invoice_fields_checker.py invoices.csv --region EU --out report.txt

LITE 版: 固定规则集(US/EU/CN 三辖区)，字段级缺失+金额一致性+日期格式检查。
PRO 版 (https://agentechip.com): 自定义辖区规则、VAT/GST 税率校验、税额重算、
    PDF 发票解析、多币种、 accountant 导出格式。

零依赖，纯标准库。Python 3.8+。
"""
import argparse
import csv
import io
import json
import re
import sys
from datetime import datetime

# ---------- 辖区规则（LITE 固定） ----------
REGIONS = {
    "US": {
        "required": ["invoice_number", "invoice_date", "seller_name", "buyer_name", "amount"],
        "optional": ["tax_rate", "tax_amount", "due_date", "payment_terms"],
        "date_fields": ["invoice_date", "due_date"],
    },
    "EU": {
        "required": ["invoice_number", "invoice_date", "seller_name", "seller_vat",
                     "buyer_name", "amount", "tax_rate", "tax_amount"],
        "optional": ["buyer_vat", "due_date", "currency", "payment_terms"],
        "date_fields": ["invoice_date", "due_date"],
    },
    "CN": {
        "required": ["invoice_number", "invoice_date", "seller_name", "seller_tax_id",
                     "buyer_name", "amount"],
        "optional": ["tax_rate", "tax_amount", "buyer_tax_id", "due_date"],
        "date_fields": ["invoice_date", "due_date"],
    },
}

MONEY_RE = re.compile(r"^-?\d{1,3}(,\d{3})*(\.\d+)?$|^-?\d+(\.\d+)?$", re.I)
DATE_PATTERNS = ["%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%Y年%m月%d日"]


def parse_money(v):
    if v is None:
        return None
    s = str(v).strip().replace("$", "").replace("€", "").replace("¥", "").replace(" ", "")
    if not s or not MONEY_RE.match(s):
        return None
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def parse_date(v):
    if v is None:
        return None
    s = str(v).strip()
    for p in DATE_PATTERNS:
        try:
            return datetime.strptime(s, p)
        except ValueError:
            continue
    return None


def check_row(idx, row, rules, money_tol=0.02):
    """返回该行的问题列表 [(severity, code, msg), ...]"""
    issues = []
    # 1. 必填字段
    for f in rules["required"]:
        v = row.get(f)
        if v is None or str(v).strip() == "":
            issues.append(("ERROR", "missing_field", f"缺少必填字段: {f}"))
    # 2. 日期格式
    for f in rules.get("date_fields", []):
        v = row.get(f)
        if v and str(v).strip() and parse_date(v) is None:
            issues.append(("ERROR", "bad_date", f"字段 {f} 日期格式无法识别: {v!r}"))
    # 3. 金额格式
    amount = parse_money(row.get("amount"))
    if row.get("amount") and str(row.get("amount")).strip() and amount is None:
        issues.append(("ERROR", "bad_amount", f"amount 不是有效数字: {row.get('amount')!r}"))
    # 4. 金额一致性: total_amount = amount + tax_amount（若给出）
    total = parse_money(row.get("total_amount"))
    tax = parse_money(row.get("tax_amount"))
    if total is not None and amount is not None and tax is not None:
        if abs(total - (amount + tax)) > money_tol:
            issues.append(("ERROR", "total_mismatch",
                           f"total_amount({total}) != amount({amount}) + tax_amount({tax})"))
    # 5. 税额合理性: tax_amount ≈ amount * tax_rate
    rate = parse_money(row.get("tax_rate"))
    if rate is not None and amount is not None:
        r = rate / 100.0 if rate > 1 else rate
        expected = round(amount * r, 2)
        if tax is not None and abs(tax - expected) > max(money_tol, abs(expected) * 0.02):
            issues.append(("WARN", "tax_mismatch",
                           f"tax_amount({tax}) 与 amount*tax_rate 期望值({expected}) 偏差>2%"))
        if r > 0.5:
            issues.append(("WARN", "tax_rate_suspicious", f"tax_rate={rate} 异常偏大"))
    # 6. 到期日早于开票日
    d1, d2 = parse_date(row.get("invoice_date")), parse_date(row.get("due_date"))
    if d1 and d2 and d2 < d1:
        issues.append(("WARN", "due_before_invoice", f"due_date({row.get('due_date')}) 早于 invoice_date"))
    return issues


def load_records(path):
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data = data.get("invoices", [])
        return data, None
    # CSV
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        return list(rd), rd.fieldnames


def main():
    ap = argparse.ArgumentParser(description="发票字段合规检查 (LITE)")
    ap.add_argument("input", help="发票数据 .csv 或 .json")
    ap.add_argument("--region", choices=list(REGIONS), default="US", help="辖区规则 (默认 US)")
    ap.add_argument("--out", help="报告输出文件 (默认 stdout)")
    args = ap.parse_args()

    rows, _ = load_records(args.input)
    rules = REGIONS[args.region]

    lines = [f"# 发票合规检查报告 (LITE)  辖区={args.region}  记录数={len(rows)}", ""]
    n_ok = n_warn = n_err = 0
    for i, row in enumerate(rows, 1):
        issues = check_row(i, row, rules)
        errs = [x for x in issues if x[0] == "ERROR"]
        warns = [x for x in issues if x[0] == "WARN"]
        label = str(row.get("invoice_number") or row.get("id") or f"row{i}")
        if errs:
            n_err += 1
        elif warns:
            n_warn += 1
        else:
            n_ok += 1
            continue
        lines.append(f"## [{label}]  ERROR={len(errs)} WARN={len(warns)}")
        for sev, code, msg in issues:
            lines.append(f"  - {sev}({code}): {msg}")
        lines.append("")
    lines.insert(2, f"结论: 通过 {n_ok} / 警告 {n_warn} / 不通过 {n_err}")
    lines += ["", "---",
              "需要 自定义辖区/VAT重算/PDF解析/多币种/会计师导出?",
              "→ PRO 版: https://agentechip.com", ""]

    report = "\n".join(lines)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"报告已写入 {args.out} (通过{n_ok}/警告{n_warn}/不通过{n_err})")
    else:
        print(report)
    sys.exit(0)


if __name__ == "__main__":
    main()
