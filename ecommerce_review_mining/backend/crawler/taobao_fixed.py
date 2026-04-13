"""
淘宝商品评论爬虫模块 - 修复版
使用Selenium模拟浏览器爬取淘宝商品评论
"""
import os
import time
import re
import json
import random
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException


class TaobaoCommentCrawler:
    """淘宝评论爬虫"""
    
    # Cookie保存路径
    COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'taobao_cookies.json')
    
    def __init__(self, headless=False):
        """
        初始化爬虫
        
        Args:
            headless: 是否使用无头模式（后台运行，不显示浏览器窗口）
        """
        self.driver = None
        self.headless = headless
        self.logged_in = False
        self.comments = []
        self._saved_cookies = None
        
    def init_driver(self, force_headless=None):
        """初始化浏览器驱动"""
        use_headless = force_headless if force_headless is not None else self.headless
        options = Options()
        
        if use_headless:
            options.add_argument('--headless')
        
        # 反爬设置
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        options.add_experimental_option('useAutomationExtension', False)
        options.add_argument('--disable-gpu')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--window-size=1920,1080')
        
        # 设置User-Agent
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        try:
            # 查找 chromedriver 路径
            crawler_dir = os.path.dirname(os.path.abspath(__file__))
            chromedriver_path = os.path.join(crawler_dir, 'chromedriver.exe')
            
            if os.path.exists(chromedriver_path):
                service = Service(executable_path=chromedriver_path)
                self.driver = webdriver.Chrome(service=service, options=options)
            else:
                self.driver = webdriver.Chrome(options=options)
            
            # 执行反爬脚本
            self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                'source': '''
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    })
                '''
            })
            
            # 设置超时
            self.driver.set_page_load_timeout(30)
            self.driver.set_script_timeout(30)
            self.driver.implicitly_wait(5)
            
            print("浏览器驱动初始化成功")
            return True
        except Exception as e:
            print(f"浏览器驱动初始化失败: {e}")
            return False
    
    def crawl_comments(self, item_id, max_pages=5, progress_callback=None):
        """
        爬取商品评论 - 修复版
        
        Args:
            item_id: 商品ID或URL
            max_pages: 最大爬取页数
            progress_callback: 进度回调函数
            
        Returns:
            list: 评论列表
        """
        if not self.driver:
            if not self.init_driver():
                return []
        
        self.comments = []
        
        try:
            # 构建商品URL
            if 'http' in item_id:
                url = item_id
                # 提取商品ID
                id_match = re.search(r'id=(\d+)', url)
                item_id = id_match.group(1) if id_match else "unknown"
            else:
                url = f'https://item.taobao.com/item.htm?id={item_id}'
            
            print(f"正在访问商品页面: {url}")
            if progress_callback:
                progress_callback(0, max_pages, '正在访问商品页面...')
            
            # 访问商品页面
            try:
                self.driver.get(url)
            except TimeoutException:
                print("页面加载超时，尝试继续执行...")
            
            # 等待页面初始加载
            time.sleep(5)
            
            # 检查是否需要登录
            current_url = self.driver.current_url
            if 'login' in current_url.lower():
                print("需要登录才能查看评论")
                if progress_callback:
                    progress_callback(0, max_pages, '需要登录淘宝账号')
                # 这里可以添加登录逻辑
                return []
            
            # 获取商品名称
            product_name = self._get_product_name()
            print(f"商品名称: {product_name}")
            
            # 点击"用户评价"标签
            print("正在查找并点击'用户评价'标签...")
            if not self._click_user_reviews_tab():
                print("未能点击用户评价标签，尝试直接提取当前页面评论...")
            
            # 等待评论区域加载
            time.sleep(3)
            
            # 点击"查看全部评价"按钮
            print("正在查找'查看全部评价'按钮...")
            if self._click_show_all_reviews():
                print("已跳转到完整评价页面")
                # 等待评价页面加载
                time.sleep(5)
            
            # 提取评论
            print("开始提取评论...")
            comments = self._extract_all_comments(product_name, item_id)
            
            print(f"共提取到 {len(comments)} 条评论")
            return comments
            
        except Exception as e:
            print(f"爬取评论时出错: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def _get_product_name(self):
        """获取商品名称"""
        try:
            # 尝试多种选择器
            selectors = [
                'h1[data-title]',
                '.tb-main-title',
                'h1.Title--titleText--3CtnTxO',
                '.ItemTitle--n4_pxQxz .mainTitle--R75fTcZL',
                'h1[class*="title"]',
                'h1[class*="Title"]',
            ]
            
            for selector in selectors:
                try:
                    element = self.driver.find_element(By.CSS_SELECTOR, selector)
                    text = element.text.strip()
                    if text and len(text) > 2:
                        return text
                except:
                    continue
            
            # 从页面标题获取
            page_title = self.driver.title
            if page_title:
                for suffix in ['-淘宝', '_淘宝', '-天猫', '_天猫', '淘宝网']:
                    if suffix in page_title:
                        return page_title.split(suffix)[0].strip()
            
            return "未知商品"
        except:
            return "未知商品"
    
    def _click_user_reviews_tab(self):
        """点击'用户评价'标签"""
        try:
            # 滚动到页面中部（标签通常在那里）
            self.driver.execute_script("window.scrollTo(0, 500);")
            time.sleep(2)
            
            # 淘宝2025新版选择器
            tab_selectors = [
                "//span[contains(@class, 'tabTitle') and contains(text(), '用户评价')]",
                "//div[contains(@class, 'tabTitleItem')]//span[contains(text(), '用户评价')]",
                "//div[contains(text(), '用户评价')]",
                ".tabTitleItem--z4AoobEz:not(.isActive--rYriMk4s)",
                "[class*='tabTitleItem']:not([class*='isActive']):first-child",
            ]
            
            for selector in tab_selectors:
                try:
                    if selector.startswith('//'):
                        # XPath
                        elements = self.driver.find_elements(By.XPATH, selector)
                    else:
                        # CSS
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for element in elements:
                        if element.is_displayed():
                            text = element.text.strip()
                            if '用户评价' in text or '评价' in text:
                                # 滚动到元素
                                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                                time.sleep(1)
                                # 点击
                                try:
                                    element.click()
                                except:
                                    self.driver.execute_script("arguments[0].click();", element)
                                print(f"  ✓ 点击'用户评价'标签成功")
                                time.sleep(3)
                                return True
                except:
                    continue
            
            # 使用JavaScript点击
            result = self.driver.execute_script("""
                var tabs = document.querySelectorAll('.tabTitleItem--z4AoobEz, [class*="tabTitleItem"]');
                for (var i = 0; i < tabs.length; i++) {
                    var text = tabs[i].textContent || '';
                    if (text.includes('用户评价')) {
                        tabs[i].click();
                        return 'clicked tab: ' + text;
                    }
                }
                return null;
            """)
            if result:
                print(f"  ✓ JavaScript点击成功: {result}")
                time.sleep(3)
                return True
            
            return False
        except Exception as e:
            print(f"  点击标签失败: {e}")
            return False
    
    def _click_show_all_reviews(self):
        """点击'查看全部评价'按钮"""
        try:
            # 滚动到评论区域底部
            self.driver.execute_script("window.scrollTo(0, 800);")
            time.sleep(2)
            
            # 查找按钮
            button_selectors = [
                ".ShowButton--fMu7HZNs",
                "[class*='ShowButton']",
                "//div[contains(text(), '查看全部评价')]",
                "//span[contains(text(), '查看全部评价')]",
            ]
            
            for selector in button_selectors:
                try:
                    if selector.startswith('//'):
                        elements = self.driver.find_elements(By.XPATH, selector)
                    else:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for element in elements:
                        if element.is_displayed():
                            text = element.text.strip()
                            if '查看全部' in text or '全部评价' in text:
                                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                                time.sleep(1)
                                # 点击
                                try:
                                    element.click()
                                except:
                                    self.driver.execute_script("arguments[0].click();", element)
                                print(f"  ✓ 点击'查看全部评价'按钮成功")
                                
                                # 等待页面跳转
                                time.sleep(5)
                                
                                # 检查是否跳转到评价页面
                                current_url = self.driver.current_url
                                if 'rate' in current_url:
                                    return True
                                return False
                except:
                    continue
            
            return False
        except Exception as e:
            print(f"  点击按钮失败: {e}")
            return False
    
    def _extract_all_comments(self, product_name, item_id):
        """提取所有评论"""
        comments = []
        
        try:
            # 等待评论加载
            time.sleep(3)
            
            # 滚动加载更多评论
            print("  滚动加载评论...")
            for i in range(5):
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(2)
            
            # 使用JavaScript提取评论 - 针对淘宝2025新版优化
            script = """
            (function() {
                var results = [];
                
                // 方法1: 直接查找评论内容元素（淘宝2025新版）
                var contentElements = document.querySelectorAll('.content--uonoOhaz, [class*="content--"]');
                contentElements.forEach(function(el) {
                    var text = (el.innerText || '').trim();
                    if (text.length >= 5 && text.length <= 500) {
                        // 获取父元素以查找时间信息
                        var parent = el.closest('.Comment--H5QmJwe9, [class*="Comment--"]');
                        var timeText = '';
                        if (parent) {
                            var meta = parent.querySelector('.meta--PLijz6qf, [class*="meta--"]');
                            if (meta) {
                                timeText = meta.innerText || '';
                            }
                        }
                        results.push({
                            content: text,
                            time: timeText,
                            source: 'content-element'
                        });
                    }
                });
                
                // 方法2: 通过评论容器查找
                var commentContainers = document.querySelectorAll('.Comment--H5QmJwe9, [class*="Comment--"]');
                commentContainers.forEach(function(container) {
                    var contentEl = container.querySelector('.content--uonoOhaz, [class*="content--"]');
                    if (contentEl) {
                        var text = (contentEl.innerText || '').trim();
                        if (text.length >= 5 && text.length <= 500) {
                            var metaEl = container.querySelector('.meta--PLijz6qf, [class*="meta--"]');
                            var timeText = metaEl ? (metaEl.innerText || '') : '';
                            
                            // 检查是否已存在
                            var exists = results.some(function(r) { return r.content === text; });
                            if (!exists) {
                                results.push({
                                    content: text,
                                    time: timeText,
                                    source: 'container'
                                });
                            }
                        }
                    }
                });
                
                // 方法3: 通用方法 - 查找包含特定关键词的元素
                if (results.length === 0) {
                    var allDivs = document.querySelectorAll('div, p, span');
                    allDivs.forEach(function(el) {
                        var text = (el.innerText || '').trim();
                        // 评论特征：长度适中，包含中文
                        if (text.length >= 10 && text.length <= 200) {
                            var chineseChars = (text.match(/[\\u4e00-\\u9fa5]/g) || []).length;
                            if (chineseChars > 5) {
                                // 排除导航文字
                                var excludeWords = ['登录', '注册', '购物车', '收藏', '淘宝', '天猫', '京东'];
                                var hasExclude = excludeWords.some(function(w) { return text.includes(w); });
                                if (!hasExclude) {
                                    results.push({
                                        content: text,
                                        time: '',
                                        source: 'generic'
                                    });
                                }
                            }
                        }
                    });
                }
                
                return results;
            })();
            """
            
            results = self.driver.execute_script(script)
            print(f"  JavaScript提取到 {len(results)} 条候选评论")
            
            # 处理提取结果
            seen = set()
            for result in results:
                content = result.get('content', '').strip()
                time_text = result.get('time', '')
                
                # 去重
                if content in seen:
                    continue
                seen.add(content)
                
                # 验证评论有效性
                if self._is_valid_comment(content, product_name):
                    # 解析时间
                    review_time = self._parse_time(time_text) if time_text else None
                    
                    comments.append({
                        'product_id': item_id,
                        'product_name': product_name,
                        'content': content,
                        'rating': None,
                        'review_time': review_time,
                        'source': 'taobao_crawler'
                    })
            
            print(f"  验证后剩余 {len(comments)} 条有效评论")
            
        except Exception as e:
            print(f"  提取评论出错: {e}")
        
        return comments
    
    def _is_valid_comment(self, text, product_name):
        """检查文本是否是有效的评论内容"""
        if not text:
            return False
        
        # 长度检查
        if len(text) < 5 or len(text) > 500:
            return False
        
        # 排除商品名称
        if product_name and product_name in text:
            return False
        
        # 排除导航和按钮文字
        exclude_words = [
            '登录', '注册', '购物车', '收藏夹', '我的淘宝', '卖家中心',
            '立即购买', '加入购物车', '确认收货', '淘宝网', '天猫',
            '查看全部评价', '用户评价', '参数信息', '图文详情'
        ]
        
        for word in exclude_words:
            if word in text:
                return False
        
        return True
    
    def _parse_time(self, time_text):
        """解析时间字符串"""
        try:
            if not time_text:
                return None
            
            # 提取日期部分
            date_match = re.search(r'(\d{4}[-/]\d{1,2}[-/]\d{1,2})', time_text)
            if date_match:
                date_str = date_match.group(1)
                # 尝试解析
                for fmt in ['%Y-%m-%d', '%Y/%m/%d']:
                    try:
                        return datetime.strptime(date_str, fmt)
                    except:
                        continue
            
            return None
        except:
            return None
    
    def close(self):
        """关闭浏览器"""
        if self.driver:
            try:
                self.driver.quit()
                print("浏览器已关闭")
            except:
                pass


# 测试代码
if __name__ == '__main__':
    # 测试爬虫
    crawler = TaobaoCommentCrawler(headless=False)
    
    # 测试商品ID（请替换为实际的商品ID）
    test_item_id = "678337265789"  # 可以从debug目录中的文件名提取
    
    print("=" * 50)
    print("开始测试爬虫")
    print("=" * 50)
    
    comments = crawler.crawl_comments(test_item_id, max_pages=1)
    
    print("\n" + "=" * 50)
    print(f"爬取结果: {len(comments)} 条评论")
    print("=" * 50)
    
    for i, comment in enumerate(comments[:5]):
        print(f"\n评论 {i+1}:")
        print(f"  内容: {comment['content'][:100]}...")
        print(f"  时间: {comment['review_time']}")
    
    crawler.close()
