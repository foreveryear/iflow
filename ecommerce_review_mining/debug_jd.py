#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
调试京东页面评论提取
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

def debug_jd():
    print("=" * 70)
    print("京东页面评论调试")
    print("=" * 70)
    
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
        # 访问京东商品页面（截图中的商品）
        url = "https://item.jd.com/100025000000.html"  # 假设的商品ID
        print(f"\n访问: {url}")
        driver.get(url)
        
        print("等待页面加载...")
        time.sleep(5)
        
        # 1. 检查当前URL和标题
        print(f"\n当前URL: {driver.current_url}")
        print(f"页面标题: {driver.title}")
        
        # 2. 查找"买家评价"相关元素
        print("\n" + "=" * 70)
        print("查找'买家评价'相关元素:")
        print("=" * 70)
        
        elements = driver.find_elements(By.XPATH, "//*[contains(text(), '买家评价') or contains(text(), '评价')]")
        print(f"找到 {len(elements)} 个包含'评价'文本的元素")
        
        for i, elem in enumerate(elements[:5]):
            try:
                tag = elem.tag_name
                class_attr = elem.get_attribute('class') or ""
                text = elem.text.strip()[:50] if elem.text else ""
                is_displayed = elem.is_displayed()
                print(f"\n  元素 {i+1}:")
                print(f"    标签: {tag}")
                print(f"    类名: {class_attr[:80]}")
                print(f"    文本: {text}")
                print(f"    可见: {is_displayed}")
            except Exception as e:
                print(f"  元素 {i+1}: 获取信息失败 - {e}")
        
        # 3. 尝试点击"买家评价"标签
        print("\n" + "=" * 70)
        print("点击'买家评价'标签:")
        print("=" * 70)
        
        for elem in elements:
            try:
                if elem.is_displayed() and ('买家评价' in elem.text or '评价' in elem.text):
                    print(f"点击: {elem.text[:30]}")
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", elem)
                    time.sleep(1)
                    elem.click()
                    print("点击成功!")
                    time.sleep(3)
                    break
            except Exception as e:
                print(f"点击失败: {e}")
        
        # 4. 测试京东评论选择器
        print("\n" + "=" * 70)
        print("测试京东评论选择器:")
        print("=" * 70)
        
        jd_selectors = [
            # 原有选择器
            '.comment-item',
            '.comment-con',
            '.comment-content',
            '.comments-item',
            '.comment-text',
            '#comment-list',
            # 常见京东评论结构
            '.comment-list .item',
            '.J-comment-list .item',
            '[data-tab="detail"] .comment-item',
            '.comment-wrap .item',
            # 通用选择器
            '[class*="comment"]',
            '[class*="Comment"]',
            # 根据截图可能的选择器
            '.comment-list',
            '.comment-info',
            '.comment-content',
            '.comment-detail',
        ]
        
        for sel in jd_selectors:
            try:
                elems = driver.find_elements(By.CSS_SELECTOR, sel)
                if elems:
                    print(f"\n  ✓ '{sel}' 找到 {len(elems)} 个元素")
                    # 显示第一个元素的内容
                    for j, el in enumerate(elems[:2]):
                        try:
                            text = el.text.strip()[:100] if el.text else ""
                            if text:
                                print(f"    元素 {j+1}: {text}...")
                        except:
                            pass
                else:
                    print(f"  ✗ '{sel}' 未找到")
            except Exception as e:
                print(f"  ✗ '{sel}' 出错: {e}")
        
        # 5. 使用JavaScript查找评论
        print("\n" + "=" * 70)
        print("使用JavaScript查找评论:")
        print("=" * 70)
        
        js_results = driver.execute_script("""
            var results = [];
            
            // 方法1: 通过常见class查找
            var selectors = [
                '.comment-item',
                '.comment-con',
                '.comment-content',
                '.comments-item',
                '[class*="comment-item"]',
                '[class*="CommentItem"]',
                '.J-comment-item',
                '.comment-wrap .item'
            ];
            
            selectors.forEach(function(sel) {
                var elems = document.querySelectorAll(sel);
                if (elems.length > 0) {
                    var texts = [];
                    elems.forEach(function(el) {
                        var text = el.innerText || '';
                        if (text.length > 10 && text.length < 500) {
                            texts.push(text.substring(0, 100));
                        }
                    });
                    results.push({selector: sel, count: elems.length, texts: texts.slice(0, 2)});
                }
            });
            
            // 方法2: 通过关键词查找
            var keywordResults = [];
            var allDivs = document.querySelectorAll('div, p, span');
            var seen = {};
            var keywords = ['音质清晰', '佩戴舒适', '性价比高', '做工精致', '值得入手'];
            
            allDivs.forEach(function(div) {
                var text = div.innerText || '';
                if (text.length > 20 && text.length < 300) {
                    keywords.forEach(function(kw) {
                        if (text.includes(kw) && !seen[text]) {
                            seen[text] = true;
                            keywordResults.push(text.substring(0, 100));
                        }
                    });
                }
            });
            
            if (keywordResults.length > 0) {
                results.push({selector: 'keyword search', count: keywordResults.length, texts: keywordResults.slice(0, 3)});
            }
            
            return results;
        """)
        
        for result in js_results:
            print(f"\n  选择器: {result['selector']} (找到 {result['count']} 个)")
            for text in result['texts']:
                print(f"    - {text}...")
        
        # 6. 保存页面源码
        print("\n" + "=" * 70)
        print("保存调试信息...")
        print("=" * 70)
        
        screenshot_path = os.path.join(crawler_dir, 'debug', 'jd_screenshot.png')
        driver.save_screenshot(screenshot_path)
        print(f"截图已保存: {screenshot_path}")
        
        html_path = os.path.join(crawler_dir, 'debug', 'jd_page.html')
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(driver.page_source)
        print(f"HTML已保存: {html_path}")
        
        print("\n" + "=" * 70)
        print("调试完成!")
        print("=" * 70)
        
        input("\n按回车键关闭浏览器...")
        
    finally:
        driver.quit()

if __name__ == '__main__':
    debug_jd()
