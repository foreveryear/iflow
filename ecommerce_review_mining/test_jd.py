#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东评论爬取测试
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from crawler.taobao import TaobaoCommentCrawler, extract_item_id

def test_jd_crawler():
    """测试京东爬虫"""
    print("=" * 60)
    print("京东评论爬取测试")
    print("=" * 60)
    
    # 京东商品URL（从截图中的商品）
    # 注意：这里使用一个示例商品ID，用户需要替换为实际的商品ID
    test_url = input("请输入京东商品链接或ID（或按回车使用测试ID: 100025000000）: ").strip()
    
    if not test_url:
        test_url = "https://item.jd.com/100025000000.html"
    
    item_id, platform = extract_item_id(test_url)
    
    if not item_id:
        print("无法解析商品ID，请检查链接格式")
        return
    
    print(f"\n测试商品:")
    print(f"  URL/输入: {test_url}")
    print(f"  商品ID: {item_id}")
    print(f"  平台: {platform}")
    
    if platform != 'jd':
        print(f"\n警告：检测到的平台是 {platform}，不是京东")
        response = input("是否继续测试? (y/n): ")
        if response.lower() != 'y':
            return
    
    print("\n" + "=" * 60)
    print("开始爬取（非后台模式，方便观察）")
    print("=" * 60)
    
    try:
        with TaobaoCommentCrawler(headless=False) as crawler:
            # 京东不需要登录
            print("\n京东商品，无需登录")
            
            # 爬取评论（按每页约20条估算，先抓取20条用于测试）
            comments = crawler.crawl_comments(item_id, max_comments=20, platform='jd')
            
            print("\n" + "=" * 60)
            print(f"爬取完成！共获取 {len(comments)} 条评论")
            print("=" * 60)
            
            if comments:
                print("\n前5条评论预览:")
                for i, comment in enumerate(comments[:5], 1):
                    print(f"\n--- 评论 {i} ---")
                    content = comment['content']
                    # 截断过长的内容
                    if len(content) > 100:
                        content = content[:100] + "..."
                    print(f"内容: {content}")
            else:
                print("\n未能获取到评论，可能原因:")
                print("1. 页面结构已改变，需要进一步调整选择器")
                print("2. 商品没有评论")
                print("3. 网络或页面加载问题")
                print("\n建议运行 debug_jd.py 查看页面实际结构")
                
    except Exception as e:
        print(f"\n测试过程出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    test_jd_crawler()
    input("\n按回车键退出...")
