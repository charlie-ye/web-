"""Streamlit Web 界面"""
import streamlit as st
from datetime import datetime
import sys
import os
import pandas as pd
from src.storage import Database, IntelligenceItem, SourceConfig, Entity, Tag, ItemTag

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.collector import Collector
from src.processor import ProcessorManager
from src.analyzer import TimelineAnalyzer, RelationAnalyzer
from src.output import MarkdownExporter

st.set_page_config(
    page_title="个人情报平台",
    page_icon="🎓",
    layout="wide"
)

# 初始化数据库
@st.cache_resource
def get_db():
    return Database()

db = get_db()

# 侧边栏导航
st.sidebar.title("🎓 个人情报平台")
page = st.sidebar.radio(
    "导航",
    ["仪表盘", "情报列表", "情报源管理", "采集", "处理", "分析", "导出"]
)

# 仪表盘
if page == "仪表盘":
    st.title("📊 仪表盘")
    
    # 统计信息
    stats = db.get_statistics()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("总情报数", stats['total_items'])
    col2.metric("已处理", stats['processed_items'])
    col3.metric("待处理", stats['pending_items'])
    col4.metric("启用源", stats['enabled_sources'])
    
    # 时间线趋势
    st.subheader("📈 情报趋势")
    analyzer = TimelineAnalyzer(db)
    daily_count = analyzer.get_daily_count(days=30)
    
    if daily_count:
        # 转换为 DataFrame，日期作为索引
        dates = list(daily_count.keys())
        counts = list(daily_count.values())
        df = pd.DataFrame({"每日情报数": counts}, index=pd.to_datetime(dates))
        st.bar_chart(df)
    
    # 最近情报
    st.subheader("📰 最近情报")
    recent_items = db.get_timeline(days=7)
    for item in recent_items[:10]:
        with st.expander(f"{item.title} ({item.confidence_score:.2f})"):
            st.write(f"**来源**: {item.source.name if item.source else '未知'}")
            st.write(f"**时间**: {item.published_at}")
            st.write(f"**摘要**: {item.summary or '无摘要'}")

# 情报列表
elif page == "情报列表":
    st.title("📰 情报列表")
    
    # 搜索
    search_query = st.text_input("🔍 搜索情报")
    
    if search_query:
        items = db.search_items(search_query)
    else:
        items = db.get_timeline(days=30)
    
    st.write(f"共找到 {len(items)} 条情报")
    
    for item in items:
        with st.container():
            st.subheader(item.title)
            col1, col2, col3 = st.columns(3)
            col1.write(f"**来源**: {item.source.name if item.source else '未知'}")
            col2.write(f"**置信度**: {item.confidence_score:.2f}")
            col3.write(f"**时间**: {item.published_at}")
            st.write(item.summary or (item.content[:200] + "..."))
            st.divider()

# 情报源管理
elif page == "情报源管理":
    st.title("📡 情报源管理")
    
    sources = db.get_all_sources()
    for source in sources:
        with st.expander(f"{source.name} ({source.source_type})"):
            st.write(f"**URL/路径**: {source.url or source.path}")
            st.write(f"**采集间隔**: {source.interval}秒")
            st.write(f"**评级**: {source.rating}")
            st.write(f"**上次采集**: {source.last_fetch}")
    
    # 添加新源
    st.subheader("➕ 添加新情报源")
    with st.form("add_source"):
        name = st.text_input("名称")
        source_type = st.selectbox("类型", ["rss", "web", "local"])
        url = st.text_input("URL/路径")
        interval = st.number_input("采集间隔（秒）", min_value=60, value=3600)
        rating = st.selectbox("评级", ["A", "B", "C", "D"])
        
        submitted = st.form_submit_button("添加")
        if submitted and name:
            db.add_source(
                name=name,
                source_type=source_type,
                url=url if source_type in ['rss', 'web'] else None,
                path=url if source_type == 'local' else None,
                interval=interval,
                rating=rating
            )
            st.success("情报源已添加!")
            st.experimental_rerun()

# 采集
elif page == "采集":
    st.title("📥 采集")
    
    if st.button("🔄 立即采集所有源"):
        collector = Collector()
        count = collector.collect_all()
        st.success(f"采集完成！共获取 {count} 条情报")
        st.experimental_rerun()
    
    st.subheader("采集状态")
    sources = db.get_all_sources()
    for source in sources:
        col1, col2 = st.columns(2)
        col1.write(f"**{source.name}**")
        col2.write(f"上次采集：{source.last_fetch}")

# 处理
elif page == "处理":
    st.title("⚙️ 处理")
    
    unprocessed = db.get_unprocessed_items()
    st.write(f"待处理情报：{len(unprocessed)} 条")
    
    if st.button("🔄 处理所有待处理情报"):
        processor = ProcessorManager(db)
        count = processor.process_all_unprocessed()
        st.success(f"处理完成！共处理 {count} 条情报")
        st.experimental_rerun()

# 分析
elif page == "分析":
    st.title("🔍 分析")
    
    # 时间线分析
    st.subheader("📅 时间线分析")
    days = st.slider("天数", 7, 90, 30)
    analyzer = TimelineAnalyzer(db)
    trend = analyzer.get_trend(days)
    st.write(f"趋势：{trend}")
    
    # 关联分析
    st.subheader("🔗 关联分析")
    item_id = st.number_input("输入情报 ID", min_value=1, value=1)
    if st.button("查找关联"):
        relation_analyzer = RelationAnalyzer(db)
        relations = relation_analyzer.find_relations(item_id)
        st.write(f"找到 {len(relations)} 条相关情报")
        for rel in relations[:5]:
            st.write(f"- {rel.title}")

# 导出
elif page == "导出":
    st.title("📤 导出")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Markdown 导出")
        min_conf = st.slider("最小置信度", 0.0, 1.0, 0.5, 0.1)
        if st.button("导出 Markdown"):
            exporter = MarkdownExporter(db)
            files = exporter.export_by_filter(min_confidence=min_conf)
            st.success(f"导出 {len(files)} 个文件")
    
    with col2:
        st.subheader("Obsidian 同步")
        if st.button("同步到 Obsidian"):
            from src.output import ObsidianSync
            sync = ObsidianSync(db)
            count = sync.sync(min_confidence=0.5)
            st.success(f"同步 {count} 条情报")