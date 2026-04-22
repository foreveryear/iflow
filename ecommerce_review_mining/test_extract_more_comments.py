"""
测试提取更多评论功能
验证是否能从完整评价页面获取超过2条评论
"""
import sys
import os

# 添加backend到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from crawler.taobao import TaobaoCommentCrawler


def test_extract_more_comments():
    """测试提取更多评论"""
    print("=" * 70)
    print("测试提取更多评论功能")
    print("=" * 70)
    
    # 测试商品ID（使用一个淘宝商品）
    test_item_id = input("请输入淘宝商品ID或链接（直接回车使用默认测试商品）: ").strip()
    if not test_item_id:
        test_item_id = "977205225924"  # 默认测试商品
        print(f"使用默认测试商品ID: {test_item_id}")
    
    max_pages = input("请输入要爬取的页数（默认3页）: ").strip()
    max_pages = int(max_pages) if max_pages.isdigit() else 3
    max_comments = max(20, max_pages * 20)
    
    # 初始化爬虫（非无头模式以便观察）
    crawler = TaobaoCommentCrawler(headless=False)
    
    try:
        # 初始化浏览器
        if not crawler.init_driver():
            print("浏览器初始化失败")
            return
        
        # 登录淘宝
        print("\n请登录淘宝...")
        if not crawler.login(wait_time=120):
            print("登录失败")
            return
        
        # 使用 crawl_comments 方法完整测试（按每页约20条估算）
        print(f"\n开始爬取商品 {test_item_id} 的评论，目标约 {max_comments} 条...")
        print("-" * 70)
        
        comments = crawler.crawl_comments(test_item_id, max_comments=max_comments)
        
        print("\n" + "=" * 70)
        print(f"爬取完成！共获取 {len(comments)} 条评论")
        print("=" * 70)
        
        # 显示前5条评论
        if comments:
            print("\n前5条评论预览:")
            print("-" * 70)
            for i, comment in enumerate(comments[:5], 1):
                print(f"\n--- 评论 {i} ---")
                content = comment.get('content', '')
                print(f"内容: {content[:150]}..." if len(content) > 150 else f"内容: {content}")
                if comment.get('user_name'):
                    print(f"用户: {comment['user_name']}")
                if comment.get('review_time'):
                    print(f"时间: {comment['review_time']}")
        else:
            print("\n未获取到任何评论")
        
        # 保存评论到文件
        if comments:
            save_option = input("\n是否保存评论到文件? (y/n): ").strip().lower()
            if save_option == 'y':
                import json
                from datetime import datetime
                
                filename = f"comments_{test_item_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(comments, f, ensure_ascii=False, indent=2)
                print(f"评论已保存到: {filename}")
        
        # 保持浏览器打开，方便查看结果
        print("\n" + "=" * 70)
        print("测试完成！按Enter键关闭浏览器...")
        print("=" * 70)
        input()
        
    except Exception as e:
        print(f"\n测试过程中出错: {e}")
        import traceback
        traceback.print_exc()
        
        print("\n按Enter键关闭浏览器...")
        input()
    
    finally:
        crawler.close()


if __name__ == '__main__':
    test_extract_more_comments()
