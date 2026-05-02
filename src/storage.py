# src/storage.py
"""数据库存储模块"""

from datetime import datetime, timedelta
from typing import List
from pathlib import Path
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, Float, DateTime, Boolean, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, joinedload
from src.config import config  # 正确导入配置实例

Base = declarative_base()

# ====== 模型定义 ======
class SourceConfig(Base):
    __tablename__ = 'source_configs'

    id = Column(Integer, primary_key=True)
    name = Column(String(255))
    source_type = Column(String(50))
    url = Column(String(255), nullable=True)
    path = Column(String(255), nullable=True)
    interval = Column(Integer, default=3600)
    rating = Column(String(10), default='B')
    enabled = Column(Boolean, default=True)
    last_fetch = Column(DateTime, default=None)

    items = relationship("IntelligenceItem", back_populates="source")


class IntelligenceItem(Base):
    __tablename__ = 'intelligence_items'

    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey('source_configs.id'))
    title = Column(String(255))
    content = Column(Text, nullable=True)
    url = Column(String(255), nullable=True)
    published_at = Column(DateTime, default=datetime.now)
    processed = Column(Boolean, default=False)
    confidence_score = Column(Float, default=0.0)
    rating = Column(String(10), default='B')
    summary = Column(Text, nullable=True)

    source = relationship("SourceConfig", back_populates="items")


class Entity(Base):
    __tablename__ = 'entities'

    id = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True)
    type = Column(String(50))


class Tag(Base):
    __tablename__ = 'tags'

    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True)


class ItemTag(Base):
    __tablename__ = 'item_tags'

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("intelligence_items.id"))
    tag_id = Column(Integer, ForeignKey("tags.id"))


# ====== 数据库管理类 ======
class Database:
    """数据库管理类"""

    def __init__(self, db_url: str = None):
        if db_url is None:
            db_config = config.database  # 使用配置实例
            if db_config.get('type') == 'postgresql':
                pg = db_config.get('postgresql', {})
                db_url = f"postgresql://{pg.get('user')}:{pg.get('password')}@{pg.get('host')}:{pg.get('port')}/{pg.get('database')}"
            else:
                sqlite_path = db_config.get('sqlite', {}).get('path', './data/intel.db')
                db_url = f"sqlite:///{sqlite_path}"

        if db_url.startswith('sqlite:///'):
            db_path = db_url.replace('sqlite:///', '')
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        self.engine = create_engine(db_url, echo=False)
        self.Session = sessionmaker(bind=self.engine)

    def create_tables(self):
        Base.metadata.create_all(self.engine)

    def get_session(self):
        return self.Session()

    # ====== 情报相关方法 ======
    def get_timeline(self, days: int = 30) -> List[IntelligenceItem]:
        session = self.get_session()
        try:
            cutoff = datetime.now() - timedelta(days=days)
            items = session.query(IntelligenceItem).options(
                joinedload(IntelligenceItem.source)
            ).filter(IntelligenceItem.published_at >= cutoff).order_by(
                IntelligenceItem.published_at.desc()
            ).all()
            return items
        finally:
            session.close()

    def search_items(self, query: str, limit: int = 50) -> List[IntelligenceItem]:
        session = self.get_session()
        try:
            items = session.query(IntelligenceItem).options(
                joinedload(IntelligenceItem.source)
            ).filter(
                (IntelligenceItem.title.contains(query)) |
                (IntelligenceItem.content.contains(query))
            ).limit(limit).all()
            return items
        finally:
            session.close()

    def get_unprocessed_items(self, limit: int = 100) -> List[IntelligenceItem]:
        session = self.get_session()
        try:
            items = session.query(IntelligenceItem).options(
                joinedload(IntelligenceItem.source)
            ).filter(IntelligenceItem.processed == False).limit(limit).all()
            return items
        finally:
            session.close()

    def get_statistics(self) -> dict:
        session = self.get_session()
        try:
            total_items = session.query(IntelligenceItem).count()
            processed_items = session.query(IntelligenceItem).filter(
                IntelligenceItem.processed == True
            ).count()
            total_sources = session.query(SourceConfig).count()
            enabled_sources = session.query(SourceConfig).filter(
                SourceConfig.enabled == True
            ).count()
            return {
                'total_items': total_items,
                'processed_items': processed_items,
                'pending_items': total_items - processed_items,
                'total_sources': total_sources,
                'enabled_sources': enabled_sources
            }
        finally:
            session.close()

    def get_all_sources(self) -> List[SourceConfig]:
        session = self.get_session()
        try:
            sources = session.query(SourceConfig).filter(
                SourceConfig.enabled == True
            ).all()
            return sources
        finally:
            session.close()

    def add_source(self, name: str, source_type: str, **kwargs) -> SourceConfig:
        session = self.get_session()
        try:
            source = SourceConfig(
                name=name,
                source_type=source_type,
                url=kwargs.get('url'),
                path=kwargs.get('path'),
                interval=kwargs.get('interval', 3600),
                rating=kwargs.get('rating', 'B'),
                enabled=kwargs.get('enabled', True)
            )
            session.add(source)
            session.commit()
            return source
        finally:
            session.close()

    def add_item(self, source_id: int, title: str, content: str = None, **kwargs) -> IntelligenceItem:
        session = self.get_session()
        try:
            item = IntelligenceItem(
                source_id=source_id,
                title=title,
                content=content,
                url=kwargs.get('url'),
                published_at=kwargs.get('published_at'),
                rating=kwargs.get('rating')
            )
            session.add(item)
            session.commit()
            return item
        finally:
            session.close()

    def update_source_fetch_time(self, source_id: int):
        session = self.get_session()
        try:
            session.query(SourceConfig).filter(
                SourceConfig.id == source_id
            ).update({'last_fetch': datetime.now()})
            session.commit()
        finally:
            session.close()

    def mark_item_processed(self, item_id: int, confidence: float = 0.0):
        session = self.get_session()
        try:
            session.query(IntelligenceItem).filter(
                IntelligenceItem.id == item_id
            ).update({'processed': True, 'confidence_score': confidence})
            session.commit()
        finally:
            session.close()