"""
测试修复后的爬虫是否解决了卡住问题
"""
import sys
import os
import time

# 添加backend目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.taobao import TaobaoCommentCrawler


def test_crawler():
    """测试爬虫修复效果"""
    print("=" * 60)
    print("测试修复后的淘宝爬虫")
    print("=" * 60)
    
    # 创建爬虫实例（非无头模式以便观察）
    crawler = TaobaoCommentCrawler(headless=False)
    
    # 测试商品ID（从debug目录中的文件名提取的测试ID）
    test_item_ids = [
        "678337265789",  # 淘宝商品
        "696692165026",  # 另一个测试商品
    ]
    
    for item_id in test_item_ids:
        print(f"\n{'='*60}")
        print(f"测试商品ID: {item_id}")
        print(f"{'='*60}")
        
        start_time = time.time()
        
        try:
            # 爬取评论（按每页约20条估算，先抓取20条用于测试）
            comments = crawler.crawl_comments(
                item_id=item_id,
                max_comments=20,
                progress_callback=lambda c, t, m: print(f"  [进度] {c}/{t}: {m}")
            )
            
            elapsed = time.time() - start_time
            print(f"\n✓ 测试完成！耗时: {elapsed:.1f}秒")
            print(f"✓ 获取到 {len(comments)} 条评论")
            
            # 显示前3条评论
            if comments:
                print("\n前3条评论预览:")
                for i, comment in enumerate(comments[:3], 1):
                    content = comment.get('content', '')[:50]
                    print(f"  {i}. {content}...")
            
        except Exception as e:
            elapsed = time.time() - start_time
            print(f"\n✗ 测试失败！耗时: {elapsed:.1f}秒")
            print(f"✗ 错误: {e}")
            import traceback
            traceback.print_exc()
    
    # 关闭浏览器
    crawler.close()
    
    print(f"\n{'='*60}")
    print("测试完成")
    print(f"{'='*60}")


if __name__ == '__main__':
    test_crawler()
