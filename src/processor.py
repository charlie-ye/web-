"""情报处理模块"""
import logging
from typing import List, Tuple
import spacy
from src.storage import Database, Entity, Tag, ItemTag
from src.config import config
from src.storage import Database, IntelligenceItem, SourceConfig, Entity, Tag, ItemTag

db = Database()
db.create_tables()  # 初始化数据库表


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ProcessorManager:
    """处理器管理器"""
    
    def __init__(self, db: Database = None):
        self.db = db or Database()
        self.nlp = None
        self._load_nlp_model()
    
    def _load_nlp_model(self):
        """加载 NLP 模型"""
        model_name = config.processing.get('entity_extraction', {}).get(
            'model', 'zh_core_web_sm'
        )
        try:
            self.nlp = spacy.load(model_name)
            logger.info(f"NLP 模型已加载：{model_name}")
        except OSError:
            logger.warning(f"NLP 模型未找到：{model_name}，实体提取将跳过")
            self.nlp = None
    
    def process_all_unprocessed(self) -> int:
        """处理所有未处理的情报"""
        items = self.db.get_unprocessed_items()
        count = 0
        for item in items:
            self.process_item(item)
            count += 1
        return count
    
    def process_item(self, item):
        """处理单条情报"""
        try:
            # 1. 实体提取
            entities = self._extract_entities(item.content or item.title)
            
            # 2. 摘要生成
            summary = self._generate_summary(item.content)
            
            # 3. 自动标签
            tags = self._generate_tags(item.content or item.title)
            
            # 4. 置信度评分
            confidence = self._calculate_confidence(item, entities, tags)
            
            # 保存到数据库
            self._save_processing_results(item, entities, summary, tags, confidence)
            
            logger.info(f"情报处理完成：{item.id}")
        except Exception as e:
            logger.error(f"情报处理失败 {item.id}: {e}")
    
    def _extract_entities(self, text: str) -> List[Tuple[str, str, float]]:
        """提取实体"""
        if not self.nlp or not text:
            return []
        
        doc = self.nlp(text[:10000])  # 限制长度
        entities = []
        for ent in doc.ents:
            entities.append((ent.text, ent.label_, 0.9))
        return entities
    
    def _generate_summary(self, text: str, max_sentences: int = 3) -> str:
        """生成摘要"""
        if not text:
            return ""
        
        config_sum = config.processing.get('summarization', {})
        if not config_sum.get('enabled', True):
            return ""
        
        max_sentences = config_sum.get('extractive_sentences', 3)
        
        # 简单抽取式摘要（按句子分割取前几句）
        sentences = text.replace('。', '。\n').replace('！', '！\n').replace('？', '？\n').split('\n')
        sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
        summary = '。'.join(sentences[:max_sentences])
        return summary
    
    def _generate_tags(self, text: str) -> List[str]:
        """生成标签"""
        if not text:
            return []
        
        config_tag = config.processing.get('auto_tagging', {})
        if not config_tag.get('enabled', True):
            return []
        
        # 简单关键词提取（频率统计）
        words = text.replace('\n', ' ').split()
        word_freq = {}
        for word in words:
            if len(word) >= 2:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # 取频率最高的 5 个词作为标签
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        tags = [w[0] for w in sorted_words[:5]]
        return tags
    
    def _calculate_confidence(self, item, entities: List, tags: List) -> float:
        """计算置信度"""
        score = 0.5  # 基础分
        
        # 有实体加分
        if entities:
            score += 0.2
        
        # 有标签加分
        if tags:
            score += 0.1
        
        # 内容长度加分
        if item.content and len(item.content) > 500:
            score += 0.1
        
        # 源评级加分
        if item.rating == 'A':
            score += 0.1
        elif item.rating == 'B':
            score += 0.05
        
        return min(score, 1.0)
    
    def _save_processing_results(self, item, entities, summary, tags, confidence):
        """保存处理结果"""
        session = self.db.get_session()
        try:
            # 保存实体
            for name, entity_type, conf in entities:
                entity = Entity(
                    item_id=item.id,
                    name=name,
                    entity_type=entity_type,
                    confidence=conf
                )
                session.add(entity)
            
            # 保存标签
            for tag_name in tags:
                tag = session.query(Tag).filter(Tag.name == tag_name).first()
                if not tag:
                    tag = Tag(name=tag_name)
                    session.add(tag)
                session.flush()
                
                item_tag = ItemTag(item_id=item.id, tag_id=tag.id)
                session.add(item_tag)
            
            # 更新情报
            item.summary = summary
            item.confidence_score = confidence
            item.processed = True
            session.commit()
        finally:
            session.close()