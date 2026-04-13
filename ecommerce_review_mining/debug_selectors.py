#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
调试选择器 - 找出页面上实际存在的元素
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

def debug_page():
    """调试页面元素"""
    print("=" * 70)
    print("淘宝页面选择器调试工具")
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
        # 访问商品页面
        url = "https://item.taobao.com/item.htm?id=696692165026"
        print(f"\n访问页面: {url}")
        driver.get(url)
        
        # 等待页面加载
        print("等待页面加载...")
        time.sleep(5)
        
        # 1. 检查当前URL
        print(f"\n当前URL: {driver.current_url}")
        print(f"页面标题: {driver.title}")
        
        # 2. 查找所有包含"用户评价"的元素
        print("\n" + "=" * 70)
        print("查找'用户评价'相关元素:")
        print("=" * 70)
        
        all_elements = driver.find_elements(By.XPATH, "//*[contains(text(), '用户评价')]")
        print(f"找到 {len(all_elements)} 个包含'用户评价'文本的元素:")
        
        for i, elem in enumerate(all_elements[:10]):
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
        
        # 3. 尝试点击第一个可见的"用户评价"元素
        print("\n" + "=" * 70)
        print("尝试点击'用户评价'标签:")
        print("=" * 70)
        
        clicked = False
        for elem in all_elements:
            try:
                if elem.is_displayed() and '评价' in elem.text:
                    print(f"点击元素: {elem.text[:30]}")
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", elem)
                    time.sleep(1)
                    elem.click()
                    clicked = True
                    print("点击成功!")
                    time.sleep(3)
                    break
            except Exception as e:
                print(f"点击失败: {e}")
                continue
        
        if not clicked:
            print("未能点击任何元素，尝试JavaScript点击...")
            driver.execute_script("""
                var elems = document.querySelectorAll('*');
                for (var i = 0; i < elems.length; i++) {
                    var text = elems[i].textContent || '';
                    if (text.includes('用户评价') && elems[i].children.length === 0) {
                        elems[i].click();
                        return 'Clicked';
                    }
                }
            """)
            time.sleep(3)
        
        # 4. 查找评论内容
        print("\n" + "=" * 70)
        print("查找评论内容:")
        print("=" * 70)
        
        # 尝试多种选择器
        selectors_to_try = [
            # 从HTML分析得到的选择器
            '.Comment--H5QmJwe9',
            '.content--uonoOhaz',
            '.Comments--eCO6Uz4o',
            # 通用选择器
            '[class*="Comment--"]',
            '[class*="comment--"]',
            '[class*="content--"]',
            # 通过文本内容查找
            "//*[contains(text(), '手感和质量都挺好')]",
            "//*[contains(text(), '还行 就是味道有点大')]",
            # 其他可能的选择器
            '.rate-item',
            '.rate-content',
            '.tm-rate-item',
            '.comment-item',
            '.comment-con',
        ]
        
        for selector in selectors_to_try:
            try:
                if selector.startswith('//'):
                    elems = driver.find_elements(By.XPATH, selector)
                else:
                    elems = driver.find_elements(By.CSS_SELECTOR, selector)
                
                if elems:
                    print(f"\n  ✓ 选择器 '{selector}' 找到 {len(elems)} 个元素")
                    # 显示前3个元素的内容
                    for j, el in enumerate(elems[:3]):
                        try:
                            text = el.text.strip()[:100] if el.text else ""
                            if text:
                                print(f"    元素 {j+1}: {text}...")
                        except:
                            pass
                else:
                    print(f"  ✗ 选择器 '{selector}' 未找到元素")
            except Exception as e:
                print(f"  ✗ 选择器 '{selector}' 出错: {e}")
        
        # 5. 使用JavaScript获取页面上的所有文本内容
        print("\n" + "=" * 70)
        print("使用JavaScript获取评论:")
        print("=" * 70)
        
        js_results = driver.execute_script("""
            var results = [];
            
            // 方法1: 通过data-tabindex查找
            var tab0 = document.querySelector('[data-tabindex="0"]');
            if (tab0) {
                var texts = tab0.innerText.split('\\n').filter(t => t.trim().length > 10);
                results.push({method: 'data-tabindex=0', texts: texts.slice(0, 5)});
            }
            
            // 方法2: 查找包含特定关键词的元素
            var keywords = ['手感和质量', '味道有点大', '已购：'];
            var commentTexts = [];
            var allElems = document.querySelectorAll('div, span, p');
            allElems.forEach(function(el) {
                var text = el.innerText || '';
                if (text.length > 10 && text.length < 300) {
                    keywords.forEach(function(kw) {
                        if (text.includes(kw) && !commentTexts.includes(text)) {
                            commentTexts.push(text);
                        }
                    });
                }
            });
            results.push({method: 'keyword search', texts: commentTexts.slice(0, 5)});
            
            // 方法3: 查找可能包含评论的div结构
            var divs = document.querySelectorAll('div[class*="Comment"], div[class*="comment"]');
            var divTexts = [];
            divs.forEach(function(div) {
                var text = div.innerText || '';
                if (text.length > 20 && text.length < 500) {
                    divTexts.push(text.substring(0, 200));
                }
            });
            results.push({method: 'Comment class', texts: divTexts.slice(0, 3)});
            
            return results;
        """)
        
        for result in js_results:
            print(f"\n  方法: {result['method']}")
            for text in result['texts']:
                print(f"    - {text[:80]}...")
        
        # 6. 保存页面源码供分析
        print("\n" + "=" * 70)
        print("保存调试信息...")
        print("=" * 70)
        
        # 保存截图
        screenshot_path = os.path.join(crawler_dir, 'debug', 'debug_screenshot.png')
        driver.save_screenshot(screenshot_path)
        print(f"截图已保存: {screenshot_path}")
        
        # 保存页面源码片段
        html_path = os.path.join(crawler_dir, 'debug', 'debug_page.html')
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
    debug_page()
