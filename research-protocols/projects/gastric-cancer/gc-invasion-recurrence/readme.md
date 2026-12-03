# 胃癌侵袭表型与术后复发

研究胃癌 R0 切除后，神经侵犯、淋巴管侵犯和静脉侵犯与首次复发风险、复发模式及生存的关系。当前为 v0.1 草案，病理判读、病例起止期、随访截点和分析方案待项目组及伦理流程确认。

| 文件 | 用途 |
| --- | --- |
| [研究方案 v0.1](protocol-v0.1.md) | 定义队列、三项侵袭表型、首次复发、死亡竞争事件及分析计划 |
| [数据字典 v0.1](../../../../data-dictionaries/projects/gastric-cancer/gc-invasion-recurrence/data-dictionary-v0.1.csv) | 记录字段、病理来源、结局推导、缺失规则和敏感级别 |
| [空白分析输入表](../../../../data-dictionaries/projects/gastric-cancer/gc-invasion-recurrence/analysis-input-template.csv) | 提供脚本所需的七列固定表头 |
| [文献筛选表](../../../../literature-screening/screening-logs/gc-invasion-recurrence/screening-log.csv) | 记录公开文献的检索、双人筛选与排除理由 |
| [分析入口](../../../../analysis-scripts/gastric-cancer/gc-invasion-recurrence/run-analysis.py) | 校验已筛选队列的输入并生成未调整汇总 |
| [结果目录](../../../../outputs/gc-invasion-recurrence/readme.md) | 说明运行暂存、披露审查和结果追溯 |

## 使用顺序

1. 确定病例年份、随访截点、病理判读和复发裁决规则，登记方案修订及审批。
2. 按方案开展文献筛选，在院内获批位置建立数据表。先核查病理和随访来源能否独立判定三项侵犯、复发日期及死亡顺序。
3. 从已筛选队列导出固定七列。按研究方案计算相对手术天数，使用 UTF-8 CSV 和英文编码。仅在院内获批环境运行患者级数据。以下命令中的输入文件和新建输出目录均为路径占位符。

```sh
python analysis-scripts/gastric-cancer/gc-invasion-recurrence/run-analysis.py --input APPROVED_INPUT_CSV --output-dir APPROVED_NEW_OUTPUT_DIRECTORY
```

脚本使用 Python 3.10+ 标准库。它检查表头、重复研究编号、枚举、随访天数以及事件与复发模式的一致性，输出内部质控汇总、分组人数与事件数、首次复发模式计数和第 1095 天的未调整累积复发风险。按研究方案，未复发死亡为竞争事件。正式模型、区间估计和敏感性分析待方案批准后实现。

真实数据、编号映射表和未审查汇总保存在院内获批位置。患者级 CSV 即使只含研究编号和相对天数，也必须保存在仓库之外。向仓库提交结果前按[隐私规范](../../../../PRIVACY.md)完成披露审查，并按[版本规范](../../../../VERSIONING.md)填写结果记录。
