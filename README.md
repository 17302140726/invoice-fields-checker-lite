# Invoice Fields Checker (Lite)

Batch-check invoice records (CSV / JSON) for compliance field gaps — the
boring-but-expensive mistakes that make invoices non-deductible or get them
rejected by AP teams.

Zero dependencies. Pure Python stdlib. Python 3.8+.

## What it checks

| Check | Severity |
|---|---|
| Required fields per jurisdiction (US / EU / CN) | ERROR |
| Unparseable invoice / due dates | ERROR |
| Non-numeric `amount` | ERROR |
| `total_amount ≠ amount + tax_amount` | ERROR |
| `tax_amount` vs `amount × tax_rate` deviation > 2% | WARN |
| Suspiciously large `tax_rate` (>50%) | WARN |
| `due_date` earlier than `invoice_date` | WARN |

## Usage

```bash
# CSV or JSON (list of objects, or {"invoices": [...]})
python3 invoice_fields_checker.py invoices.csv

# Choose jurisdiction rules (default US)
python3 invoice_fields_checker.py invoices.csv --region EU

# Save report to a file
python3 invoice_fields_checker.py invoices.csv --region CN --out report.txt
```

Expected columns: `invoice_number, invoice_date, seller_name, buyer_name,
amount` plus optional `tax_rate, tax_amount, total_amount, due_date,
seller_vat / seller_tax_id, buyer_vat / buyer_tax_id, currency`.

## Example output

```
# 发票合规检查报告 (LITE)  辖区=EU  记录数=3
结论: 通过 1 / 警告 0 / 不通过 2

## [INV-002]  ERROR=3 WARN=1
  - ERROR(missing_field): 缺少必填字段: seller_vat
  - ERROR(total_mismatch): total_amount(290.0) != amount(250.0) + tax_amount(50.0)
  - WARN(due_before_invoice): due_date(2026-04-01) 早于 invoice_date
```

## Lite vs Pro

This Lite version ships fixed rule sets for US / EU / CN.

**[Invoice Data Entry Automation Kit (Pro, $29)](https://qiliang.gumroad.com/l/lzrtr)** adds:

- Custom jurisdiction rule files (YAML)
- VAT / GST rate tables + full tax recalculation
- PDF invoice parsing (extract fields straight from PDFs)
- Multi-currency normalization
- Accountant-ready export formats

Pair it with [Invoice Data Cleaner](https://qiliang.gumroad.com/l/gkphvf) ($19) for duplicate-charge &
Stripe/Shopify export audits, or browse [all 65+ zero-dependency tools](https://qiliang.gumroad.com).

## License

MIT
