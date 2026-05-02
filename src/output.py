"""输出模块"""
import os
import json
from datetime import datetime
from pathlib import Path
from typing import List
from src.storage import Database, IntelligenceItem
from src.config import config
from src.storage import Database, IntelligenceItem, SourceConfig, Entity, Tag, ItemTag


class MarkdownExporter:
    """Markdown 导出器"""
    
    def __init__(self, db: Database):
        self.db = db
        self.output_dir = config.output.get('markdown_dir', './output/markdown')
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
    
    def export_item(self, item_id: int, output_dir: str = None) -> str:
        """导出单条情报"""
        session = self.db.get_session()
        try:
            item = session.query(IntelligenceItem).get(item_id)
            if not item:
                raise ValueError(f"情报不存在：{item_id}")
            
            output_dir = output_dir or self.output_dir
            filepath = self._generate_filepath(item, output_dir)
            
            content = self._format_markdown(item)
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return filepath
        finally:
            session.close()
    
    def export_by_filter(self, output_dir: str = None, min_confidence: float = 0.0) -> List[str]:
        """批量导出"""
        session = self.db.get_session()
        try:
            items = session.query(IntelligenceItem).filter(
                IntelligenceItem.confidence_score >= min_confidence
            ).all()
            
            output_dir = output_dir or self.output_dir
            files = []
            for item in items:
                filepath = self.export_item(item.id, output_dir)
                files.append(filepath)
            
            return files
        finally:
            session.close()
    
    def _generate_filepath(self, item, output_dir: str) -> str:
        """生成文件路径"""
        date_str = item.published_at.strftime('%Y%m%d') if item.published_at else datetime.now().strftime('%Y%m%d')
        safe_title = "".join(c for c in item.title if c.isalnum() or c in ' -_')[:50]
        filename = f"{date_str}_{safe_title}.md"
        return os.path.join(output_dir, filename)
    
    def _format_markdown(self, item: IntelligenceItem) -> str:
        """格式化 Markdown 内容"""
        tags = ', '.join(t.name for t in item.tags) if item.tags else '无标签'
        entities = ', '.join(e.name for e in item.entities) if item.entities else '无实体'
        
        content = f"""# {item.title}

## 元数据
- **来源**: {item.source.name if item.source else '未知'}
- **发布时间**: {item.published_at or '未知'}
- **采集时间**: {item.collected_at}
- **置信度**: {item.confidence_score:.2f}
- **标签**: {tags}

## 实体
{entities}

## 摘要
{item.summary or '无摘要'}

## 正文
{item.content or '无内容'}

## 链接
{item.url or '无链接'}

---
*由个人情报平台自动生成*
"""
        return content


class ObsidianSync:
    """Obsidian 同步器"""
    
    def __init__(self, db: Database, obsidian_dir: str = None):
        self.db = db
        self.obsidian_dir = obsidian_dir or config.output.get('obsidian_dir', '~/Documents/Obsidian/Intel')
        self.obsidian_dir = os.path.expanduser(self.obsidian_dir)
        Path(self.obsidian_dir).mkdir(parents=True, exist_ok=True)
    
    def sync(self, min_confidence: float = 0.5) -> int:
        """同步情报到 Obsidian"""
        session = self.db.get_session()
        try:
            items = session.query(IntelligenceItem).filter(
                IntelligenceItem.confidence_score >= min_confidence,
                IntelligenceItem.processed == True
            ).all()
            
            count = 0
            exporter = MarkdownExporter(self.db)
            
            for item in items:
                try:
                    exporter.export_item(item.id, self.obsidian_dir)
                    count += 1
                except Exception as e:
                    print(f"同步失败 {item.id}: {e}")
            
            return count
        finally:
            session.close()


class JSONExporter:
    """JSON 导出器"""
    
    def __init__(self, db: Database):
        self.db = db
    
    def export_all(self, filepath: str = './output/data.json'):
        """导出所有情报为 JSON"""
        session = self.db.get_session()
        try:
            items = session.query(IntelligenceItem).all()
            data = []
            
            for item in items:
                data.append({
                    'id': item.id,
                    'title': item.title,
                    'content': item.content,
                    'summary': item.summary,
                    'url': item.url,
                    'published_at': item.published_at.isoformat() if item.published_at else None,
                    'confidence_score': item.confidence_score,
                    'tags': [t.name for t in item.tags],
                    'entities': [(e.name, e.entity_type) for e in item.entities]
                })
            
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            return filepath
        finally:
            session.close()