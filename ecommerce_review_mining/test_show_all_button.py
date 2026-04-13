"""
测试"查看全部评价"按钮识别和点击功能
"""
import sys
import os

# 添加backend到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from crawler.taobao import TaobaoCommentCrawler


def test_show_all_button():
    """测试点击'查看全部评价'按钮"""
    print("=" * 60)
    print("测试'查看全部评价'按钮功能")
    print("=" * 60)
    
    # 测试商品ID（使用一个淘宝商品）
    test_item_id = input("请输入淘宝商品ID或链接（直接回车使用默认测试商品）: ").strip()
    if not test_item_id:
        test_item_id = "977205225924"  # 默认测试商品
        print(f"使用默认测试商品ID: {test_item_id}")
    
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
        
        # 访问商品页面
        url = f'https://item.taobao.com/item.htm?id={test_item_id}'
        print(f"\n访问商品页面: {url}")
        crawler.driver.get(url)
        
        # 等待页面加载
        import time
        time.sleep(5)
        
        # 测试1: 点击用户评价标签
        print("\n" + "-" * 40)
        print("测试1: 点击'用户评价'标签")
        print("-" * 40)
        result1 = crawler._click_comment_tab()
        print(f"点击用户评价标签结果: {'成功' if result1 else '失败'}")
        
        # 等待标签页切换
        time.sleep(3)
        
        # 测试2: 点击"查看全部评价"按钮
        print("\n" + "-" * 40)
        print("测试2: 点击'查看全部评价'按钮")
        print("-" * 40)
        result2 = crawler._click_show_all_comments()
        print(f"点击'查看全部评价'按钮结果: {'成功' if result2 else '失败'}")
        
        # 检查当前URL
        current_url = crawler.driver.current_url
        print(f"\n当前页面URL: {current_url}")
        
        if 'rate.taobao.com' in current_url or 'rate.tmall.com' in current_url:
            print("✓ 已成功跳转到评价详情页面！")
        else:
            print("✗ 未跳转到评价详情页面")
        
        # 测试3: 尝试提取评论
        print("\n" + "-" * 40)
        print("测试3: 提取评论")
        print("-" * 40)
        comments = crawler._extract_comments("测试商品", test_item_id)
        print(f"提取到 {len(comments)} 条评论")
        
        # 显示前3条评论
        if comments:
            print("\n前3条评论预览:")
            for i, comment in enumerate(comments[:3], 1):
                print(f"\n--- 评论 {i} ---")
                content = comment.get('content', '')
                print(f"内容: {content[:100]}..." if len(content) > 100 else f"内容: {content}")
        
        # 保持浏览器打开，方便查看结果
        print("\n" + "=" * 60)
        print("测试完成！按Enter键关闭浏览器...")
        print("=" * 60)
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
    test_show_all_button()