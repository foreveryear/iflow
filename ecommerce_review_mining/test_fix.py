#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速测试淘宝爬虫修复
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
import time

def test_selectors():
    """测试选择器是否能找到评论"""
    print("=" * 60)
    print("淘宝2025新版选择器测试")
    print("=" * 60)
    
    # 初始化浏览器
    options = Options()
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_experimental_option('excludeSwitches', ['enable-automation'])
    options.add_argument('--window-size=1920,1080')
    
    crawler_dir = os.path.join(os.path.dirname(__file__), 'backend', 'crawler')
    chromedriver_path = os.path.join(crawler_dir, 'chromedriver.exe')
    
    if os.path.exists(chromedriver_path):
        service = Service(executable_path=chromedriver_path)
        driver = webdriver.Chrome(service=service, options=options)
    else:
        driver = webdriver.Chrome(options=options)
    
    try:
        # 访问商品页面
        url = "https://item.taobao.com/item.htm?id=696692165026&mi_id=0000RMVh5YEbFeM4TpXOq4-cZ5Q8JrOISFrKNLCps3aXbF4&pvid=73a6949a-7cae-43e6-a9b6-fb4e18377e38&scm=1007.40986.467924.0&skuId=5737484273144&spm=a21bo.jianhua%2Fa.201876.d36.5af92a89sw6pyM&utparam=%7B%22item_ctr%22%3A0.03149387240409851%2C%22x_object_type%22%3A%22item%22%2C%22matchType%22%3A%22dm_interest%22%2C%22item_price%22%3A%2213.8%22%2C%22item_cvr%22%3A0.022457003593444824%2C%22umpCalled%22%3Atrue%2C%22pc_ctr%22%3A0.015299737453460693%2C%22pc_scene%22%3A%2220001%22%2C%22userId%22%3A2214199118927%2C%22ab_info%22%3A%2230986%23467924%230_30986%23528214%2358507_30986%23527799%2358418_30986%23537217%2360408_30986%23521582%2357267_30986%23543870%2358189_30986%23533297%2359487_30986%23528944%2357910_30986%23530923%2359037_30986%23532805%2359017_30986%23528109%2358485_30986%23537488%2360469_30986%23537987%2360586_30986%23538037%2360595%22%2C%22tpp_buckets%22%3A%2230986%23467924%230_30986%23528214%2358507_30986%23527799%2358418_30986%23537217%2360408_30986%23521582%2357267_30986%23543870%2358189_30986%23533297%2359487_30986%23528944%2357910_30986%23530923%2359037_30986%23532805%2359017_30986%23528109%2358485_30986%23537488%2360469_30986%23537987%2360586_30986%23538037%2360595%22%2C%22aplus_abtest%22%3A%22ef7e9b3dc19cdb9f625191f2e48e54fd%22%2C%22isLogin%22%3Atrue%2C%22abid%22%3A%22528214_527799_537217_521582_543870_533297_528944_530923_532805_528109_537488_537987_538037%22%2C%22pc_pvid%22%3A%2273a6949a-7cae-43e6-a9b6-fb4e18377e38%22%2C%22isWeekLogin%22%3Afalse%2C%22pc_alg_score%22%3A0.0637268072036%2C%22rn%22%3A15%2C%22item_ecpm%22%3A0%2C%22ump_price%22%3A%2213.8%22%2C%22isXClose%22%3Afalse%2C%22x_object_id%22%3A696692165026%7D&xxc=home_recommend"
        print(f"\n访问页面: {url}")
        driver.get(url)
        time.sleep(5)
        
        # 测试标签选择器
        print("\n1. 测试标签选择器...")
        tab_selectors = [
            '.tabTitleItem--z4AoobEz',
            '[class*="tabTitleItem--"]',
            '//span[contains(@class, "tabTitle") and contains(text(), "用户评价")]',
        ]
        
        for sel in tab_selectors:
            try:
                if sel.startswith('//'):
                    elems = driver.find_elements(By.XPATH, sel)
                else:
                    elems = driver.find_elements(By.CSS_SELECTOR, sel)
                if elems:
                    print(f"  ✓ 找到 {len(elems)} 个元素: {sel}")
                    for i, el in enumerate(elems[:3]):
                        text = el.text.strip() if el.text else ""
                        print(f"    - 标签 {i+1}: {text}")
            except Exception as e:
                print(f"  ✗ 失败 {sel}: {e}")
        
        # 尝试点击"用户评价"标签
        print("\n2. 尝试点击'用户评价'标签...")
        try:
            # 方法1: 直接查找包含"用户评价"文本的span
            tab_elems = driver.find_elements(By.XPATH, "//span[contains(text(), '用户评价')]")
            if tab_elems:
                for elem in tab_elems:
                    if elem.is_displayed():
                        print(f"  找到标签: {elem.text}")
                        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", elem)
                        time.sleep(1)
                        elem.click()
                        print("  ✓ 点击成功")
                        time.sleep(3)
                        break
        except Exception as e:
            print(f"  ✗ 点击失败: {e}")
        
        # 测试评论选择器
        print("\n3. 测试评论选择器...")
        comment_selectors = [
            ('.Comment--H5QmJwe9', '淘宝2025精确选择器'),
            ('[class*="Comment--"]', '通用Comment选择器'),
            ('.content--uonoOhaz', '评论内容选择器'),
            ('[class*="content--"]', '通用content选择器'),
            ('[data-tabindex="0"] [class*="Comment--"]', 'data-tabindex选择器'),
        ]
        
        for sel, name in comment_selectors:
            try:
                elems = driver.find_elements(By.CSS_SELECTOR, sel)
                if elems:
                    print(f"  ✓ {name}: 找到 {len(elems)} 个元素")
                    # 显示第一个元素的内容
                    if elems[0].text:
                        text = elems[0].text.strip()[:60]
                        print(f"    内容示例: {text}...")
                else:
                    print(f"  ✗ {name}: 未找到")
            except Exception as e:
                print(f"  ✗ {name}: 出错 - {e}")
        
        # 尝试提取评论
        print("\n4. 尝试提取评论...")
        comments = []
        try:
            # 使用淘宝2025新版选择器
            containers = driver.find_elements(By.CSS_SELECTOR, '.Comment--H5QmJwe9')
            if not containers:
                containers = driver.find_elements(By.CSS_SELECTOR, '[class*="Comment--"]')
            
            print(f"  找到 {len(containers)} 条评论容器")
            
            for container in containers:
                try:
                    content_elem = container.find_element(By.CSS_SELECTOR, '.content--uonoOhaz')
                    if not content_elem:
                        content_elem = container.find_element(By.CSS_SELECTOR, '[class*="content--"]')
                    
                    content = content_elem.text.strip()
                    if content and len(content) > 5:
                        comments.append(content)
                        print(f"  ✓ 提取: {content[:50]}...")
                except:
                    pass
        except Exception as e:
            print(f"  ✗ 提取失败: {e}")
        
        print(f"\n" + "=" * 60)
        print(f"测试结果: 成功提取 {len(comments)} 条评论")
        print("=" * 60)
        
        if comments:
            print("\n提取的评论内容:")
            for i, c in enumerate(comments[:5], 1):
                print(f"{i}. {c}")
        
        input("\n按回车键关闭浏览器...")
        
    finally:
        driver.quit()

if __name__ == '__main__':
    test_selectors()
