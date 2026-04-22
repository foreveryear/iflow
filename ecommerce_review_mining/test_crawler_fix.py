#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试修复后的爬虫功能
测试重定向处理和评论提取
"""

import sys
import os

# 添加backend目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from crawler.taobao import TaobaoCommentCrawler


def test_crawler():
    """测试爬虫功能"""
    print("=" * 60)
    print("测试修复后的淘宝评论爬虫")
    print("=" * 60)
    
    # 初始化爬虫（非无头模式以便观察）
    crawler = TaobaoCommentCrawler(headless=False)
    
    # 测试商品ID（可以从debug目录中的文件名提取）
    test_item_ids = [
        "678337265789",  # 淘宝商品
        # "1002252792945",  # 另一个测试商品
    ]
    
    for item_id in test_item_ids:
        print(f"\n{'='*60}")
        print(f"测试商品ID: {item_id}")
        print(f"{'='*60}")
        
        try:
            # 爬取评论（按每页约20条估算，先抓取20条用于测试）
            comments = crawler.crawl_comments(
                item_id=item_id,
                max_comments=20,
                progress_callback=lambda cur, total, msg: print(f"  进度: {cur}/{total} - {msg}")
            )
            
            print(f"\n✓ 测试完成！获取到 {len(comments)} 条评论")
            
            # 显示前3条评论
            for i, comment in enumerate(comments[:3]):
                print(f"\n评论 {i+1}:")
                print(f"  内容: {comment['content'][:80]}...")
                print(f"  时间: {comment.get('review_time', 'N/A')}")
                
        except Exception as e:
            print(f"\n✗ 测试失败: {e}")
            import traceback
            traceback.print_exc()
    
    # 关闭浏览器
    print(f"\n{'='*60}")
    print("关闭浏览器...")
    print(f"{'='*60}")
    crawler.close()


def test_redirect_handling():
    """测试重定向处理功能"""
    print("=" * 60)
    print("测试重定向处理")
    print("=" * 60)
    
    crawler = TaobaoCommentCrawler(headless=False)
    
    # 测试短链接
    short_urls = [
        # 这里可以添加实际的短链接进行测试
        # "https://m.tb.cn/h.example",
    ]
    
    if not short_urls:
        print("【提示】未配置短链接测试，跳过此测试")
        return
    
    for url in short_urls:
        print(f"\n测试短链接: {url}")
        try:
            comments = crawler.crawl_comments(url, max_comments=20)
            print(f"✓ 成功获取 {len(comments)} 条评论")
        except Exception as e:
            print(f"✗ 失败: {e}")
    
    crawler.close()


if __name__ == '__main__':
    print("淘宝评论爬虫修复测试")
    print("=" * 60)
    print("1. 测试普通商品ID")
    print("2. 测试短链接重定向（如配置了短链接）")
    print("=" * 60)
    
    # 运行主要测试
    test_crawler()
    
    # 可选：测试重定向
    # test_redirect_handling()
    
    print("\n" + "=" * 60)
    print("所有测试完成！")
    print("=" * 60)