#!/usr/bin/env python3
"""删除所有情报源"""
from src.storage import Database

db = Database()
session = db.get_session()

try:
    # 删除所有情报源
    from src.storage import SourceConfig
    count = session.query(SourceConfig).delete()
    session.commit()
    print(f"✅ 已删除 {count} 个情报源")
finally:
    session.close()