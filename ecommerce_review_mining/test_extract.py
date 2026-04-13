#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
直接测试评论提取逻辑
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
import time

def extract_comments(driver, product_name="测试商品", item_id="test"):
    """提取评论的简化版本"""
    comments = []
    
    # 方法1: 使用精确选择器
    print("\n尝试方法1: 精确选择器...")
    selectors = [
        '.Comment--H5QmJwe9',
        '[class*="Comment--"]',
        '[data-tabindex="0"] [class*="Comment--"]',
    ]
    
    for sel in selectors:
        try:
            containers = driver.find_elements(By.CSS_SELECTOR, sel)
            print(f"  选择器 '{sel}' 找到 {len(containers)} 个容器")
            
            for container in containers:
                try:
                    # 尝试多种内容选择器
                    content_selectors = ['.content--uonoOhaz', '[class*="content--"]', 'div[class*="text"]']
                    for content_sel in content_selectors:
                        try:
                            content_elem = container.find_element(By.CSS_SELECTOR, content_sel)
                            content = content_elem.text.strip()
                            if content and len(content) > 5:
                                print(f"  ✓ 提取评论: {content[:50]}...")
                                comments.append({
                                    'product_id': item_id,
                                    'product_name': product_name,
                                    'content': content,
                                    'source': 'taobao_crawler'
                                })
                                break
                        except:
                            continue
                except Exception as e:
                    pass
        except Exception as e:
            print(f"  选择器 '{sel}' 出错: {e}")
    
    # 方法2: 使用JavaScript提取
    print("\n尝试方法2: JavaScript提取...")
    try:
        js_results = driver.execute_script("""
            var results = [];
            
            // 查找data-tabindex="0"容器
            var tab0 = document.querySelector('[data-tabindex="0"]');
            if (tab0) {
                // 获取所有包含"已购："的父元素
                var allElements = tab0.querySelectorAll('*');
                for (var i = 0; i < allElements.length; i++) {
                    var el = allElements[i];
                    var text = el.innerText || '';
                    if (text.includes('已购：') && text.includes('20')) {
                        // 这是一个评论块
                        var lines = text.split('\\n').filter(function(l) { 
                            return l.trim().length > 0; 
                        });
                        // 提取评论内容（通常是纯文本行）
                        for (var j = 0; j < lines.length; j++) {
                            var line = lines[j].trim();
                            // 评论通常是较短的纯文本
                            if (line.length > 10 && line.length < 200 && 
                                !line.includes('已购：') && 
                                !line.includes('淘宝') &&
                                !line.includes('天猫') &&
                                !line.startsWith('20')) {
                                results.push(line);
                            }
                        }
                    }
                }
            }
            
            // 如果没有找到，尝试通过关键词查找
            if (results.length === 0) {
                var allDivs = document.querySelectorAll('div, span, p');
                var seen = {};
                for (var i = 0; i < allDivs.length; i++) {
                    var text = allDivs[i].innerText || '';
                    if (text.includes('手感和质量') || text.includes('味道有点大')) {
                        if (!seen[text] && text.length > 5 && text.length < 300) {
                            seen[text] = true;
                            results.push(text);
                        }
                    }
                }
            }
            
            return results;
        """)
        
        print(f"  JavaScript提取到 {len(js_results)} 条评论")
        for text in js_results:
            if text and len(text) > 5:
                print(f"  ✓ {text[:60]}...")
                # 避免重复
                if not any(c['content'] == text for c in comments):
                    comments.append({
                        'product_id': item_id,
                        'product_name': product_name,
                        'content': text,
                        'source': 'taobao_crawler'
                    })
    except Exception as e:
        print(f"  JavaScript提取出错: {e}")
    
    return comments

def main():
    print("=" * 70)
    print("淘宝评论提取测试")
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
        # 访问页面
        url = "https://item.taobao.com/item.htm?id=696692165026"
        print(f"\n访问: {url}")
        driver.get(url)
        time.sleep(5)
        
        # 点击"用户评价"标签
        print("\n点击'用户评价'标签...")
        try:
            # 查找并点击标签
            tabs = driver.find_elements(By.XPATH, "//*[contains(text(), '用户评价')]")
            for tab in tabs:
                if tab.is_displayed():
                    print(f"  找到标签: {tab.text}")
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", tab)
                    time.sleep(1)
                    tab.click()
                    print("  点击成功")
                    time.sleep(3)
                    break
        except Exception as e:
            print(f"  点击失败: {e}")
        
        # 提取评论
        print("\n" + "=" * 70)
        print("开始提取评论...")
        print("=" * 70)
        
        comments = extract_comments(driver)
        
        print("\n" + "=" * 70)
        print(f"提取完成！共 {len(comments)} 条评论")
        print("=" * 70)
        
        if comments:
            for i, c in enumerate(comments, 1):
                print(f"\n{i}. {c['content']}")
        else:
            print("\n未能提取到评论")
            print("\n可能的原因：")
            print("1. 选择器不匹配页面实际结构")
            print("2. 评论尚未完全加载")
            print("3. 需要登录才能查看评论")
        
        input("\n按回车键关闭浏览器...")
        
    finally:
        driver.quit()

if __name__ == '__main__':
    main()
