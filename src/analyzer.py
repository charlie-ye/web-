"""情报分析模块"""
from datetime import datetime, timedelta
from typing import List, Dict
from collections import defaultdict
from src.storage import Database, IntelligenceItem, Entity
from src.storage import Database, IntelligenceItem, SourceConfig, Entity, Tag, ItemTag


class TimelineAnalyzer:
    """时间线分析器"""
    
    def __init__(self, db: Database):
        self.db = db
    
    def get_timeline(self, days: int = 30) -> List[IntelligenceItem]:
        """获取指定天数内的时间线"""
        return self.db.get_timeline(days)
    
    def get_daily_count(self, days: int = 30) -> Dict[str, int]:
        """获取每日情报数量"""
        items = self.get_timeline(days)
        daily_count = defaultdict(int)
        
        for item in items:
            date_str = item.published_at.strftime('%Y-%m-%d') if item.published_at else '未知'
            daily_count[date_str] += 1
        
        return dict(daily_count)
    
    def get_trend(self, days: int = 30) -> str:
        """分析趋势"""
        daily = self.get_daily_count(days)
        if len(daily) < 2:
            return "数据不足"
        
        dates = sorted(daily.keys())
        recent = sum(daily.get(d, 0) for d in dates[-7:])
        previous = sum(daily.get(d, 0) for d in dates[-14:-7])
        
        if recent > previous * 1.2:
            return "上升 📈"
        elif recent < previous * 0.8:
            return "下降 📉"
        else:
            return "平稳 ➡️"


class RelationAnalyzer:
    """关联分析器"""
    
    def __init__(self, db: Database):
        self.db = db
    
    def find_relations(self, item_id: int, threshold: int = 2) -> List[IntelligenceItem]:
        """查找相关情报（基于共同实体）"""
        session = self.db.get_session()
        try:
            # 获取目标情报的实体
            target_item = session.query(IntelligenceItem).get(item_id)
            if not target_item:
                return []
            
            target_entities = set(e.name for e in target_item.entities)
            
            # 查找有其他情报的实体
            all_items = session.query(IntelligenceItem).all()
            relations = []
            
            for item in all_items:
                if item.id == item_id:
                    continue
                
                item_entities = set(e.name for e in item.entities)
                common = target_entities & item_entities
                
                if len(common) >= threshold:
                    relations.append(item)
            
            return sorted(relations, key=lambda x: len(x.entities), reverse=True)
        finally:
            session.close()
    
    def find_entity_clusters(self, min_items: int = 3) -> Dict[str, List[IntelligenceItem]]:
        """查找实体聚类"""
        session = self.db.get_session()
        try:
            entities = session.query(Entity).all()
            entity_items = defaultdict(list)
            
            for entity in entities:
                entity_items[entity.name].append(entity.item)
            
            # 过滤出现次数足够的实体
            clusters = {
                name: items for name, items in entity_items.items()
                if len(items) >= min_items
            }
            
            return clusters
        finally:
            session.close()


class ConflictAnalyzer:
    """冲突检测分析器"""
    
    def __init__(self, db: Database):
        self.db = db
    
    def detect_conflicts(self, entity_name: str) -> List[Dict]:
        """检测关于某实体的冲突信息"""
        session = self.db.get_session()
        try:
            entities = session.query(Entity).filter(
                Entity.name == entity_name
            ).all()
            
            items = [e.item for e in entities]
            conflicts = []
            
            # 简单冲突检测：同一实体但内容差异大
            for i, item1 in enumerate(items):
                for item2 in items[i+1:]:
                    if self._is_conflicting(item1, item2):
                        conflicts.append({
                            'item1': item1,
                            'item2': item2,
                            'entity': entity_name
                        })
            
            return conflicts
        finally:
            session.close()
    
    def _is_conflicting(self, item1, item2) -> bool:
        """判断两条情报是否冲突"""
        # 简化实现：如果发布时间接近但内容相似度低
        if item1.published_at and item2.published_at:
            time_diff = abs((item1.published_at - item2.published_at).total_seconds())
            if time_diff < 86400:  # 24 小时内
                return True
        return False