"""
评论爬虫模块
支持多个电商平台的评论爬取
"""
from .taobao import TaobaoCommentCrawler, extract_item_id

__all__ = ['TaobaoCommentCrawler', 'extract_item_id']
