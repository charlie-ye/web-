#!/usr/bin/env python3
"""删除指定情报源"""
from src.storage import Database

db = Database()
session = db.get_session()

try:
    from src.storage import SourceConfig
    
    # 要删除的情报源名称
    names_to_delete = ["Hacker News", "我的微信文档", "音乐"]
    
    for name in names_to_delete:
        session.query(SourceConfig).filter(
            SourceConfig.name == name
        ).delete()
    
    session.commit()
    print(f"✅ 已删除指定的情报源")
    
    # 显示剩余的情报源
    remaining = session.query(SourceConfig).all()
    print(f"剩余情报源：{len(remaining)} 个")
    for s in remaining:
        print(f"  - {s.name} ({s.source_type})")
finally:
    session.close()