#!/usr/bin/env python3
"""采集测试脚本"""
from src.config import config
from src.collector import Collector
from src.storage import Database
from src.storage import Database, IntelligenceItem, SourceConfig, Entity, Tag, ItemTag

print("=" * 50)
print("🔍 采集诊断")
print("=" * 50)

# 1. 检查配置
print("\n1. 检查情报源配置")
sources = config.sources
print(f"   配置的情报源数量：{len(sources)}")
for s in sources:
    print(f"   - {s.get('name')}: 启用={s.get('enabled')}")

# 2. 检查数据库
print("\n2. 检查数据库")
db = Database()
stats = db.get_statistics()
print(f"   总情报数：{stats['total_items']}")
print(f"   已处理：{stats['processed_items']}")
print(f"   待处理：{stats['pending_items']}")

# 3. 测试采集
print("\n3. 测试采集")
collector = Collector()
count = collector.collect_all()
print(f"   采集结果：{count} 条情报")

print("\n" + "=" * 50)