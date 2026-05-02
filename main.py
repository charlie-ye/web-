#!/usr/bin/env python3
"""个人情报平台入口"""
import argparse
import subprocess
import sys
import os
from src.storage import Database, IntelligenceItem, SourceConfig, Entity, Tag, ItemTag

db = Database()
db.create_tables()  # 初始化数据库表

def init_db():
    """初始化数据库"""
    from src.storage import Database
    db = Database()
    db.create_tables()
    print("✅ 数据库初始化完成")

def run_web():
    """启动 Web 界面"""
    subprocess.run([sys.executable, "-m", "streamlit", "run", "web/app.py"])

def run_daemon():
    """启动后台采集"""
    from src.collector import Collector
    collector = Collector()
    collector.start_scheduler()

def run_collect():
    """手动采集"""
    from src.collector import Collector
    collector = Collector()
    count = collector.collect_all()
    print(f"✅ 采集完成，共获取 {count} 条情报")

def run_process():
    """手动处理"""
    from src.storage import Database
    from src.processor import ProcessorManager
    db = Database()
    processor = ProcessorManager(db)
    count = processor.process_all_unprocessed()
    print(f"✅ 处理完成，共处理 {count} 条情报")

def run_cli():
    """命令行交互"""
    from rich.console import Console
    from src.storage import Database
    
    console = Console()
    db = Database()
    
    while True:
        console.print("\n[bold blue]个人情报平台 CLI[/bold blue]")
        console.print("1. 查看统计")
        console.print("2. 查看最近情报")
        console.print("3. 采集")
        console.print("4. 处理")
        console.print("5. 退出")
        
        choice = console.input("\n选择操作：")
        
        if choice == '1':
            stats = db.get_statistics()
            console.print(stats)
        elif choice == '2':
            items = db.get_timeline(days=7)
            for item in items[:10]:
                console.print(f"- {item.title}")
        elif choice == '3':
            run_collect()
        elif choice == '4':
            run_process()
        elif choice == '5':
            break

def main():
    parser = argparse.ArgumentParser(description='个人情报平台')
    parser.add_argument('--init', action='store_true', help='初始化数据库')
    parser.add_argument('--web', action='store_true', help='启动 Web 界面')
    parser.add_argument('--daemon', action='store_true', help='启动后台采集')
    parser.add_argument('--collect', action='store_true', help='手动采集')
    parser.add_argument('--process', action='store_true', help='手动处理')
    parser.add_argument('--cli', action='store_true', help='命令行界面')
    
    args = parser.parse_args()
    
    if args.init:
        init_db()
    elif args.web:
        run_web()
    elif args.daemon:
        run_daemon()
    elif args.collect:
        run_collect()
    elif args.process:
        run_process()
    elif args.cli:
        run_cli()
    else:
        parser.print_help()

if __name__ == '__main__':
    main()