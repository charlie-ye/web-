# src/collector.py
"""情报采集模块"""
import os
import time
import logging
import feedparser
import requests
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from src.storage import Database
from src.config import config
from src.storage import Database, IntelligenceItem, SourceConfig, Entity, Tag, ItemTag

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BaseCollector:
    """采集器基类"""
    
    def __init__(self, db: Database):
        self.db = db
    
    def collect(self, source) -> List[dict]:
        """执行采集，返回情报数据列表"""
        raise NotImplementedError
    
    def save_items(self, source, items: List[dict]):
        """保存采集到的情报"""
        for item in items:
            self.db.add_item(
                source_id=source.id,
                title=item.get('title', '无标题'),
                content=item.get('content'),
                url=item.get('url'),
                published_at=item.get('published_at')
            )
        self.db.update_source_fetch_time(source.id)
        logger.info(f"保存了 {len(items)} 条情报来自 {source.name}")


class RSSCollector(BaseCollector):
    """RSS 采集器"""
    
    def collect(self, source) -> List[dict]:
        items = []
        try:
            logger.info(f"开始采集 RSS: {source.name} - {source.url}")
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            feed = feedparser.parse(source.url)
            
            if not feed.entries:
                logger.warning(f"RSS 源无条目：{source.name}")
                return items
            
            logger.info(f"RSS 源 {source.name} 共有 {len(feed.entries)} 条条目")
            
            for entry in feed.entries[:50]:  # 限制每次采集数量
                item = {
                    'title': entry.title if hasattr(entry, 'title') else '无标题',
                    'content': '',
                    'url': entry.get('link', ''),
                    'published_at': None
                }
                
                # 获取内容
                if hasattr(entry, 'summary'):
                    item['content'] = entry.summary
                elif hasattr(entry, 'content') and len(entry.content) > 0:
                    item['content'] = entry.content[0].get('value', '')
                
                # 获取发布时间
                if hasattr(entry, 'published_parsed') and entry.published_parsed:
                    try:
                        item['published_at'] = datetime(*entry.published_parsed[:6])
                    except:
                        item['published_at'] = datetime.now()
                else:
                    item['published_at'] = datetime.now()
                
                items.append(item)
            
            logger.info(f"RSS 采集成功：{source.name} - {len(items)} 条")
        except Exception as e:
            logger.error(f"RSS 采集失败 {source.name}: {e}")
        return items


class WebCollector(BaseCollector):
    """网页采集器"""
    
    def collect(self, source) -> List[dict]:
        items = []
        try:
            headers = {'User-Agent': 'Mozilla/5.0'}
            response = requests.get(source.url, headers=headers, timeout=30)
            response.raise_for_status()
            content = response.text[:50000]  # 限制长度
            
            item = {
                'title': source.name,
                'content': content,
                'url': source.url,
                'published_at': datetime.now()
            }
            items.append(item)
        except Exception as e:
            logger.error(f"网页采集失败 {source.name}: {e}")
        return items


class LocalFileCollector(BaseCollector):
    """本地文件采集器"""
    
    def collect(self, source) -> List[dict]:
        items = []
        try:
            path = Path(source.path).expanduser()
            if not path.exists():
                logger.warning(f"路径不存在：{source.path}")
                return items
            
            extensions = source.extensions or ['.txt', '.md']
            for file_path in path.rglob('*'):
                if file_path.suffix in extensions:
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                        item = {
                            'title': file_path.name,
                            'content': content,
                            'url': str(file_path),
                            'published_at': datetime.fromtimestamp(file_path.stat().st_mtime)
                        }
                        items.append(item)
                    except Exception as e:
                        logger.warning(f"读取文件失败 {file_path}: {e}")
        except Exception as e:
            logger.error(f"本地文件采集失败 {source.name}: {e}")
        return items


class Collector:
    """采集管理器"""
    
    def __init__(self):
        self.db = Database()
        self.collectors = {
            'rss': RSSCollector(self.db),
            'web': WebCollector(self.db),
            'local': LocalFileCollector(self.db)
        }
    
    def collect_from_source(self, source) -> int:
        """从单个源采集"""
        collector = self.collectors.get(source.source_type)
        if collector:
            items = collector.collect(source)
            if items:
                collector.save_items(source, items)
            return len(items)
        logger.warning(f"未知的采集类型：{source.source_type}")
        return 0
    
    def collect_all(self) -> int:
        """从所有启用的源采集"""
        sources = self.db.get_all_sources()
        logger.info(f"找到 {len(sources)} 个启用的情报源")
        total = 0
        for source in sources:
            logger.info(f"开始采集：{source.name}")
            count = self.collect_from_source(source)
            logger.info(f"采集完成：{source.name} - {count} 条")
            total += count
        return total
    
    def start_scheduler(self):
        """启动定时采集调度器"""
        import schedule
        sources = self.db.get_all_sources()
        for source in sources:
            interval = source.interval or 3600
            schedule.every(interval).seconds.do(
                self.collect_from_source, source
            ).tag(f"source_{source.id}")
        logger.info("采集调度器已启动")
        while True:
            schedule.run_pending()
            time.sleep(60)