"""
淘宝商品评论爬虫模块
使用Selenium模拟浏览器爬取淘宝商品评论
"""
import os
import time
import re
import json
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException


class TaobaoCommentCrawler:
    """淘宝评论爬虫"""
    
    # Cookie保存路径
    COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'taobao_cookies.json')
    
    def __init__(self, headless=False):
        """
        初始化爬虫
        
        Args:
            headless: 是否使用无头模式（后台运行，不显示浏览器窗口）
                     注意：登录阶段仍会显示窗口以便扫码，登录成功后才会切换到无头模式
        """
        self.driver = None
        self.headless = headless
        self.logged_in = False
        self.comments = []
        self._saved_cookies = None  # 保存登录成功后的cookies
        self._current_seller_id = None
        self.debug_mode = False
        
    def init_driver(self, force_headless=None):
        """
        初始化浏览器驱动
        
        Args:
            force_headless: 强制指定是否使用无头模式，None则使用self.headless
        """
        use_headless = force_headless if force_headless is not None else self.headless
        options = Options()
        options.page_load_strategy = 'eager'
        crawler_dir = os.path.dirname(os.path.abspath(__file__))
        profile_dir = os.path.join(crawler_dir, 'chrome_profile')
        os.makedirs(profile_dir, exist_ok=True)
        options.add_argument(f'--user-data-dir={profile_dir}')
        
        if use_headless:
            options.add_argument('--headless=new')
        
        # 反爬设置
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option('excludeSwitches', ['enable-automation', 'enable-logging'])
        options.add_experimental_option('useAutomationExtension', False)
        options.add_argument('--disable-logging')
        options.add_argument('--log-level=3')
        options.add_argument('--disable-gpu')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--window-size=1920,1080')
        
        # 设置User-Agent
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        try:
            # 查找 chromedriver 路径
            chromedriver_path = os.path.join(crawler_dir, 'chromedriver.exe')
            
            if os.path.exists(chromedriver_path):
                from selenium.webdriver.chrome.service import Service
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
            
            # 设置页面加载超时（尽快进入后续解析）
            self.driver.set_page_load_timeout(6)
            # 设置脚本执行超时
            self.driver.set_script_timeout(5)
            # 尽量不使用隐式等待，避免隐藏延迟
            self.driver.implicitly_wait(0)

            if not use_headless:
                self._apply_visible_window_mode()
            
            print("浏览器驱动初始化成功")
            return True
        except Exception as e:
            print(f"浏览器驱动初始化失败: {e}")
            print("请确保已安装ChromeDriver并配置到PATH环境变量")
            return False
    
    def login(self, wait_time=120, target_url=None):
        """
        登录淘宝（需要手动扫码）
        
        Args:
            wait_time: 等待登录的最长时间（秒）
            target_url: 登录成功后直接跳转的商品页面 URL
            
        Returns:
            bool: 登录是否成功
        """
        def _jump_to_target_url():
            if not target_url:
                return

            print(f"\n【提示】登录成功，正在跳转到商品页面: {target_url}")
            try:
                self.driver.set_page_load_timeout(6)
                self.driver.get(target_url)
            except TimeoutException:
                print("【警告】跳转商品页面超时，继续等待页面完成加载")
            except Exception as e:
                print(f"【警告】跳转商品页面失败: {e}")

            if self._wait_for_page_load_complete(timeout=30):
                print("【提示】商品页面已完成加载")
            else:
                print("【警告】商品页面等待30秒后仍未完全加载，继续后续流程")

        # 如果选择了后台模式，尝试先加载已保存的cookies
        if self.headless:
            # 尝试用无头模式加载已保存的cookies
            if self._load_cookies(target_url):
                print("【提示】已加载保存的登录状态，无需重新登录")
                self.logged_in = True
                _jump_to_target_url()
                return True
            
            # 没有保存的cookies，需要重新登录
            print("=" * 60)
            print("【重要提示】您选择了后台模式，但需要先登录淘宝账号")
            print("即将打开浏览器窗口，请在窗口中扫码登录")
            print("登录成功后，浏览器会自动切换到后台模式继续运行")
            print("=" * 60)
            
            # 关闭可能存在的无头浏览器
            if self.driver:
                self.driver.quit()
                self.driver = None
            
            # 用可见窗口打开浏览器进行登录
            if not self.init_driver(force_headless=False):
                return False
        
        else:
            # 非后台模式，正常初始化
            if not self.driver:
                if not self.init_driver():
                    return False
        
        try:
            # 检查当前是否已经在登录页面
            current_url = self.driver.current_url.lower()
            already_on_login_page = self._is_login_page(current_url)
            on_product_host = any(host in current_url for host in ['item.taobao.com', 'detail.tmall.com', 'item.jd.com'])

            if target_url and not on_product_host:
                print("=" * 50)
                print("正在按目标商品链接重建登录上下文...")
                print("=" * 50)
                try:
                    self.driver.get(target_url)
                except TimeoutException:
                    print("【警告】重建登录上下文时页面加载超时，继续后续流程")
                except Exception as e:
                    print(f"【警告】重建登录上下文失败: {e}")
                current_url = self.driver.current_url.lower()
                already_on_login_page = self._is_login_page(current_url)
                on_product_host = any(host in current_url for host in ['item.taobao.com', 'detail.tmall.com', 'item.jd.com'])

            if not target_url and not already_on_login_page:
                print("=" * 50)
                print("正在打开淘宝登录页面...")
                print("=" * 50)
                
                # 打开淘宝登录页面
                self.driver.get('https://login.taobao.com/')
                time.sleep(0.05)
            elif already_on_login_page:
                print("=" * 50)
                print("检测到已在登录页面，等待登录...")
                print("=" * 50)
            elif target_url:
                print("=" * 50)
                print("检测到已在商品页面，等待登录跳转...")
                print("=" * 50)
            
            print(f"\n【重要】请在 {wait_time} 秒内完成以下操作：")
            print("1. 在浏览器窗口中使用淘宝APP扫码登录")
            print("2. 登录成功后，浏览器会自动跳转")
            print("3. 请等待系统检测到登录成功...")
            if self.headless:
                print("4. 登录成功后浏览器将自动切换到后台模式")
            print("=" * 50)
            
            start_time = time.time()
            last_status_bucket = -1
            
            while time.time() - start_time < wait_time:
                try:
                    current_url = self.driver.current_url
                    current_title = self.driver.title

                    if self._try_redirect_from_login_page():
                        time.sleep(0.05)
                        current_url = self.driver.current_url
                        current_title = self.driver.title

                    if self._click_quick_enter_button():
                        time.sleep(0.05)
                        continue
                    
                    # 打印当前状态（尽量频繁但不刷屏）
                    elapsed = int(time.time() - start_time)
                    status_bucket = elapsed // 2
                    if elapsed > 0 and status_bucket != last_status_bucket:
                        remaining = wait_time - elapsed
                        print(f"[{elapsed}s] 等待登录... 剩余 {remaining} 秒")
                        last_status_bucket = status_bucket
                    
                    # 检测方式1: URL不再包含login.taobao.com
                    if 'login.taobao.com' not in current_url:
                        print(f"\n检测到页面跳转: {current_url}")
                        
                        # 等待页面稳定
                        time.sleep(0.05)
                        
                        # 检测是否有登录后的用户信息
                        if self._verify_logged_in():
                            print("\n" + "=" * 50)
                            print("登录成功！")
                            print("=" * 50)
                            self.logged_in = True
                            
                            # 保存cookies
                            self._save_cookies()
                            
                            # 如果选择了后台模式，切换到无头浏览器
                            if self.headless:
                                print("\n【提示】正在切换到后台模式...")
                                if not self._switch_to_headless(target_url):
                                    return False

                            _jump_to_target_url()
                            
                            return True
                    
                    # 检测方式2: 页面标题变化
                    if '登录' not in current_title and 'login' not in current_title.lower():
                        if self._verify_logged_in():
                            print("\n" + "=" * 50)
                            print("登录成功！")
                            print("=" * 50)
                            self.logged_in = True
                            
                            # 保存cookies
                            self._save_cookies()
                            
                            # 如果选择了后台模式，切换到无头浏览器
                            if self.headless:
                                print("\n【提示】正在切换到后台模式...")
                                if not self._switch_to_headless(target_url):
                                    return False

                            _jump_to_target_url()
                            
                            return True
                            
                except Exception as e:
                    print(f"检测过程出错: {e}")
                
                time.sleep(0.05)
            
            print("\n" + "=" * 50)
            print("登录超时！请重试。")
            print("=" * 50)
            return False
            
        except Exception as e:
            print(f"登录过程出错: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _verify_logged_in(self):
        """验证是否已登录（不跳转页面）"""
        try:
            current_url = self._get_current_url_safe().lower()
            on_login_page = self._is_login_page(current_url)
            if on_login_page:
                # 登录确认页（含“快速进入”）可能已持有凭证，先尝试按 redirectURL 自动回跳
                if self._has_login_cookie():
                    if self._try_redirect_from_login_page():
                        time.sleep(0.05)
                        current_url = self._get_current_url_safe().lower()
                        on_login_page = self._is_login_page(current_url)

                if on_login_page:
                    return False

            if 'login_jump' in current_url and 'login.taobao.com' not in current_url and 'login.tmall.com' not in current_url:
                print("检测到登录回跳页")
                return True

            # 检查登录后的用户名元素
            user_selectors = [
                '.site-nav-user a',
                '.site-nav-login-info-nick',
                '.member-nick',
                '.j_Username',
                'a[class*="username"]',
                'span[class*="nick"]',
            ]
            
            for selector in user_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elements:
                        text = elem.text.strip()
                        # 排除"登录"、"注册"等文字
                        if text and len(text) > 0 and text not in ['登录', '注册', '免费注册', '']:
                            print(f"找到用户: {text}")
                            return True
                except:
                    continue
            
            # 检查是否有"亲"字（淘宝登录后常见称呼）
            page_source = self.driver.page_source
            if '亲，' in page_source or '亲,' in page_source:
                return True
            
            # 检查cookies
            if self._has_login_cookie():
                print("检测到登录凭证cookie")
                return True
                
            return False
            
        except Exception as e:
            print(f"验证登录状态出错: {e}")
            return False

    def _has_login_cookie(self):
        """检查是否存在高可信登录凭证 cookie。"""
        if not self.driver:
            return False

        try:
            cookies = self.driver.get_cookies()
        except Exception:
            return False

        login_cookie_names = {
            '_tb_token_', 'cookie2', 'cookie1', 'cookie17', 'unb',
            'uc1', 'uc3', 'uc4', 'sg', 'lgc', 'login',
            'wk_unb', 'wk_cookie2', 'mtop_partitioned_detect'
        }

        for cookie in cookies:
            try:
                name = cookie.get('name')
                value = cookie.get('value')
                if name in login_cookie_names and value not in (None, '', 'false', 'False'):
                    return True
            except Exception:
                continue

        return False

    def _try_redirect_from_login_page(self):
        """若处于登录确认页，尝试使用 URL 中 redirectURL 直接回跳。"""
        if not self.driver:
            return False

        current_url = self._get_current_url_safe()
        if not self._is_login_page(current_url):
            return False

        try:
            from urllib.parse import urlsplit, parse_qs, unquote

            parsed = urlsplit(current_url)
            query_map = parse_qs(parsed.query, keep_blank_values=True)
            redirect_candidates = []
            for key in ['redirectURL', 'redirectUrl', 'redirect_url', 'redirect']:
                redirect_candidates.extend(query_map.get(key, []))

            for raw_target in redirect_candidates:
                if not raw_target:
                    continue

                target = raw_target
                for _ in range(3):
                    decoded = unquote(target)
                    if decoded == target:
                        break
                    target = decoded

                if not target.lower().startswith(('http://', 'https://')):
                    continue

                print(f"检测到登录回跳目标，尝试自动跳转: {target}")
                try:
                    self.driver.get(target)
                except TimeoutException:
                    print("登录回跳加载超时，继续后续验证")

                return True

        except Exception:
            return False

        return False

    def _click_quick_enter_button(self):
        """自动点击登录页上的“快速进入”按钮。"""
        if not self.driver:
            return False

        def _try_click_in_current_context():
            selectors = [
                (By.XPATH, "//*[contains(normalize-space(.), '快速进入')]") ,
                (By.XPATH, "//*[contains(normalize-space(.), '确认登录')]") ,
                (By.XPATH, "//*[contains(normalize-space(.), '立即进入')]") ,
                (By.XPATH, "//*[contains(normalize-space(.), '进入淘宝')]") ,
                (By.XPATH, "//*[contains(normalize-space(.), '进入') and not(contains(normalize-space(.), '登录'))]") ,
                (By.CSS_SELECTOR, "button, a, [role='button'], div, span"),
            ]

            seen = set()
            for by_type, selector in selectors:
                try:
                    elements = self.driver.find_elements(by_type, selector)
                except Exception:
                    continue

                for element in elements:
                    try:
                        text = (element.text or element.get_attribute('innerText') or element.get_attribute('textContent') or '').strip()
                        if not text:
                            continue
                        if not any(keyword in text for keyword in ['快速进入', '确认登录', '立即进入', '进入淘宝', '进入']):
                            continue

                        try:
                            signature = f"{text}|{element.tag_name}|{element.get_attribute('class') or ''}"
                        except Exception:
                            signature = text
                        if signature in seen:
                            continue
                        seen.add(signature)

                        if not element.is_displayed():
                            continue

                        try:
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                        except Exception:
                            pass

                        click_attempts = (
                            lambda el=element: el.click(),
                            lambda el=element: ActionChains(self.driver).move_to_element(el).pause(0.05).click().perform(),
                            lambda el=element: self.driver.execute_script("arguments[0].dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, view:window}));", el),
                            lambda el=element: self.driver.execute_script("arguments[0].click();", el),
                        )

                        for click_attempt in click_attempts:
                            try:
                                click_attempt()
                                return text
                            except Exception:
                                continue
                    except Exception:
                        continue

            return None

        def _search_frames(depth=0, max_depth=2):
            result = _try_click_in_current_context()
            if result:
                return result

            if depth >= max_depth:
                return None

            try:
                frames = self.driver.find_elements(By.TAG_NAME, 'iframe')
            except Exception:
                return None

            for frame in frames:
                switched = False
                try:
                    self.driver.switch_to.frame(frame)
                    switched = True
                    result = _search_frames(depth + 1, max_depth)
                    if result:
                        return result
                except Exception:
                    continue
                finally:
                    if switched:
                        try:
                            self.driver.switch_to.parent_frame()
                        except Exception:
                            try:
                                self.driver.switch_to.default_content()
                            except Exception:
                                pass

            return None

        try:
            clicked = _search_frames()
            if clicked:
                print(f"检测到并点击登录确认按钮: {clicked}")
                return True
        except Exception:
            pass

        return False
    
    def _save_cookies(self):
        """保存登录cookies到文件"""
        try:
            cookies = self.driver.get_cookies()
            import json
            with open(self.COOKIE_FILE, 'w', encoding='utf-8') as f:
                json.dump(cookies, f, ensure_ascii=False)
            print(f"【提示】登录状态已保存到: {self.COOKIE_FILE}")
            self._saved_cookies = cookies
            return True
        except Exception as e:
            print(f"保存cookies失败: {e}")
            return False

    def _get_bootstrap_url(self, target_url=None):
        """根据目标链接选择用于恢复登录态的基础页面。"""
        normalized_url = (target_url or '').strip()
        if not normalized_url:
            return 'https://www.taobao.com/'

        if not normalized_url.lower().startswith(('http://', 'https://')):
            normalized_url = 'https://' + normalized_url

        try:
            from urllib.parse import urlsplit
            host = (urlsplit(normalized_url).netloc or '').lower()
        except Exception:
            host = normalized_url.lower()

        if 'jd.com' in host:
            return 'https://item.jd.com/'
        if 'tmall.com' in host:
            return 'https://detail.tmall.com/'
        if 'taobao.com' in host or 'tb.cn' in host:
            return 'https://item.taobao.com/'

        return 'https://www.taobao.com/'

    def _should_use_true_headless(self, target_url=None):
        """判断当前目标是否适合使用真无头模式。"""
        bootstrap_url = self._get_bootstrap_url(target_url).lower()
        # 淘宝/天猫在无头模式下更容易触发风控或加载不完整，优先使用最小化后台窗口
        if 'taobao.com' in bootstrap_url or 'tmall.com' in bootstrap_url:
            return False
        return True

    def _apply_background_window_mode(self):
        """将可见窗口尽量隐藏到后台（最小化+移出视口）。"""
        if not self.driver:
            return

        try:
            self.driver.minimize_window()
        except Exception:
            pass

        try:
            self.driver.set_window_position(-2000, 0)
        except Exception:
            pass

    def _apply_visible_window_mode(self):
        """将可见窗口恢复到屏幕内的正常位置。"""
        if not self.driver:
            return

        try:
            self.driver.set_window_rect(x=80, y=60, width=1280, height=900)
            return
        except Exception:
            pass

        try:
            self.driver.set_window_position(80, 60)
            self.driver.set_window_size(1280, 900)
        except Exception:
            pass
    
    def _load_cookies(self, target_url=None):
        """从文件加载cookies，尝试免登录"""
        try:
            if not os.path.exists(self.COOKIE_FILE):
                print("【提示】未找到保存的登录状态")
                return False
            
            import json
            with open(self.COOKIE_FILE, 'r', encoding='utf-8') as f:
                cookies = json.load(f)
            
            # 初始化无头浏览器
            use_true_headless = self._should_use_true_headless(target_url)
            if not self.init_driver(force_headless=use_true_headless):
                return False

            if not use_true_headless:
                print("【提示】检测到淘宝/天猫链接，后台模式改用最小化窗口以提高抓取成功率")
                self._apply_background_window_mode()
            
            # 先访问与目标链接同域的基础页面建立 cookie 域
            bootstrap_url = self._get_bootstrap_url(target_url)
            try:
                self.driver.get(bootstrap_url)
            except TimeoutException:
                print(f"【提示】打开基础页面超时，继续加载cookies: {bootstrap_url}")
            time.sleep(0.05)
            
            # 添加cookies
            for cookie in cookies:
                try:
                    # 移除可能导致问题的字段
                    cookie.pop('sameSite', None)
                    cookie.pop('expiry', None)
                    self.driver.add_cookie(cookie)
                except Exception as e:
                    print(f"添加cookie失败: {e}")
                    continue
            
            # 刷新页面验证登录状态
            try:
                self.driver.get(bootstrap_url)
            except TimeoutException:
                print(f"【提示】刷新基础页面超时，继续验证登录状态: {bootstrap_url}")
            time.sleep(0.05)

            for _ in range(6):
                if self._try_redirect_from_login_page():
                    time.sleep(0.05)

                if self._verify_logged_in():
                    print("【提示】成功恢复登录状态")
                    self._saved_cookies = cookies
                    return True

                if self._click_quick_enter_button():
                    time.sleep(0.05)
                    continue

                time.sleep(0.05)

            print("【提示】保存的登录状态已过期，需要重新登录")
            # 删除过期的cookies文件
            try:
                os.remove(self.COOKIE_FILE)
            except:
                pass
            return False
                
        except Exception as e:
            print(f"加载cookies失败: {e}")
            return False
    
    def _switch_to_headless(self, target_url=None):
        """切换到无头模式浏览器"""
        try:
            # 保存当前cookies
            if not self._saved_cookies:
                self._save_cookies()
            
            # 关闭当前浏览器
            self.driver.quit()
            self.driver = None
            
            # 用无头模式重新打开浏览器
            use_true_headless = self._should_use_true_headless(target_url)
            if not self.init_driver(force_headless=use_true_headless):
                print("【警告】切换到无头模式失败，将继续使用可见窗口")
                return False

            if not use_true_headless:
                print("【提示】检测到淘宝/天猫链接，后台模式改用最小化窗口以提高抓取成功率")
                self._apply_background_window_mode()
            
            # 先访问与目标链接同域的基础页面，确保 cookie 能正确注入
            bootstrap_url = self._get_bootstrap_url(target_url)
            try:
                self.driver.get(bootstrap_url)
            except TimeoutException:
                print(f"【提示】打开基础页面超时，继续切换无头模式: {bootstrap_url}")
            time.sleep(0.05)
            
            # 恢复cookies
            if self._saved_cookies:
                for cookie in self._saved_cookies:
                    try:
                        cookie.pop('sameSite', None)
                        cookie.pop('expiry', None)
                        self.driver.add_cookie(cookie)
                    except:
                        continue
            
            # 刷新验证
            self.driver.get(bootstrap_url)
            time.sleep(0.05)

            for _ in range(6):
                if self._try_redirect_from_login_page():
                    time.sleep(0.05)

                if self._verify_logged_in():
                    print("【提示】已切换到后台模式")
                    return True

                if self._click_quick_enter_button():
                    time.sleep(0.05)
                    continue

                time.sleep(0.05)

            print("【警告】切换到后台模式后登录状态未恢复")
            return False
            
        except Exception as e:
            print(f"切换到无头模式失败: {e}")
            return False
    
    def _check_login_success(self):
        """检查是否登录成功（已废弃，保留兼容）"""
        return self._verify_logged_in()
    
    def _check_login_cookies(self):
        """检查cookies中是否有登录凭证（已废弃，保留兼容）"""
        return self._verify_logged_in()

    def _is_login_page(self, current_url=None, page_source=None):
        """判断当前页面是否为淘宝/天猫登录或跳转页。"""
        try:
            if current_url is None and self.driver:
                current_url = self.driver.current_url
            current_url = (current_url or '').lower()

            login_url_keywords = [
                'login.taobao.com',
                'login.tmall.com',
                'havanaone/login',
                '/login/login.htm',
            ]
            if any(keyword in current_url for keyword in login_url_keywords):
                return True

            if page_source is None and self.driver:
                page_source = self.driver.page_source or ''
            page_source = page_source or ''

            login_source_keywords = [
                '请先登录',
                '登录后查看',
                '登录查看',
                '扫码登录',
                '二维码登录',
                '立即登录',
                '账号登录',
            ]
            return any(keyword in page_source for keyword in login_source_keywords)
        except Exception:
            return False

    def _get_current_url_safe(self):
        """安全读取当前页面 URL，页面跳转中失败时返回空字符串。"""
        try:
            if self.driver:
                return self.driver.current_url or ''
        except Exception:
            return ''
        return ''

    def _wait_for_page_load_complete(self, timeout=30, poll_interval=0.2):
        """等待当前页面完成加载，最多等待 timeout 秒。"""
        if not self.driver:
            return False

        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if self.driver.execute_script("return document.readyState;") == 'complete':
                    return True
            except Exception:
                pass
            time.sleep(poll_interval)

        return False
    
    def crawl_comments(self, item_id, max_comments=100, progress_callback=None, platform=None, original_input=None):
        """
        爬取商品评论
        
        Args:
            item_id: 商品ID（可以从商品URL中获取）
            max_comments: 最大爬取评论数量（默认100条）
            progress_callback: 进度回调函数，参数为(current, total, message)
            platform: 平台 ('taobao', 'tmall', 'jd')，如果为None则自动检测
            original_input: 前端输入的原始商品链接/ID（用于登录回跳时保留完整链接）
            
        Returns:
            list: 评论列表
        """
        if not self.driver:
            if not self.init_driver():
                return []
        
        self.comments = []
        seen_contents = set()

        def build_comment_signature(comment):
            review_time = comment.get('review_time')
            if hasattr(review_time, 'isoformat'):
                review_time_key = review_time.isoformat()
            elif review_time:
                review_time_key = str(review_time)
            else:
                review_time_key = ''

            return (
                (comment.get('content') or '').strip(),
                review_time_key,
                str(comment.get('rating') or ''),
                (comment.get('user_name') or '').strip(),
            )
        
        try:
            raw_input = original_input if isinstance(original_input, str) else str(item_id)
            raw_input = raw_input.strip()
            login_target_url = None
            url = None

            # 优先以用户原始输入作为登录回跳目标，避免链接参数丢失
            if 'http' in raw_input or '.' in raw_input:
                login_target_url = raw_input if raw_input.startswith('http') else 'https://' + raw_input
                extracted_id, detected_platform = extract_item_id(raw_input)
                if extracted_id:
                    item_id = extracted_id
                    if platform is None:
                        platform = detected_platform

                    # 用户输入的是短链接时，直接访问短链接以保留重定向链路
                    if 'm.tb.cn' in raw_input:
                        url = login_target_url
                        print(f"【短链接】检测到淘宝短链接，将直接访问: {url}")
                    else:
                        # 非短链接也优先访问用户完整输入，确保登录回跳上下文与用户输入一致
                        url = login_target_url
                        print(f"【完整链接】优先使用用户输入链接: {url}")

            platform_names = {
                'jd': '京东',
                'tmall': '天猫',
                'taobao': '淘宝',
            }
            platform_name = platform_names.get(platform, '淘宝')

            # 未提供完整URL时，根据平台和商品ID构建访问地址
            if not url:
                if platform == 'jd':
                    url = f'https://item.jd.com/{item_id}.html'
                    platform_name = '京东'
                elif platform == 'tmall':
                    url = f'https://detail.tmall.com/item.htm?id={item_id}'
                    platform_name = '天猫'
                else:
                    # 默认淘宝
                    url = f'https://item.taobao.com/item.htm?id={item_id}'
                    platform_name = '淘宝'
            
            print(f"正在访问{platform_name}商品页面: {url}")
            if progress_callback:
                progress_callback(0, max_comments, f'正在访问{platform_name}商品页面...')
            
            # 尝试访问商品页面，带有异常处理和重试
            max_retries = 1
            for attempt in range(max_retries + 1):
                try:
                    # 设置页面加载超时
                    self.driver.set_page_load_timeout(6)
                    self.driver.get(url)
                    print(f"  ✓ 页面加载成功")
                    break
                except TimeoutException:
                    if attempt < max_retries:
                        print(f"  【警告】页面加载超时，第{attempt + 1}次重试...")
                        time.sleep(0.05)
                    else:
                        print(f"  【错误】页面加载超时，已重试{max_retries}次")
                        if progress_callback:
                            progress_callback(0, max_comments, '页面加载超时，请检查网络或商品链接')
                        return []
                except Exception as e:
                    print(f"  【错误】访问页面失败: {e}")
                    if attempt < max_retries:
                        print(f"  第{attempt + 1}次重试...")
                        time.sleep(0.05)
                    else:
                        if progress_callback:
                            progress_callback(0, max_comments, f'访问页面失败: {str(e)}')
                        return []

            comment_entry_opened = False
            try:
                current_url = self.driver.current_url.lower()
                if 'item' in current_url or 'detail' in current_url:
                    print("  商品页刚打开，等待页面加载完成后立即尝试点击'查看全部评价'...")
                    if self._wait_for_page_load_complete(timeout=30):
                        print("  商品页面已完成加载")
                    else:
                        print("  商品页面等待30秒后仍未完全加载，继续后续流程")
                    comment_entry_opened = self._fast_click_show_all_comments()
            except Exception:
                pass
            
            # 检查当前URL，确保页面确实跳转到了商品页面
            current_url = self.driver.current_url
            print(f"  当前页面URL: {current_url}")
            
            # 处理重定向中间页面（如淘宝短链接 m.tb.cn）
            if 'm.tb.cn' in current_url or 'item' not in current_url:
                print("  检测到可能需要处理中间页面...")
                if self._handle_redirect_page():
                    current_url = self.driver.current_url
                    print(f"  处理后的URL: {current_url}")
                    if not comment_entry_opened and ('item' in current_url or 'detail' in current_url):
                        print("  重定向完成，等待页面加载完成后立即尝试点击'查看全部评价'...")
                        if self._wait_for_page_load_complete(timeout=30):
                            print("  商品页面已完成加载")
                        else:
                            print("  商品页面等待30秒后仍未完全加载，继续后续流程")
                        comment_entry_opened = self._fast_click_show_all_comments()
                else:
                    # 优化：快速检测页面重定向，减少等待时间
                    print("  等待页面重定向...")
                    for wait_i in range(4):  # 减少到4次轮询
                        time.sleep(0.03)
                        new_url = self.driver.current_url
                        if new_url != current_url:
                            current_url = new_url
                            print(f"  重定向进度 ({wait_i+1}/4): {current_url}")
                            if 'item' in current_url or 'detail' in current_url:
                                break
                        # 检查页面是否加载完成
                        try:
                            if self.driver.execute_script("return document.readyState;") == "complete":
                                # 如果页面已完成且URL稳定，提前退出
                                if wait_i >= 0:
                                    break
                        except:
                            pass
                    
                    print(f"  最终URL: {current_url}")

            if not comment_entry_opened and ('item' in current_url or 'detail' in current_url):
                print("  商品页确认完成，等待页面加载完成后立即尝试点击'查看全部评价'...")
                if self._wait_for_page_load_complete(timeout=30):
                    print("  商品页面已完成加载")
                else:
                    print("  商品页面等待30秒后仍未完全加载，继续后续流程")
                comment_entry_opened = self._fast_click_show_all_comments()
            
            # 再次检查是否是中间页面
            if 'm.tb.cn' in current_url or ('item' not in current_url and 'detail' not in current_url):
                print("  【警告】可能无法正确跳转到商品页面，尝试备用方案...")
                self._handle_redirect_page()
            
            # 检查是否是错误页面
            if self._is_error_page():
                error_msg = self._get_error_message()
                print(f"\n【错误】{error_msg}")
                if progress_callback:
                    progress_callback(0, max_comments, error_msg)
                return []
            
            # 检查是否需要登录（仅淘宝/天猫需要）
            current_url_lower = self._get_current_url_safe().lower()
            needs_taobao_login = (
                ('login' in current_url_lower and 
                 ('taobao' in current_url_lower or 'tmall' in current_url_lower)) or
                ('login.taobao.com' in current_url_lower)
            )
            
            # 根据平台判断是否需要登录
            if platform == 'jd':
                # 京东平台不需要淘宝登录，直接继续
                print("【提示】京东商品，无需淘宝登录")
            elif needs_taobao_login or ('login' in current_url_lower and platform in ['taobao', 'tmall', None]):
                print("需要登录才能查看评论")
                # 优先使用用户输入的完整商品链接，登录后直接跳转
                saved_url = login_target_url or url
                print(f"【提示】当前商品页面: {saved_url}")
                print("【提示】即将进行登录，登录成功后将直接跳转商品页面...")
                
                if not self.login(target_url=saved_url):
                    return []
                
                # 再次检查是否仍需登录
                current_after_login = self._get_current_url_safe()
                if self._is_login_page(current_after_login):
                    print("登录后仍停留在登录页，终止本次抓取")
                    return []
                if not comment_entry_opened and ('item' in current_after_login or 'detail' in current_after_login):
                    print("登录成功回到商品页，等待页面加载完成后立即尝试点击'查看全部评价'...")
                    if self._wait_for_page_load_complete(timeout=30):
                        print("  商品页面已完成加载")
                    else:
                        print("  商品页面等待30秒后仍未完全加载，继续后续流程")
                    comment_entry_opened = self._fast_click_show_all_comments()

            # 再次检查是否是错误页面
            if self._is_error_page():
                error_msg = self._get_error_message()
                print(f"\n【错误】{error_msg}")
                if progress_callback:
                    progress_callback(0, max_comments, error_msg)
                return []

            if not comment_entry_opened:
                print("  进入商品页后立即执行评论入口点击...")
                comment_entry_opened = self._fast_click_show_all_comments()
                if not comment_entry_opened:
                    self._click_comment_tab()
                    comment_entry_opened = self._click_show_all_comments()
                if comment_entry_opened:
                    print("  ✓ 已完成评论入口点击")
                else:
                    print("  警告: 评论入口点击失败，继续尝试提取")
            
            # 尝试获取商品名称
            product_name = self._get_product_name()
            print(f"商品名称: {product_name}")
            if progress_callback:
                progress_callback(0, max_comments, f'商品: {product_name[:30]}...')

            self._current_seller_id = None
            for _ in range(3):
                seller_id = self._extract_tmall_seller_id()
                if seller_id:
                    self._current_seller_id = seller_id
                    print(f"  [商品信息] 提取到卖家ID: {seller_id}")
                    break
                time.sleep(0.03)
            
            if comment_entry_opened:
                print("  ✓ 已提前触发评论入口，继续提取评论")
            
            # 先确保评论节点尽可能加载到目标数量，再开始提取评论数据
            print("  检查当前已加载评论数量...")
            loaded_count = self._count_loaded_comment_nodes()
            print(f"  当前已加载评论节点: {loaded_count} 条")
            if progress_callback:
                progress_callback(
                    min(loaded_count, max_comments),
                    max_comments,
                    f'已加载评论节点 {loaded_count} 条，准备继续加载...'
                )

            loaded_count = self._ensure_loaded_comment_nodes(
                target_count=max_comments,
                max_rounds=4,
                progress_callback=progress_callback,
            )
            print(f"  预加载结束，评论节点数: {loaded_count} 条")

            print("  开始提取评论数据...")
            extract_round = 1
            no_new_extract_rounds = 0

            while len(self.comments) < max_comments:
                print(f"正在执行第 {extract_round} 轮评论提取... (当前已获取 {len(self.comments)}/{max_comments} 条)")
                if progress_callback:
                    progress_callback(
                        len(self.comments),
                        max_comments,
                        f'正在提取评论，第 {extract_round} 轮...'
                    )

                comments = self._extract_comments(product_name, item_id)

                if len(comments) == 0:
                    print("  当前轮未提取到评论")
                    no_new_extract_rounds += 1
                else:
                    new_comments = []
                    for comment in comments:
                        signature = build_comment_signature(comment)
                        content = signature[0]
                        if not content or signature in seen_contents:
                            continue
                        seen_contents.add(signature)
                        new_comments.append(comment)

                    if len(new_comments) == 0:
                        print("  当前轮没有新的评论")
                        no_new_extract_rounds += 1
                    else:
                        self.comments.extend(new_comments)
                        no_new_extract_rounds = 0
                        print(f"第 {extract_round} 轮新增 {len(new_comments)} 条评论，累计 {len(self.comments)} 条")
                        if progress_callback:
                            progress_callback(
                                len(self.comments),
                                max_comments,
                                f'第 {extract_round} 轮新增 {len(new_comments)} 条'
                            )

                if len(self.comments) >= max_comments:
                    print(f"已达到目标数量 {max_comments} 条，停止爬取")
                    break

                if no_new_extract_rounds >= 2:
                    print("连续两轮没有新增评论，停止爬取")
                    break

                before_reload = self._count_loaded_comment_nodes()
                after_reload = self._ensure_loaded_comment_nodes(
                    target_count=max_comments,
                    max_rounds=4,
                    progress_callback=progress_callback,
                )
                if after_reload <= before_reload and no_new_extract_rounds >= 1:
                    print("滚动后评论节点无增长，停止爬取")
                    break

                time.sleep(0.03)
                extract_round += 1
            
            # 如果评论数量超过目标，截取到目标数量
            if len(self.comments) > max_comments:
                self.comments = self.comments[:max_comments]
            
            print(f"共爬取 {len(self.comments)} 条评论")
            return self.comments
            
        except Exception as e:
            print(f"爬取评论时出错: {e}")
            import traceback
            traceback.print_exc()
            return self.comments
    
    def _handle_redirect_page(self):
        """
        处理重定向中间页面（如淘宝短链接 m.tb.cn 重定向后的页面）
        这些页面可能有"继续访问"、"打开App"等按钮需要处理
        
        Returns:
            bool: 是否处理了中间页面
        """
        try:
            current_url = self.driver.current_url
            page_source = self.driver.page_source
            
            print(f"  检查是否为中间页面...")
            
            # 检测常见的中间页面特征
            intermediate_indicators = [
                '打开淘宝',
                '打开App',
                '继续访问',
                '在浏览器查看',
                '已停止访问该网页',
                '如需浏览',
            ]
            
            is_intermediate = any(indicator in page_source for indicator in intermediate_indicators)
            
            if not is_intermediate and 'm.tb.cn' not in current_url:
                return False
            
            print(f"  [检测到中间页面] URL: {current_url}")
            
            # 尝试点击"继续访问"或"在浏览器查看"按钮
            continue_button_selectors = [
                ("xpath", "//*[contains(text(), '继续访问')]"),
                ("xpath", "//*[contains(text(), '在浏览器查看')]"),
                ("xpath", "//*[contains(text(), '查看商品详情')]"),
                ("xpath", "//*[contains(text(), '打开看看')]"),
                ("css", "[class*='continue']"),
                ("css", "[class*='open']"),
                ("css", "a[href*='item']"),
                ("css", "a[href*='detail']"),
            ]
            
            for by_type, selector in continue_button_selectors:
                try:
                    if by_type == "xpath":
                        elements = self.driver.find_elements(By.XPATH, selector)
                    else:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for element in elements:
                        if element.is_displayed():
                            text = element.text.strip() if element.text else ""
                            print(f"  找到按钮: {text}")
                            
                            # 滚动到按钮
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                            time.sleep(0.03)
                            
                            # 点击按钮
                            try:
                                element.click()
                            except:
                                self.driver.execute_script("arguments[0].click();", element)
                            
                            print(f"  ✓ 点击按钮成功，等待页面跳转...")
                            time.sleep(0.05)
                            
                            # 等待页面跳转完成
                            for _ in range(5):
                                new_url = self.driver.current_url
                                if new_url != current_url and ('item' in new_url or 'detail' in new_url):
                                    print(f"  ✓ 已跳转到商品页面: {new_url}")
                                    return True
                                time.sleep(0.03)
                            
                            return True
                except Exception as e:
                    continue
            
            # 如果没有找到按钮，尝试直接提取商品链接
            try:
                print("  尝试提取商品链接...")
                item_link = self.driver.execute_script("""
                    var links = document.querySelectorAll('a[href*="item"], a[href*="detail"]');
                    for (var i = 0; i < links.length; i++) {
                        var href = links[i].getAttribute('href');
                        if (href && (href.includes('item') || href.includes('detail'))) {
                            return href;
                        }
                    }
                    return null;
                """)
                
                if item_link:
                    if not item_link.startswith('http'):
                        item_link = 'https:' + item_link
                    print(f"  提取到商品链接: {item_link}")
                    self.driver.get(item_link)
                    time.sleep(0.05)
                    return True
            except Exception as e:
                print(f"  提取链接失败: {e}")
            
            print("  未能处理中间页面，继续尝试...")
            return False
            
        except Exception as e:
            print(f"  处理中间页面时出错: {e}")
            return False
    
    def _is_error_page(self):
        """检测是否是错误页面"""
        try:
            current_url = self.driver.current_url.lower()
            page_source = self.driver.page_source
            page_title = self.driver.title

            # 登录页不是错误页，后续会交给登录逻辑处理
            if 'login.taobao.com' in current_url or ('login' in current_url and ('taobao.com' in current_url or 'tmall.com' in current_url)):
                return False
            
            # 检查URL是否包含错误标识
            if 'error' in current_url or 'noitem' in current_url:
                return True
            
            # 检查页面标题
            if '宝贝不存在' in page_title or '页面不存在' in page_title or '访问受限' in page_title:
                return True
            
            # 检查页面内容
            error_keywords = [
                '您查看的宝贝不存在',
                '可能已下架或者被转移',
                '很抱歉，您查看的宝贝不存在',
                '页面不存在',
                '商品已下架',
                '商品不存在',
                '该商品已下架',
                '访问受限',
                '请使用我们的App',
                '请在手机淘宝打开',
                '请在App内查看',
                '当前访问人数过多',
                '系统繁忙',
            ]
            
            for keyword in error_keywords:
                if keyword in page_source:
                    print(f"  [检测到错误页面] 关键词: {keyword}")
                    return True
            
            # 检查是否是空页面或加载失败
            if len(page_source) < 1000:
                print("  [警告] 页面内容过少，可能加载失败")
                return True
            
            # 检查是否需要使用手机淘宝App
            if 'taobao' in current_url and ('请在' in page_source or '使用App' in page_source):
                print("  [警告] 页面要求使用手机淘宝App")
                return True
            
            return False
            
        except Exception as e:
            print(f"检测错误页面时出错: {e}")
            return False
    
    def _get_error_message(self):
        """获取错误页面的错误信息"""
        try:
            page_source = self.driver.page_source
            
            # 尝试提取错误信息
            error_messages = [
                ('您查看的宝贝不存在，可能已下架或者被转移', '商品不存在，可能已下架或被转移'),
                ('商品已下架', '商品已下架'),
                ('页面不存在', '页面不存在'),
            ]
            
            for source_text, display_text in error_messages:
                if source_text in page_source:
                    return display_text
            
            # 检查URL
            current_url = self.driver.current_url
            if 'error.item.taobao.com' in current_url:
                return '商品不存在或已下架，请检查商品ID是否正确'
            if 'noitem' in current_url:
                return '商品不存在，请检查商品ID是否正确'
            
            return '商品页面无法访问，请检查商品ID或链接是否正确'
            
        except Exception as e:
            return f'访问商品页面出错: {e}'
            
            # 点击"累计评价"标签
            if not self._click_comment_tab():
                print("无法找到评论标签，尝试滚动页面...")
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
                time.sleep(0.03)
                if not self._click_comment_tab():
                    print("仍未找到评论标签")
                    if progress_callback:
                        progress_callback(0, max_comments, '未找到评论区域，页面可能已变化')
                    return []
            
            time.sleep(0.03)
            
            # 爬取评论 - 按数量爬取
            page = 1
            while len(self.comments) < max_comments:
                print(f"正在爬取第 {page} 页评论... (当前已获取 {len(self.comments)}/{max_comments} 条)")
                if progress_callback:
                    progress_callback(len(self.comments), max_comments, f'正在爬取第 {page} 页...')
                
                # 获取当前页评论
                comments = self._extract_comments(product_name, item_id)
                
                # 如果没有获取到新评论，说明已经没有更多评论了
                if len(comments) == 0:
                    print("  当前页没有评论，停止爬取")
                    break
                
                self.comments.extend(comments)
                print(f"第 {page} 页获取到 {len(comments)} 条评论，累计 {len(self.comments)} 条")
                
                if progress_callback:
                    progress_callback(len(self.comments), max_comments, f'第 {page} 页获取 {len(comments)} 条')
                
                # 如果已经达到目标数量，停止爬取
                if len(self.comments) >= max_comments:
                    print(f"已达到目标数量 {max_comments} 条，停止爬取")
                    break
                
                # 翻页
                if not self._next_page():
                    print("无法翻到下一页，停止爬取")
                    break
                time.sleep(0.03)
                page += 1
            
            # 如果评论数量超过目标，截取到目标数量
            if len(self.comments) > max_comments:
                self.comments = self.comments[:max_comments]
            
            print(f"共爬取 {len(self.comments)} 条评论")
            return self.comments
            
        except Exception as e:
            print(f"爬取评论时出错: {e}")
            import traceback
            traceback.print_exc()
            return self.comments
    
    def _get_product_name(self):
        """获取商品名称"""
        try:
            # 尝试多种选择器（支持淘宝、天猫、京东）
            selectors = [
                # 京东商品标题
                '.sku-name',
                '.itemInfo-wrap .sku-name',
                '.itemInfo-wrap .item-name',
                'h1.sku-name',
                '.product-intro .item-name',
                # 淘宝/天猫商品标题
                'h1[data-title]',
                '.tb-main-title',
                'h1.Title--titleText--3CtnTxO',
                '.ItemHeader--mainTitle--3Iq5wMl span',
                '.tb-detail-hd h1',
                # 通用标题选择器
                'h1[class*="title"]',
                'h1[class*="name"]',
                '.product-title',
                '.goods-title',
            ]
            
            for selector in selectors:
                try:
                    element = self.driver.find_element(By.CSS_SELECTOR, selector)
                    text = element.text.strip()
                    if text and len(text) > 2:
                        print(f"  [商品名称] 使用选择器: {selector}")
                        return text
                except NoSuchElementException:
                    continue
            
            # 尝试从页面标题获取
            page_title = self.driver.title
            if page_title:
                # 清理页面标题，移除网站名称
                for suffix in ['-京东', '_京东', '-淘宝', '_淘宝', '-天猫', '_天猫', '京东(JD.COM)', '淘宝网', '天猫']:
                    if suffix in page_title:
                        page_title = page_title.split(suffix)[0].strip()
                        break
                if page_title and len(page_title) > 2:
                    print(f"  [商品名称] 从页面标题获取: {page_title}")
                    return page_title
            
            return "未知商品"
        except Exception as e:
            print(f"  获取商品名称失败: {e}")
            return "未知商品"
    
    def _click_comment_tab(self):
        """点击评论标签 - 增强版，改进滚动逻辑"""
        try:
            print("  正在查找评论标签...")
            
            # 检测当前平台
            current_url = self.driver.current_url
            is_jd = 'jd.com' in current_url
            
            if is_jd:
                # 京东标签选择器
                jd_selectors = [
                    ("xpath", "//*[contains(text(), '买家评价')]"),
                    ("xpath", "//*[contains(text(), '大家评')]"),
                    ("xpath", "//a[contains(@href, '#comment')]"),
                    ("css", "[data-anchor='comment']"),
                    ("css", "#detail .tab-con:nth-child(1)"),  # 通常是第一个标签
                ]
                
                for by_type, selector in jd_selectors:
                    try:
                        if by_type == "xpath":
                            elements = self.driver.find_elements(By.XPATH, selector)
                        else:
                            elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        
                        for element in elements:
                            if element.is_displayed():
                                text = element.text.strip() if element.text else ""
                                if '评价' in text or 'comment' in selector:
                                    print(f"  找到京东评价标签: {text}")
                                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                                    try:
                                        element.click()
                                        print("  点击京东评价标签成功")
                                        return True
                                    except:
                                        self.driver.execute_script("arguments[0].click();", element)
                                        print("  JavaScript点击京东评价标签成功")
                                        return True
                    except Exception as e:
                        continue
                
                # 京东如果没有找到标签，直接滚动到评论区域
                print("  未找到京东评价标签，尝试滚动到评论区域...")
                self.driver.execute_script("window.scrollTo(0, 800);")
                return True
            
            # ========== 淘宝/天猫 2025新版标签选择器 ==========
            # 直接开始查找标签区域
            print("  开始查找标签区域...")
            
            # 快速滚动查找标签区域
            print("  滚动查找标签区域...")
            tab_found = False
            for scroll_pos in [600, 1000]:  # 减少到2个位置
                self.driver.execute_script(f"window.scrollTo(0, {scroll_pos});")
                
                # 检查是否找到标签
                tab_elements = self.driver.find_elements(By.CSS_SELECTOR, '.tabTitleItem--z4AoobEz, [class*="tabTitleItem"]')
                if tab_elements:
                    print(f"  在位置 {scroll_pos}px 找到标签区域")
                    tab_found = True
                    break
            
            if not tab_found:
                print("  警告: 未找到标签区域，将继续尝试...")
            
            # 淘宝2025新版标签选择器（增强版）
            tb2025_selectors = [
                # 通过文本内容精确查找
                ("xpath", "//span[contains(@class, 'tabTitle') and contains(text(), '用户评价')]"),
                ("xpath", "//div[contains(@class, 'tabTitleItem')]//span[contains(text(), '用户评价')]"),
                ("xpath", "//*[contains(@class, 'tabTitleItem')]//*[contains(text(), '用户评价')]"),
                # 通过class名查找
                ("css", ".tabTitleItem--z4AoobEz:first-child"),
                ("css", ".tabTitleItem--z4AoobEz:not(.isActive--rYriMk4s):first-child"),
                ("css", "[class*='tabTitleItem']:first-child"),
                # 更通用的选择器
                ("xpath", "//div[contains(@class, 'tabTitleList')]//div[contains(@class, 'tabTitleItem')][1]"),
                ("xpath", "//div[contains(@class, 'TitleTabs')]//div[contains(@class, 'tabTitleItem')][1]"),
            ]
            
            for by_type, selector in tb2025_selectors:
                try:
                    if by_type == "xpath":
                        elements = self.driver.find_elements(By.XPATH, selector)
                    else:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for element in elements:
                        if element.is_displayed():
                            text = element.text.strip() if element.text else ""
                            print(f"  找到评价标签: '{text}'")
                            
                            # 滚动到元素可见
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                            
                            # 尝试点击
                            try:
                                element.click()
                                print("  ✓ 点击评价标签成功")
                                return True
                            except Exception as click_err:
                                print(f"  普通点击失败，尝试JavaScript点击: {click_err}")
                                try:
                                    self.driver.execute_script("arguments[0].click();", element)
                                    print("  ✓ JavaScript点击评价标签成功")
                                    return True
                                except Exception as js_err:
                                    print(f"  JavaScript点击也失败: {js_err}")
                                    continue
                except Exception as e:
                    continue
            
            # 备用方法1：通过JavaScript直接查找并点击
            try:
                print("  尝试通过JavaScript查找评价标签...")
                result = self.driver.execute_script("""
                    // 淘宝2025新版标签查找 - 多种方式
                    var selectors = [
                        '.tabTitleItem--z4AoobEz',
                        '[class*="tabTitleItem"]',
                        '.tabTitleList--H7QVgtLH > div',
                        '[class*="tabTitleList"] > [class*="tabTitleItem"]'
                    ];
                    
                    for (var s = 0; s < selectors.length; s++) {
                        var tabItems = document.querySelectorAll(selectors[s]);
                        for (var i = 0; i < tabItems.length; i++) {
                            var tab = tabItems[i];
                            var text = tab.textContent || tab.innerText || '';
                            if (text.includes('用户评价')) {
                                // 检查是否已经激活
                                var className = tab.className || '';
                                if (!className.includes('isActive') && !className.includes('active')) {
                                    tab.click();
                                    return 'Clicked tab: ' + text;
                                } else {
                                    return 'Tab already active: ' + text;
                                }
                            }
                        }
                    }
                    
                    // 如果没有找到，查找任何包含"用户评价"的元素
                    var allElements = document.querySelectorAll('span, div');
                    for (var i = 0; i < allElements.length; i++) {
                        var el = allElements[i];
                        var text = el.textContent || el.innerText || '';
                        if (text.trim() === '用户评价') {
                            el.click();
                            return 'Clicked element: ' + text;
                        }
                    }
                    return null;
                """)
                if result:
                    print(f"  ✓ JavaScript点击成功: {result}")
                    return True
            except Exception as e:
                print(f"  JavaScript点击失败: {e}")
            
            # 备用方法2：模拟键盘Tab键切换到用户评价标签
            try:
                print("  尝试通过Tab键切换到评价标签...")
                # 先点击标签列表区域获得焦点
                tab_list = self.driver.find_element(By.CSS_SELECTOR, ".tabTitleList--H7QVgtLH, [class*='tabTitleList']")
                if tab_list:
                    tab_list.click()
                    # 发送Tab键
                    from selenium.webdriver.common.keys import Keys
                    tab_list.send_keys(Keys.TAB)
                    tab_list.send_keys(Keys.ENTER)
                    print("  ✓ 通过Tab键切换标签")
                    return True
            except Exception as e:
                print(f"  Tab键切换失败: {e}")
            
            # 备用方法3：尝试通过URL直接跳转到评价区域
            current_url = self.driver.current_url
            if 'item.taobao.com' in current_url or 'detail.tmall.com' in current_url:
                print("  尝试通过URL跳转...")
                comment_url = current_url.split('#')[0] + '#detail'
                try:
                    self.driver.get(comment_url)
                    self.driver.execute_script("window.scrollTo(0, 600);")  # 滚动到评价区域大致位置
                    return True
                except:
                    pass
            
            print("  未能找到评价标签，但继续尝试提取...")
            return True
            
        except Exception as e:
            print(f"  点击评论标签失败: {e}")
            return True

    def _fast_click_show_all_comments(self):
        """快速点击“查看全部评价/评论”，不做长时间滚动和等待。"""
        try:
            current_url = self.driver.current_url.lower()
            if 'jd.com' in current_url:
                return False

            quick_selectors = [
                ("xpath", "//*[contains(text(), '查看全部评价')]") ,
                ("xpath", "//*[contains(text(), '全部评价')]") ,
                ("xpath", "//*[contains(text(), '查看全部评论')]") ,
                ("xpath", "//*[contains(text(), '全部评论')]") ,
                ("css", "[class*='ShowButton']"),
                ("css", "[class*='Comments'] a"),
            ]

            for by_type, selector in quick_selectors:
                try:
                    if by_type == "xpath":
                        elements = self.driver.find_elements(By.XPATH, selector)
                    else:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)

                    for element in elements:
                        try:
                            if not element.is_displayed():
                                continue

                            text = element.text.strip() if element.text else ""
                            if text and not any(keyword in text for keyword in ['查看全部', '全部评价', '查看全部评论', '全部评论']):
                                continue

                            try:
                                self.driver.execute_script("arguments[0].click();", element)
                            except Exception:
                                element.click()

                            print("  ✓ 已立即点击评论入口")
                            time.sleep(3)
                            return True
                        except Exception:
                            continue
                except Exception:
                    continue

            try:
                result = self.driver.execute_script("""
                    var selectors = [
                        '.ShowButton--fMu7HZNs',
                        '[class*="ShowButton"]',
                        '[class*="Comments"] a',
                        '[class*="Comments"] div'
                    ];
                    for (var s = 0; s < selectors.length; s++) {
                        var nodes = document.querySelectorAll(selectors[s]);
                        for (var i = 0; i < nodes.length; i++) {
                            var el = nodes[i];
                            var text = (el.innerText || el.textContent || '').trim();
                            if (text.indexOf('查看全部评价') !== -1 || text.indexOf('全部评价') !== -1 || text.indexOf('查看全部评论') !== -1 || text.indexOf('全部评论') !== -1) {
                                el.click();
                                return text;
                            }
                        }
                    }
                    return null;
                """)
                if result:
                    print(f"  ✓ 已立即点击评论入口: {result}")
                    time.sleep(3)
                    return True
            except Exception:
                pass

            return False
        except Exception:
            return False
    
    def _click_show_all_comments(self):
        """
        点击"查看全部评价"按钮，跳转到完整评论页面 - 增强版
        淘宝2025新版在商品详情页只显示部分评论，需要点击此按钮查看全部
        
        修复：改进滚动逻辑，确保按钮可见
        修复：增强按钮查找逻辑
        """
        try:
            print("  正在查找'查看全部评价'按钮...")
            
            # 检测当前平台
            current_url = self.driver.current_url
            is_jd = 'jd.com' in current_url
            is_taobao = 'taobao.com' in current_url or 'tmall.com' in current_url
            
            # 直接查找按钮，不再固定等待评论区域加载
            print("  开始查找按钮...")
            
            # 快速滚动查找"查看全部评价"按钮
            print("  滚动查找按钮...")
            button_found = False
            
            # 快速滚动到评论区域（减少位置和等待时间）
            for scroll_pos in [1000, 1600]:  # 2个位置
                self.driver.execute_script(f"window.scrollTo(0, {scroll_pos});")
                
                # 检查是否找到按钮
                page_source = self.driver.page_source
                if '查看全部' in page_source or '全部评价' in page_source:
                    print(f"  在位置 {scroll_pos}px 附近找到按钮文本")
                    button_found = True
                    break
            
            if not button_found:
                print("  警告: 未找到按钮文本，继续尝试...")
            
            # 快速滚动到底部
            print("  继续滚动到页面底部...")
            for _ in range(2):
                self.driver.execute_script("""
                    var height = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
                    window.scrollTo(0, height);
                    window.dispatchEvent(new Event('scroll'));
                """)
            
            # 京东平台特殊处理：直接滚动到评价区域并返回成功
            if is_jd:
                print("  【京东】滚动到评价区域...")
                self.driver.execute_script("window.scrollTo(0, 800);")
                # 京东通常在商品页面就可以直接提取评论，不需要跳转
                return True
            
            # 设置页面加载超时，防止卡死（默认30秒，这里设为15秒）
            try:
                self.driver.set_page_load_timeout(8)
            except:
                pass
            
            # 方法1: 使用精确类名查找（淘宝2025新版）
            show_button_selectors = [
                ('css', '.ShowButton--fMu7HZNs'),
                ('css', '.footer--gVLORU06 .ShowButton--fMu7HZNs'),
                ('css', 'div[class*="ShowButton--"]'),
                ('css', '[class*="ShowButton"]'),
                ('xpath', '//div[contains(@class, "ShowButton")]'),
                ('xpath', '//div[contains(@class, "footer")]//div[contains(@class, "ShowButton")]'),
                ('xpath', '//div[contains(text(), "查看全部评价")]'),
                ('xpath', '//div[contains(text(), "全部评价")]'),
                ('xpath', '//span[contains(text(), "查看全部评价")]'),
                ('xpath', '//span[contains(text(), "全部评价")]'),
                ('xpath', '//*[contains(@class, "Comments")]//div[contains(text(), "查看")]'),
                ('xpath', '//*[contains(@class, "Comments")]//*[contains(text(), "全部评价")]'),
            ]
            
            for by_type, selector in show_button_selectors:
                try:
                    if by_type == 'xpath':
                        elements = self.driver.find_elements(By.XPATH, selector)
                    else:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for element in elements:
                        if element.is_displayed():
                            text = element.text.strip() if element.text else ""
                            # 检查是否包含相关文字
                            if any(keyword in text for keyword in ['查看全部', '全部评价', '查看评价']):
                                print(f"  找到'查看全部评价'按钮: '{text}'")
                                
                                # 滚动到按钮位置
                                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                                
                                # 点击按钮 - 直接使用JavaScript点击，避免element.click()阻塞等待页面加载
                                try:
                                    print("  使用JavaScript点击按钮...")
                                    
                                    # 记录点击前的URL和页面内容特征
                                    original_url = self.driver.current_url
                                    original_page_hash = self.driver.execute_script("return document.body.innerHTML.length;")
                                    
                                    self.driver.execute_script("arguments[0].click();", element)
                                    print("  ✓ JavaScript点击'查看全部评价'按钮成功")
                                    time.sleep(3)
                                    
                                    # 动态检测页面跳转，最多等待0.5秒（最小等待）
                                    print("  等待页面跳转...")
                                    max_wait = 0.1
                                    wait_start = time.time()
                                    navigation_success = False
                                    last_log_time = time.time()
                                    check_count = 0
                                    
                                    while time.time() - wait_start < max_wait:
                                        check_count += 1
                                        try:
                                            current_url = self.driver.current_url
                                            elapsed = int(time.time() - wait_start)
                                            
                                            # 每0.2秒打印一次进度
                                            if time.time() - last_log_time >= 0.2:
                                                print(f"  等待跳转中... {elapsed}/{max_wait}秒")
                                                last_log_time = time.time()
                                            
                                            # 检测是否已跳转到评价页面（支持淘宝、天猫、京东）
                                            if 'rate.taobao.com' in current_url or 'rate.tmall.com' in current_url:
                                                print(f"  ✓ 已跳转到评价页面: {current_url}")
                                                navigation_success = True
                                                break
                                            
                                            # 检测URL是否发生变化（可能是其他形式的跳转）
                                            if current_url != original_url:
                                                print(f"  检测到页面跳转")
                                                # 检查新页面是否是评价相关页面
                                                if 'rate' in current_url or 'comment' in current_url:
                                                    print(f"  ✓ 已跳转到评价相关页面")
                                                    navigation_success = True
                                                    break
                                                
                                                # 如果URL变化了但不是评价页面，快速检查是否有评价内容
                                                has_content = self.driver.execute_script("""
                                                    return document.querySelector('[class*=\"Comment\"], [class*=\"rate\"], [class*=\"comment\"]') !== null;
                                                """)
                                                if has_content:
                                                    print(f"  ✓ 页面已加载评价内容")
                                                    navigation_success = True
                                                    break
                                        except Exception as url_err:
                                            # 如果获取URL失败（页面正在跳转），继续等待
                                            pass
                                        
                                        # 检测页面内容是否发生变化（即使没有URL变化）
                                        try:
                                            current_page_hash = self.driver.execute_script("return document.body.innerHTML.length;")
                                            if abs(current_page_hash - original_page_hash) > 200:  # 优化：降低阈值到200
                                                # 快速检查是否有评价内容
                                                has_rate_content = self.driver.execute_script("""
                                                    return document.querySelector('.rate-item, .rate-grid, [class*=\"rate\"], [class*=\"comment\"]') !== null;
                                                """)
                                                if has_rate_content:
                                                    print(f"  ✓ 页面已加载评价内容")
                                                    navigation_success = True
                                                    break
                                        except:
                                            pass
                                        
                                        time.sleep(0.01)
                                    
                                    if navigation_success:
                                        return True
                                    
                                    # 检查是否出现登录框或验证码
                                    if self._check_for_blocking_dialog():
                                        print("  【警告】检测到登录框或验证码，无法继续")
                                        return False
                                    
                                    print("  页面未跳转到评价页面，将尝试备用方案...")
                                    # 尝试直接构造评价页面URL作为备用方案
                                    return self._try_direct_rate_page_navigation()
                                    
                                except Exception as click_err:
                                    print(f"  点击按钮失败: {click_err}")
                                    continue
                except Exception as e:
                    continue
            
            # 方法2: 通过JavaScript直接查找并点击 - 增强版
            try:
                print("  尝试通过JavaScript查找'查看全部评价'...")
                result = self.driver.execute_script("""
                    // 方法1: 查找包含"查看全部评价"的元素
                    var allElements = document.querySelectorAll('div, span, a, button');
                    for (var i = 0; i < allElements.length; i++) {
                        var el = allElements[i];
                        var text = el.textContent || el.innerText || '';
                        if (text.includes('查看全部评价') || (text.includes('全部评价') && text.includes('查看'))) {
                            // 确保元素可见且可点击
                            var rect = el.getBoundingClientRect();
                            if (rect.width > 0 && rect.height > 0 && rect.top >= 0 && rect.bottom <= window.innerHeight) {
                                el.click();
                                return 'Clicked visible element: ' + text;
                            }
                            if (el.offsetParent !== null) {
                                el.click();
                                return 'Clicked: ' + text;
                            }
                        }
                    }
                    
                    // 方法2: 查找footer区域内的ShowButton
                    var footers = document.querySelectorAll('[class*="footer"], [class*="Footer"]');
                    for (var i = 0; i < footers.length; i++) {
                        var footer = footers[i];
                        var buttons = footer.querySelectorAll('[class*="ShowButton"], div, span');
                        for (var j = 0; j < buttons.length; j++) {
                            var btn = buttons[j];
                            var text = btn.textContent || '';
                            if (text.includes('查看') && text.includes('评价')) {
                                btn.click();
                                return 'Clicked footer button: ' + text;
                            }
                        }
                    }
                    
                    // 方法3: 查找Comments区域内的按钮
                    var commentsSections = document.querySelectorAll('[class*="Comments"], [class*="comments"]');
                    for (var i = 0; i < commentsSections.length; i++) {
                        var section = commentsSections[i];
                        var buttons = section.querySelectorAll('div, span, a');
                        for (var j = 0; j < buttons.length; j++) {
                            var btn = buttons[j];
                            var text = btn.textContent || '';
                            if (text.includes('查看全部') || text.includes('全部评价')) {
                                btn.click();
                                return 'Clicked comments section button: ' + text;
                            }
                        }
                    }
                    
                    // 方法4: 查找data-spm-anchor-id包含评价的元素
                    var spmElements = document.querySelectorAll('[data-spm-anchor-id*="detail"]');
                    for (var i = 0; i < spmElements.length; i++) {
                        var el = spmElements[i];
                        var text = el.textContent || '';
                        if (text.includes('评价') && text.includes('查看')) {
                            el.click();
                            return 'Clicked via spm: ' + text;
                        }
                    }
                    
                    return null;
                """)
                if result:
                    print(f"  ✓ JavaScript点击成功: {result}")
                    time.sleep(3)
                    
                    # 动态检测页面跳转，最多等待2秒（优化后）
                    print("  等待页面跳转...")
                    max_wait = 0.15
                    wait_start = time.time()
                    navigation_success = False
                    original_url = self.driver.current_url
                    
                    while time.time() - wait_start < max_wait:
                        try:
                            current_url = self.driver.current_url
                            if 'rate.taobao.com' in current_url or 'rate.tmall.com' in current_url:
                                print(f"  ✓ 已跳转到评价页面: {current_url}")
                                navigation_success = True
                                break
                            # 检测URL是否发生变化
                            if current_url != original_url and ('rate' in current_url or 'comment' in current_url):
                                print(f"  ✓ 已跳转到评价相关页面: {current_url}")
                                navigation_success = True
                                break
                        except:
                            pass
                        time.sleep(0.01)
                    
                    if navigation_success:
                        return True
                    
                    # 检查是否出现登录框或验证码
                    if self._check_for_blocking_dialog():
                        print("  【警告】检测到登录框或验证码，无法继续")
                        return False
                    
                    print("  页面未跳转，将尝试备用方案...")
                    # 尝试直接构造评价页面URL作为备用方案
                    return self._try_direct_rate_page_navigation()
            except Exception as e:
                print(f"  JavaScript查找失败: {e}")
            
            # 方法3: 如果找不到按钮，尝试备用方案
            print("  未找到'查看全部评价'按钮，尝试备用方案...")
            return self._try_direct_rate_page_navigation()
            
        except Exception as e:
            print(f"  点击'查看全部评价'按钮时出错: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _try_direct_rate_page_navigation(self):
        """
        备用方案：直接构造评价页面URL并跳转
        当点击按钮无法跳转到评价页面时使用
        修复：添加对京东的支持
        """
        try:
            print("  [备用方案] 尝试直接构造评价页面URL...")
            current_url = self.driver.current_url
            
            # 检测平台
            is_jd = 'jd.com' in current_url
            is_tmall = 'tmall.com' in current_url
            is_taobao = 'taobao.com' in current_url
            
            # 京东平台：直接在商品页面提取评论，不需要跳转
            if is_jd:
                print("  [京东] 在商品页面直接提取评论，无需跳转")
                # 滚动到评价区域
                self.driver.execute_script("window.scrollTo(0, 800);")
                return True
            
            # 提取商品ID
            import re
            item_id_match = re.search(r'id=(\d+)', current_url)
            if not item_id_match:
                # 尝试其他格式的商品ID
                item_id_match = re.search(r'/(\d{8,})', current_url)
            
            if item_id_match:
                item_id = item_id_match.group(1)

                seller_id = getattr(self, '_current_seller_id', None) or (self._extract_tmall_seller_id() if is_tmall else None)
                
                # 构造评价页面URL - 使用多种可能的URL格式
                rate_urls = []
                if is_tmall:
                    if seller_id:
                        print(f"  [备用方案] 提取到卖家ID: {seller_id}")
                        rate_urls = [
                            f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}&sellerId={seller_id}&order=3&currentPage=1',
                            f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}&sellerId={seller_id}&order=3',
                        ]
                    else:
                        print("  [备用方案] 未能提取卖家ID，使用简化评价页地址")
                        rate_urls = [
                            f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}&order=3&currentPage=1',
                            f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}&order=3',
                            f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}',
                        ]
                elif is_taobao:
                    rate_urls = [
                        f'https://rate.taobao.com/detailCommon.htm?auctionNumId={item_id}',
                        f'https://rate.taobao.com/user-rate-.htm?auctionNumId={item_id}',
                    ]
                
                # 尝试每个URL
                for rate_url in rate_urls:
                    try:
                        print(f"  尝试跳转到: {rate_url}")
                        
                        # 设置较短的页面加载超时，避免卡死
                        self.driver.set_page_load_timeout(4)  # 尽快失败，避免卡住
                        
                        # 在新标签页打开评价页面（避免当前页面卡住）
                        self.driver.execute_script(f"window.open('{rate_url}', '_blank');")
                        
                        # 切换到新标签页
                        self.driver.switch_to.window(self.driver.window_handles[-1])
                        
                        # 检查是否成功加载
                        new_url = self.driver.current_url
                        new_url_lower = new_url.lower()
                        page_title_lower = (self.driver.title or '').lower()
                        is_rate_page = 'rate.tmall.com' in new_url_lower or 'rate.taobao.com' in new_url_lower
                        is_blocked_page = (
                            'punish' in new_url_lower or
                            'captcha' in new_url_lower or
                            '验证码拦截' in page_title_lower or
                            self._check_for_blocking_dialog()
                        )

                        if is_rate_page and not is_blocked_page:
                            print(f"  ✓ 已成功跳转到评价页面: {new_url}")
                            # 关闭原来的标签页
                            if len(self.driver.window_handles) > 1:
                                self.driver.switch_to.window(self.driver.window_handles[0])
                                self.driver.close()
                                self.driver.switch_to.window(self.driver.window_handles[-1])
                            return True
                        else:
                            print(f"  评价页跳转后仍被拦截或未命中评论页: {new_url}")
                            # 关闭失败的标签页
                            self.driver.close()
                            self.driver.switch_to.window(self.driver.window_handles[0])
                            
                    except Exception as url_err:
                        print(f"  该URL尝试失败: {url_err}")
                        # 确保回到主标签页
                        if len(self.driver.window_handles) > 1:
                            try:
                                self.driver.switch_to.window(self.driver.window_handles[0])
                            except:
                                pass
                        continue
                
                print("  [备用方案] 所有URL尝试均失败")
            else:
                print("  [备用方案] 无法提取商品ID")
                
        except Exception as e:
            print(f"  [备用方案] 执行失败: {e}")
        
        print("  备用方案也失败，继续在当前页面提取")
        return False

    def _extract_tmall_seller_id(self):
        """从当前商品页提取天猫/淘宝卖家ID"""
        try:
            if not self.driver:
                return None

            try:
                seller_links = self.driver.find_elements(By.CSS_SELECTOR, 'a[href*="sellerId="], area[href*="sellerId="]')
                for link in seller_links:
                    try:
                        href = link.get_attribute('href') or ''
                    except Exception:
                        continue

                    url_match = re.search(r'[?&]sellerId=(\d+)', href)
                    if url_match and url_match.group(1) != '0':
                        return url_match.group(1)
            except Exception:
                pass

            try:
                from collections import Counter

                image_candidates = []
                image_elements = self.driver.find_elements(By.CSS_SELECTOR, 'img[src*="imgextra"], img[data-src*="imgextra"], source[srcset*="imgextra"]')
                for image in image_elements:
                    for attribute_name in ['src', 'data-src', 'srcset']:
                        try:
                            attribute_value = image.get_attribute(attribute_name) or ''
                        except Exception:
                            continue

                        for match in re.findall(r'imgextra/i\d/(\d{8,})/', attribute_value):
                            if match and match != '0':
                                image_candidates.append(match)

                if image_candidates:
                    return Counter(image_candidates).most_common(1)[0][0]
            except Exception:
                pass

            current_url = self.driver.current_url or ''
            url_match = re.search(r'[?&]sellerId=(\d+)', current_url)
            if url_match and url_match.group(1) != '0':
                return url_match.group(1)

            try:
                js_contexts = [
                    'return window.__ICE_APP_CONTEXT__ ? JSON.stringify(window.__ICE_APP_CONTEXT__) : ""',
                    'return window.__INITIAL_STATE__ ? JSON.stringify(window.__INITIAL_STATE__) : ""',
                    'return window.__NEXT_DATA__ ? JSON.stringify(window.__NEXT_DATA__) : ""',
                ]
                for script in js_contexts:
                    context_text = self.driver.execute_script(script)
                    if not context_text:
                        continue

                    context_match = re.search(r'"sellerId"\s*:\s*"?(\d+)"?', context_text)
                    if context_match and context_match.group(1) != '0':
                        return context_match.group(1)
            except Exception:
                pass

            page_source = self.driver.page_source or ''
            patterns = [
                r'"seller"\s*:\s*\{.*?"sellerId"\s*:\s*"?(\d+)"?',
                r'"sellerId"\s*:\s*"?(\d+)"?',
                r'sellerId=(\d+)',
            ]

            for pattern in patterns:
                match = re.search(pattern, page_source, re.S)
                if match:
                    seller_id = match.group(1)
                    if seller_id and seller_id != '0':
                        return seller_id
        except Exception:
            pass

        return None
    
    def _check_jd_comment_section(self):
        """检查京东页面是否有评价区域"""
        try:
            has_comment_section = self.driver.execute_script("""
                var commentSection = document.querySelector('#comment, [data-anchor="comment"], .comment-wrap, .J-comment-wrap');
                var commentItems = document.querySelectorAll('.comment-item, .comment-con, [class*="comment-item"]');
                return commentSection !== null || commentItems.length > 0;
            """)
            return has_comment_section
        except:
            return False

    def _find_comment_scroll_targets(self):
        """查找当前页面可滚动的评论容器"""
        if not self.driver:
            return []

        selectors = [
            '.comments--ChxC7GEN',
            '.Comments--eCO6Uz4o',
            '[class*="comments--"]',
            '[class*="Comments--"]',
            '.comment-wrap',
            '.comment-list',
            '.J-comment-wrap',
            '.J-comment-list',
            '#comment',
            '[data-anchor="comment"]',
        ]

        targets = []
        seen = set()

        for selector in selectors:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
            except Exception:
                continue

            for element in elements:
                try:
                    if not element.is_displayed():
                        continue

                    is_scrollable = self.driver.execute_script("""
                        var el = arguments[0];
                        if (!el) return false;
                        var style = window.getComputedStyle(el);
                        return el.scrollHeight > el.clientHeight + 20 &&
                               (style.overflowY === 'auto' || style.overflowY === 'scroll' ||
                                style.overflow === 'auto' || style.overflow === 'scroll');
                    """, element)
                    if not is_scrollable:
                        continue

                    signature = self.driver.execute_script("""
                        var el = arguments[0];
                        return (el.className || '') + '|' + (el.id || '');
                    """, element)
                    if signature in seen:
                        continue

                    seen.add(signature)
                    targets.append(element)
                except Exception:
                    continue

        return targets

    def _scroll_comment_targets(self, targets):
        """滚动评论容器到底部，必要时回退到窗口滚动"""
        scrolled = False

        for target in (targets or [])[:2]:
            try:
                self.driver.execute_script("""
                    var el = arguments[0];
                    if (!el) return;
                    var maxTop = Math.max(0, el.scrollHeight - el.clientHeight);
                    if (maxTop <= 0) return;
                    if (el.scrollTop < maxTop) {
                        el.scrollTop = maxTop;
                    }
                    el.dispatchEvent(new Event('scroll', { bubbles: true }));
                """, target)
                scrolled = True
            except Exception:
                continue

        if not scrolled:
            try:
                self.driver.execute_script("""
                    var height = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
                    window.scrollTo(0, height);
                    window.dispatchEvent(new Event('scroll'));
                """)
                scrolled = True
            except Exception:
                pass

        return scrolled

    def _count_loaded_comment_nodes(self):
        """统计当前页面已加载的评论节点数量"""
        selectors = [
            '.Comment--H5QmJwe9',
            '[class*="Comment--"]',
            '.rate-item',
            '.rate-list-item',
            '.tm-rate-item',
            '.comment-item',
            '.comments-item',
            '[class*="comment-item"]',
            '.comment-wrap .item',
            '.comment-list .item',
            '.J-comment-item',
        ]

        for selector in selectors:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    return len(elements)
            except Exception:
                continue

        return 0

    def _ensure_loaded_comment_nodes(self, target_count, max_rounds=20, progress_callback=None):
        """
        仅执行“滚动到底部 -> 统计数量 -> 对比目标”的最小流程。
        """
        try:
            target_count = max(0, int(target_count or 0))
        except Exception:
            target_count = 0

        current_count = self._count_loaded_comment_nodes()
        if target_count <= 0 or current_count >= target_count:
            return current_count

        stagnant_rounds = 0

        for round_index in range(1, max_rounds + 1):
            if current_count >= target_count:
                break

            scrolled = False
            scroll_targets = self._find_comment_scroll_targets()
            if scroll_targets:
                scrolled = self._scroll_comment_targets(scroll_targets)

            if not scrolled:
                try:
                    self.driver.execute_script("""
                        var height = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
                        window.scrollTo(0, height);
                        window.dispatchEvent(new Event('scroll'));
                    """)
                    scrolled = True
                except Exception:
                    pass

            if not scrolled:
                print("  未找到可滚动区域，停止滚动加载")
                break

            time.sleep(0.01)
            time.sleep(1)
            new_count = self._count_loaded_comment_nodes()

            if new_count > current_count:
                current_count = new_count
                stagnant_rounds = 0
                print(f"  滚动加载后评论节点增加到 {current_count} 条 (第 {round_index} 轮)")
                if progress_callback:
                    progress_callback(
                        min(current_count, target_count),
                        target_count,
                        f'加载评论中... {current_count}/{target_count}'
                    )
            else:
                stagnant_rounds += 1
                print(f"  第 {round_index} 轮滚动后评论节点无增长 (当前 {current_count} 条)")

                if stagnant_rounds >= 2:
                    print("  连续两轮无增长，结束数量加载")
                    break

        return current_count
    
    def _extract_comments(self, product_name, item_id):
        """提取当前页面的评论"""
        comments = []
        
        # 快速等待页面加载
        time.sleep(0.05)  # 最小等待50ms
        
        # 检查当前是否在评价页面（支持淘宝、天猫、京东）
        current_url = self.driver.current_url
        is_jd = 'jd.com' in current_url
        is_rate_page = ('rate.taobao.com' in current_url or 
                       'rate.tmall.com' in current_url or
                       (is_jd and ('#comment' in current_url or 
                                  self._check_jd_comment_section())))

        scroll_targets = self._find_comment_scroll_targets()
        
        if is_rate_page:
            print("  检测到在评价详情页面，使用专用提取方法...")
            # 在评价页面短暂等待
            time.sleep(0.05)  # 最小等待50ms
            # 快速滚动加载更多评论
            print("  滚动加载更多评论...")
            if scroll_targets:
                print(f"  找到 {len(scroll_targets)} 个可滚动评论容器")

            last_count = self._count_loaded_comment_nodes()
            no_change_count = 0

            for _ in range(4):
                if self._check_for_blocking_dialog():
                    print("  【警告】检测到登录框或验证码，停止滚动")
                    break

                if not self._scroll_comment_targets(scroll_targets):
                    break

                try:
                    WebDriverWait(self.driver, 0.05).until(
                        lambda driver: self._count_loaded_comment_nodes() > last_count
                    )
                except TimeoutException:
                    pass

                current_count = self._count_loaded_comment_nodes()
                if current_count > last_count:
                    last_count = current_count
                    no_change_count = 0
                else:
                    no_change_count += 1
                    if no_change_count >= 2:
                        break
        else:
            # 先尝试滚动到评论区
            try:
                if scroll_targets:
                    self._scroll_comment_targets(scroll_targets)
                    time.sleep(0.05)  # 最小等待50ms
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.6);")
                time.sleep(0.05)  # 最小等待50ms
                # 再次滚动到底部
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.8);")
                time.sleep(0.05)  # 最小等待50ms
            except:
                pass
        
        
        # 【方案一】如果在完整评价页面，优先使用专用DOM提取方法（更可靠）
        if is_rate_page:
            print("  在完整评价页面，优先使用专用DOM提取方法...")
            comments = self._extract_comments_from_rate_page(product_name, item_id)
            if comments and len(comments) >= 3:
                print(f"  ✓ 从评价页面提取 {len(comments)} 条评论")
                return comments
            elif comments:
                print(f"  从评价页面提取到 {len(comments)} 条评论，尝试补充提取...")
        
        # 【方案二】尝试从页面JSON数据中提取评论（淘宝2025新版）
        print("  尝试从JSON数据提取评论...")
        json_comments = self._extract_comments_from_json(product_name, item_id)
        
        if json_comments:
            print(f"  ✓ 从JSON数据成功提取 {len(json_comments)} 条评论")
            # 如果在评价页面，合并JSON提取和DOM提取的结果
            if is_rate_page and comments:
                existing_contents = {c['content'] for c in comments}
                for c in json_comments:
                    if c['content'] not in existing_contents:
                        comments.append(c)
                        existing_contents.add(c['content'])
                print(f"  合并后共 {len(comments)} 条评论")
            else:
                comments = json_comments
            
            # 如果获取到足够多的评论（>=5条），直接返回
            if len(comments) >= 5:
                return comments
            else:
                print(f"  评论数量较少({len(comments)}条)，尝试DOM提取补充...")
        
        # 【方案三】如果在完整评价页面且上面方法获取不足，再次尝试专用方法
        if is_rate_page:
            print("  再次尝试评价页面专用提取方法...")
            rate_comments = self._extract_comments_from_rate_page(product_name, item_id)
            if rate_comments:
                if not comments:
                    comments = rate_comments
                else:
                    # 合并去重
                    existing_contents = {c['content'] for c in comments}
                    for c in rate_comments:
                        if c['content'] not in existing_contents:
                            comments.append(c)
                            existing_contents.add(c['content'])
                print(f"  ✓ 从评价页面共提取 {len(comments)} 条评论")
                if len(comments) >= 3:
                    return comments
        
        # 【方案三】如果JSON提取失败，尝试使用DOM选择器提取
        print("  JSON提取未找到评论，尝试DOM选择器...")
        dom_comments = self._extract_comments_precise(product_name, item_id)

        if dom_comments:
            if comments:
                existing_contents = {c['content'] for c in comments}
                for c in dom_comments:
                    if c['content'] not in existing_contents:
                        comments.append(c)
                        existing_contents.add(c['content'])
                print(f"  ✓ 从DOM选择器补充后共 {len(comments)} 条评论")
                return comments

            print(f"  ✓ 从DOM选择器成功提取 {len(dom_comments)} 条评论")
            return dom_comments
        elif comments:
            print(f"  保留已提取的 {len(comments)} 条评论")
            return comments
        
        # 如果精确方法没找到，尝试备用方法
        print("  精确提取未找到评论，尝试备用方法...")
        fallback_comments = self._extract_comments_fallback(product_name, item_id)

        if fallback_comments:
            if comments:
                existing_contents = {c['content'] for c in comments}
                for c in fallback_comments:
                    if c['content'] not in existing_contents:
                        comments.append(c)
                        existing_contents.add(c['content'])
                print(f"  ✓ 从备用方法补充后共 {len(comments)} 条评论")
                return comments

            print(f"  ✓ 从备用方法成功提取 {len(fallback_comments)} 条评论")
            return fallback_comments

        if comments:
            print(f"  保留已提取的 {len(comments)} 条评论")
            return comments

        print("  ✗ 所有方法都未能提取到评论")
        return comments

    def _collect_rate_page_comments(self, product_name, item_id, seen_signatures=None):
        """收集当前已经加载到评价页 DOM 里的评论。"""
        comments = []
        if seen_signatures is None:
            seen_signatures = set()

        def build_comment_signature(comment):
            review_time = comment.get('review_time')
            if hasattr(review_time, 'isoformat'):
                review_time_key = review_time.isoformat()
            elif review_time:
                review_time_key = str(review_time)
            else:
                review_time_key = ''

            return (
                (comment.get('content') or '').strip(),
                review_time_key,
                str(comment.get('rating') or ''),
                (comment.get('user_name') or '').strip(),
            )

        try:
            comment_time_map = {}
            try:
                comment_containers = self.driver.find_elements(
                    By.CSS_SELECTOR,
                    '.Comment--H5QmJwe9, [class*="Comment--"], .rate-item, .rate-list-item, .tm-rate-item, .comment-item, [class*="RateItem"], [class*="CommentItem"], [data-spm*="rate"]'
                )
                for container in comment_containers:
                    try:
                        content_elem = container.find_element(
                            By.CSS_SELECTOR,
                            '.content--uonoOhaz, [class*="content--"], .rate-content, [class*="rate-content"]'
                        )
                        content = content_elem.text.strip()
                        if content and content not in comment_time_map:
                            comment_time_map[content] = self._extract_time(container)
                    except Exception:
                        try:
                            text = (container.text or '').strip()
                            if not text:
                                continue
                            for line in text.splitlines():
                                line = line.strip()
                                if line and len(line) >= 5 and line not in comment_time_map:
                                    comment_time_map[line] = self._extract_time(container)
                                    break
                        except Exception:
                            continue
            except Exception:
                pass

            script = """
            (function() {
                var results = [];
                var strictExclude = [
                    '登录', '注册', '购物车', '收藏夹', '我的订单', '我的淘宝',
                    '立即购买', '加入购物车', '确认收货', '淘宝网', '淘宝',
                    '天猫', '返回顶部', '上一页', '下一页', '页码'
                ];
                var selectors = [
                    '.Comment--H5QmJwe9', '[class*="Comment--"]',
                    '.rate-item', '.rate-list-item', '.tm-rate-item',
                    '.comment-item', '[class*="RateItem"]', '[class*="CommentItem"]',
                    '.rate-grid tr', '.rate-list tr', 'table tr',
                    'p', 'div > span', '.content', '[class*="content"]',
                    '[data-spm*="rate"]'
                ];

                function addCandidate(rawText) {
                    var text = (rawText || '').trim();
                    if (!text) return;

                    var lines = text.split('\n').map(function(line) { return line.trim(); }).filter(function(line) { return line; });
                    var candidate = '';

                    for (var i = 0; i < lines.length; i++) {
                        var line = lines[i];
                        if (/^20\d{2}[-/]\d{1,2}[-/]\d{1,2}/.test(line)) continue;
                        if (/^\d{4}[-/]\d{1,2}/.test(line)) continue;
                        if (line.length < 5) continue;
                        if (line.indexOf('：') !== -1 && line.length < 20) continue;
                        if (strictExclude.some(function(kw) { return line.indexOf(kw) !== -1; })) continue;
                        candidate = line;
                        break;
                    }

                    if (!candidate && text.length >= 5 && text.length <= 800) {
                        var hasExclude = strictExclude.some(function(kw) { return text.indexOf(kw) !== -1; });
                        if (!hasExclude) {
                            candidate = text;
                        }
                    }

                    if (candidate && !results.some(function(item) { return item.text === candidate; })) {
                        results.push({text: candidate});
                    }
                }

                selectors.forEach(function(selector) {
                    document.querySelectorAll(selector).forEach(function(el) {
                        addCandidate(el.innerText || '');
                    });
                });

                return results.slice(0, 200);
            })();
            """

            results = self.driver.execute_script(script)

            if results:
                print(f"  从评价页面JavaScript提取到 {len(results)} 条候选评论")
                batch_signatures = set()

                for result in results:
                    if isinstance(result, dict):
                        text = (result.get('content') or result.get('text') or '').strip()
                        time_text = (result.get('time') or '').strip()
                    else:
                        text = str(result).strip()
                        time_text = ''

                    if not text:
                        continue

                    if not self._is_valid_comment(text, product_name):
                        continue

                    review_time = comment_time_map.get(text)
                    if not review_time and time_text:
                        review_time = self._parse_time(time_text)

                    comment = {
                        'product_id': item_id,
                        'product_name': product_name,
                        'content': text,
                        'rating': None,
                        'review_time': review_time,
                        'source': 'taobao_crawler'
                    }

                    signature = build_comment_signature(comment)
                    if signature in seen_signatures or signature in batch_signatures:
                        continue

                    batch_signatures.add(signature)
                    comments.append(comment)

                print(f"  验证后剩余 {len(comments)} 条有效评论")
            else:
                print("  JavaScript提取未找到评论")

        except Exception as e:
            print(f"  从评价页面提取评论出错: {e}")
            import traceback
            traceback.print_exc()

        return comments
    
    def _extract_comments_from_rate_page(self, product_name, item_id):
        """
        从完整评价页面（rate.taobao.com/rate.tmall.com）提取评论
        这个页面结构与商品详情页不同，需要特殊处理
        """
        comments = []

        def build_comment_signature(comment):
            review_time = comment.get('review_time')
            if hasattr(review_time, 'isoformat'):
                review_time_key = review_time.isoformat()
            elif review_time:
                review_time_key = str(review_time)
            else:
                review_time_key = ''

            return (
                (comment.get('content') or '').strip(),
                review_time_key,
                str(comment.get('rating') or ''),
                (comment.get('user_name') or '').strip(),
            )
        
        try:
            # 等待评论加载
            time.sleep(0.02)

            # 快速滚动加载评论
            print("  评价页面：快速滚动加载评论...")
            scroll_start_time = time.time()
            max_scroll_time = 0.4
            last_count = self._count_loaded_comment_nodes()
            no_change_count = 0

            for scroll in range(6):
                if time.time() - scroll_start_time > max_scroll_time:
                    print("  滚动加载超时，停止")
                    break

                if self._check_for_blocking_dialog():
                    print("  【警告】检测到登录框或验证码，停止滚动")
                    break

                scroll_targets = self._find_comment_scroll_targets()
                if scroll == 0 and scroll_targets:
                    print(f"  发现 {len(scroll_targets)} 个可滚动评论容器")

                if not self._scroll_comment_targets(scroll_targets):
                    break

                try:
                    WebDriverWait(self.driver, 0.05).until(
                        lambda driver: self._count_loaded_comment_nodes() > last_count
                    )
                except TimeoutException:
                    pass

                current_count = self._count_loaded_comment_nodes()
                if current_count > last_count:
                    print(f"  评论节点增加到 {current_count} 个")
                    last_count = current_count
                    no_change_count = 0
                else:
                    no_change_count += 1
                    if no_change_count >= 2:
                        break

                time.sleep(0.01)
                time.sleep(1)

            # 先从评论容器里建立内容到时间的映射，后续JS结果可以直接补齐时间字段
            comment_time_map = {}
            try:
                comment_containers = self.driver.find_elements(
                    By.CSS_SELECTOR,
                    '.Comment--H5QmJwe9, [class*="Comment--"]'
                )
                for container in comment_containers:
                    try:
                        content_elem = container.find_element(
                            By.CSS_SELECTOR,
                            '.content--uonoOhaz, [class*="content--"]'
                        )
                        content = content_elem.text.strip()
                        if content and content not in comment_time_map:
                            comment_time_map[content] = self._extract_time(container)
                    except Exception:
                        continue
            except Exception:
                pass
            
            # 方法1: 使用JavaScript提取评价页面的评论
            script = """
            (function() {
                var results = [];
                
                // 严格排除的关键词
                var strictExclude = [
                    '登录', '注册', '购物车', '收藏夹', '我的订单', '我的淘宝',
                    '立即购买', '加入购物车', '确认收货', '淘宝网', '淘宝',
                    '天猫', '返回顶部', '上一页', '下一页', '页码'
                ];
                
                // 方法1: 通过常见的评价class查找 - 增强版
                var selectors = [
                    // rate.taobao.com 专用选择器
                    '.rate-item', '.rate-list-item', '[class*="rate-item"]',
                    '.rate-grid tr', '.rate-grid-column',
                    // rate.tmall.com 专用选择器
                    '.tm-rate-item', '[class*="tm-rate"]',
                    // 通用评论选择器
                    '.comment-item', '[class*="comment-item"]',
                    '[class*="RateItem"]', '[class*="CommentItem"]',
                    // 淘宝2025新版在评价页面的可能选择器
                    '[class*="Comment--"]', '[class*="content--"]',
                    // 通过data-spm查找评价相关元素
                    '[data-spm*="rate"]'
                ];
                
                selectors.forEach(function(selector) {
                    var elems = document.querySelectorAll(selector);
                    elems.forEach(function(el) {
                        var text = (el.innerText || '').trim();
                        // 评价通常包含日期和用户信息
                        if (text.length >= 10 && text.length <= 800 && 
                            (text.includes('20') || /\d{4}[-/]\d{2}/.test(text))) {
                            // 过滤掉包含排除词的
                            var hasExclude = strictExclude.some(function(kw) {
                                return text.indexOf(kw) !== -1;
                            });
                            if (!hasExclude) {
                                // 尝试提取纯评论内容（去除用户信息）
                                var lines = text.split('\\n').filter(function(l) { return l.trim(); });
                                var content = '';
                                for (var i = 0; i < lines.length; i++) {
                                    var line = lines[i].trim();
                                    // 跳过日期行、用户行、标签行
                                    if (/^20\d{2}[-/]/.test(line)) continue;
                                    if (line.length < 5) continue;
                                    if (line.includes('：') && line.length < 20) continue;
                                    // 找到评论内容
                                    if (line.length >= 5 && !strictExclude.some(function(kw) { return line.includes(kw); })) {
                                        content = line;
                                        break;
                                    }
                                }
                                if (content && !results.some(function(r) { return r.text === content; })) {
                                    results.push({text: content, source: 'selector:' + selector});
                                }
                            }
                        }
                    });
                });
                
                // 方法2: 通过表格行提取（rate.taobao.com常用表格布局）
                var tableRows = document.querySelectorAll('.rate-grid tr, .rate-list tr, table tr');
                tableRows.forEach(function(row) {
                    var cells = row.querySelectorAll('td');
                    if (cells.length >= 2) {
                        // 通常评论在第二个或第三个单元格
                        for (var i = 1; i < cells.length && i < 4; i++) {
                            var text = cells[i].innerText.trim();
                            if (text.length >= 10 && text.length <= 500 && 
                                !strictExclude.some(function(kw) { return text.indexOf(kw) !== -1; })) {
                                // 检查是否包含日期
                                if (/20\d{2}/.test(row.innerText)) {
                                    if (!results.some(function(r) { return r.text === text; })) {
                                        results.push({text: text, source: 'table-row'});
                                    }
                                    break;
                                }
                            }
                        }
                    }
                });
                
                // 方法3: 通过段落查找
                var paragraphs = document.querySelectorAll('p, div > span, .content, [class*="content"]');
                paragraphs.forEach(function(p) {
                    var text = (p.innerText || '').trim();
                    // 中文评论特征
                    var chineseChars = (text.match(/[\\u4e00-\\u9fa5]/g) || []).length;
                    if (chineseChars > 10 && text.length >= 15 && text.length <= 300) {
                        var hasExclude = strictExclude.some(function(kw) {
                            return text.indexOf(kw) !== -1;
                        });
                        if (!hasExclude && !results.some(function(r) { return r.text === text; })) {
                            results.push({text: text, source: 'paragraph'});
                        }
                    }
                });
                
                // 方法4: 查找包含评价关键词的文本
                var commentKeywords = ['不错', '很好', '满意', '喜欢', '质量', '发货', '物流', '包装', '服务', '宝贝', '收到', '购买'];
                var allDivs = document.querySelectorAll('div, p');
                allDivs.forEach(function(div) {
                    var text = div.innerText || '';
                    if (text.length > 15 && text.length < 400) {
                        var hasKeyword = commentKeywords.some(function(kw) {
                            return text.indexOf(kw) !== -1;
                        });
                        if (hasKeyword) {
                            var hasExclude = strictExclude.some(function(kw) {
                                return text.indexOf(kw) !== -1;
                            });
                            if (!hasExclude && !results.some(function(r) { return r.text === text; })) {
                                results.push({text: text, source: 'keyword'});
                            }
                        }
                    }
                });
                
                // 过滤和去重
                var seen = {};
                var filteredResults = [];
                results.forEach(function(item) {
                    var text = item.text;
                    if (text.length < 5 || text.length > 800) return;
                    if (!seen[text]) {
                        seen[text] = true;
                        filteredResults.push(text);
                    }
                });
                
                return filteredResults.slice(0, 200);  // 最多返回200条
            })();
            """
            
            results = self.driver.execute_script(script)
            
            if results:
                print(f"  从评价页面JavaScript提取到 {len(results)} 条候选评论")
                seen = set()
                for result in results:
                    if isinstance(result, dict):
                        text = (result.get('content') or result.get('text') or '').strip()
                        time_text = (result.get('time') or '').strip()
                    else:
                        text = str(result).strip()
                        time_text = ''

                    if not text or text in seen:
                        continue
                    seen.add(text)

                    if self._is_valid_comment(text, product_name):
                        review_time = comment_time_map.get(text)
                        if not review_time and time_text:
                            review_time = self._parse_time(time_text)

                        comments.append({
                            'product_id': item_id,
                            'product_name': product_name,
                            'content': text,
                            'rating': None,
                            'review_time': review_time,
                            'source': 'taobao_crawler'
                        })
                print(f"  验证后剩余 {len(comments)} 条有效评论")
            else:
                print("  JavaScript提取未找到评论")

            # 继续下滚并增量收集后续加载的评论
            seen_signatures = {build_comment_signature(comment) for comment in comments}
            scroll_start_time = time.time()
            max_scroll_time = 3.0
            max_scroll_rounds = 8
            no_change_count = 0
            last_count = self._count_loaded_comment_nodes()

            if comments:
                print(f"  初始已提取 {len(comments)} 条评论，继续下滚加载更多...")

            for scroll_round in range(max_scroll_rounds):
                if time.time() - scroll_start_time > max_scroll_time:
                    print("  滚动加载超时，停止")
                    break

                if len(comments) >= 200:
                    print("  已达到评价页提取上限，停止滚动")
                    break

                if self._check_for_blocking_dialog():
                    print("  【警告】检测到登录框或验证码，停止滚动")
                    break

                scroll_targets = self._find_comment_scroll_targets()
                if scroll_round == 0 and scroll_targets:
                    print(f"  发现 {len(scroll_targets)} 个可滚动评论容器")

                if not self._scroll_comment_targets(scroll_targets):
                    break

                try:
                    WebDriverWait(self.driver, 0.05).until(
                        lambda driver: self._count_loaded_comment_nodes() > last_count
                    )
                except TimeoutException:
                    pass

                current_count = self._count_loaded_comment_nodes()
                if current_count > last_count:
                    print(f"  评论节点增加到 {current_count} 个")
                    last_count = current_count

                time.sleep(0.03)
                time.sleep(1)

                batch_comments = self._collect_rate_page_comments(product_name, item_id, seen_signatures)
                new_added = 0
                for comment in batch_comments:
                    signature = build_comment_signature(comment)
                    if signature in seen_signatures:
                        continue
                    seen_signatures.add(signature)
                    comments.append(comment)
                    new_added += 1

                if new_added:
                    print(f"  第 {scroll_round + 1} 轮新增 {new_added} 条，累计 {len(comments)} 条")
                    no_change_count = 0
                else:
                    no_change_count += 1
                    if no_change_count >= 3:
                        break

            if len(comments) < 200 and not self._check_for_blocking_dialog():
                final_batch = self._collect_rate_page_comments(product_name, item_id, seen_signatures)
                final_added = 0
                for comment in final_batch:
                    signature = build_comment_signature(comment)
                    if signature in seen_signatures:
                        continue
                    seen_signatures.add(signature)
                    comments.append(comment)
                    final_added += 1
                if final_added:
                    print(f"  最终补充 {final_added} 条，累计 {len(comments)} 条")
                
        except Exception as e:
            print(f"  从评价页面提取评论出错: {e}")
            import traceback
            traceback.print_exc()
        
        return comments
    
    def _extract_comments_from_json(self, product_name, item_id, page_source=None):
        """
        从页面JSON数据中提取评论（淘宝2025新版）
        淘宝2025新版将评论数据以JSON格式嵌入在页面script中
        """
        comments = []

        try:
            allow_direct_fetch = page_source is None
            if page_source is None:
                page_source = self.driver.page_source

            rate_detail = self._extract_tmall_rate_detail_jsonp(page_source)
            if rate_detail:
                rate_comments = self._extract_tmall_rate_list_comments(rate_detail, product_name, item_id)
                if rate_comments:
                    paginator = rate_detail.get('paginator', {})
                    print(f"  [JSONP解析] 第 {paginator.get('page', 1)} 页找到 {len(rate_comments)} 条评论")
                    return rate_comments

            rate_patterns = [
                r'"rateVO":(\{[^}]*"group"[^}]*\{[^}]*"items"[^}]*\}\s*\})',
                r'"rateVO":(\{[^}]*"totalCount"[^}]*"group"[^}]*\})',
            ]

            for pattern in rate_patterns:
                rate_match = re.search(pattern, page_source, re.DOTALL)
                if rate_match:
                    try:
                        rate_json_str = rate_match.group(1)
                        rate_json_str = self._fix_json_string(rate_json_str)
                        rate_data = json.loads(rate_json_str)

                        items = rate_data.get('group', {}).get('items', [])
                        print(f"  [JSON解析] 找到 {len(items)} 条评论数据")

                        for item in items:
                            content = item.get('content', '').strip()
                            if not content:
                                continue

                            review_time = None
                            time_fields = ['dateTime', 'rateDate', 'timestamp', 'createTime', 'time', 'date', 'gmtCreate', 'created']
                            for time_field in time_fields:
                                time_value = item.get(time_field, '')
                                if time_value:
                                    review_time = self._parse_time(str(time_value))
                                    if review_time:
                                        break

                            rating = None
                            rating_fields = ['memberLevel', 'feedback', 'rate', 'star', 'score']
                            for rating_field in rating_fields:
                                rating_value = item.get(rating_field)
                                if rating_value:
                                    try:
                                        rating = int(rating_value)
                                        break
                                    except:
                                        pass

                            comment = {
                                'product_id': item_id,
                                'product_name': product_name,
                                'content': content,
                                'rating': rating,
                                'review_time': review_time,
                                'source': 'taobao_crawler',
                                'user_name': item.get('userName', ''),
                                'sku_info': item.get('skuInfo', ''),
                                'feed_id': item.get('feedId', ''),
                            }

                            if self._is_valid_comment(content, product_name):
                                comments.append(comment)

                        if comments:
                            print(f"  [JSON解析] 成功提取 {len(comments)} 条有效评论")
                            return comments

                    except json.JSONDecodeError as e:
                        print(f"  [JSON解析] JSON解析失败: {e}")
                        continue
                    except Exception as e:
                        print(f"  [JSON解析] 处理失败: {e}")
                        continue

            ice_match = re.search(r'window\.__ICE_APP_CONTEXT__\s*=\s*({.*?});\s*</script>', page_source, re.DOTALL)
            if not ice_match:
                ice_match = re.search(r'var\s+\w+\s*=\s*({\s*"appData".*?"rateVO".*?});\s*for\s*\(var\s+\w+\s+in', page_source, re.DOTALL)

            if ice_match:
                try:
                    ice_json_str = ice_match.group(1)
                    ice_json_str = self._fix_json_string(ice_json_str)
                    ice_data = json.loads(ice_json_str)

                    loader_data = ice_data.get('loaderData', {})
                    home_data = loader_data.get('home', {}).get('data', {})
                    res_data = home_data.get('res', {})
                    components_vo = res_data.get('componentsVO', {})
                    rate_vo = components_vo.get('rateVO', {})

                    if rate_vo:
                        items = rate_vo.get('group', {}).get('items', [])
                        total_count = rate_vo.get('totalCount', '0')
                        print(f"  [ICE上下文] 总评论数: {total_count}, 当前页面: {len(items)} 条")

                        for item in items:
                            content = item.get('content', '').strip()
                            if not content:
                                continue

                            content = content.replace('\\n', ' ').replace('\\t', ' ').replace('\\\\', '\\')

                            review_time = None
                            time_fields = ['dateTime', 'rateDate', 'timestamp', 'createTime', 'time', 'date', 'gmtCreate', 'created']
                            for time_field in time_fields:
                                time_value = item.get(time_field, '')
                                if time_value:
                                    review_time = self._parse_time(str(time_value))
                                    if review_time:
                                        break

                            comment = {
                                'product_id': item_id,
                                'product_name': product_name,
                                'content': content,
                                'rating': None,
                                'review_time': review_time,
                                'source': 'taobao_crawler',
                                'user_name': item.get('userName', ''),
                                'sku_info': item.get('skuInfo', ''),
                                'feed_id': item.get('feedId', ''),
                            }

                            if self._is_valid_comment(content, product_name):
                                comments.append(comment)

                        if comments:
                            print(f"  [ICE上下文] 成功提取 {len(comments)} 条有效评论")
                            return comments

                except json.JSONDecodeError as e:
                    print(f"  [ICE上下文] JSON解析失败: {e}")
                except Exception as e:
                    print(f"  [ICE上下文] 提取失败: {e}")

            current_url = self.driver.current_url if self.driver else ''
            if 'rate.taobao.com' in current_url or 'rate.tmall.com' in current_url:
                print("  [完整评论页] 检测到在完整评论页面")
                full_page_patterns = [
                    r'window\.__INITIAL_STATE__\s*=\s*({.*?});',
                    r'window\.__DATA__\s*=\s*({.*?});',
                    r'"rateList":\s*(\[.*?\])',
                ]

                for pattern in full_page_patterns:
                    try:
                        match = re.search(pattern, page_source, re.DOTALL)
                        if match:
                            json_str = self._fix_json_string(match.group(1))
                            data = json.loads(json_str)

                            rate_list = None
                            if isinstance(data, dict):
                                rate_list = data.get('rateList') or data.get('rateDetail', {}).get('rateList')
                            elif isinstance(data, list):
                                rate_list = data

                            if rate_list:
                                print(f"  [完整评论页] 找到 {len(rate_list)} 条评论数据")
                                for item in rate_list:
                                    content = item.get('content') or item.get('rateContent', '')
                                    if content:
                                        content = content.strip()

                                        review_time = None
                                        time_fields = ['rateDate', 'date', 'dateTime', 'timestamp', 'createTime', 'time', 'gmtCreate', 'created']
                                        for time_field in time_fields:
                                            time_value = item.get(time_field)
                                            if not time_value and time_field == 'rateDate' and 'rate' in item:
                                                time_value = item.get('rate', {}).get('rateDate')
                                            if time_value:
                                                review_time = self._parse_time(str(time_value))
                                                if review_time:
                                                    break

                                        rating = item.get('score')
                                        if not rating and 'rate' in item:
                                            rating = item.get('rate', {}).get('score')

                                        comment = {
                                            'product_id': item_id,
                                            'product_name': product_name,
                                            'content': content,
                                            'rating': rating,
                                            'review_time': review_time,
                                            'source': 'taobao_crawler',
                                            'user_name': item.get('user', {}).get('nick') or item.get('userName', ''),
                                        }
                                        if self._is_valid_comment(content, product_name):
                                            comments.append(comment)

                                if comments:
                                    print(f"  [完整评论页] 成功提取 {len(comments)} 条有效评论")
                                    return comments
                    except Exception as e:
                        print(f"  [完整评论页] 解析失败: {e}")
                        continue

            content_pattern = r'"content"\s*:\s*"([^"]{10,500})"[^}]*"userName"'
            content_matches = re.findall(content_pattern, page_source)

            if content_matches:
                print(f"  [通用匹配] 找到 {len(content_matches)} 条候选评论")
                for content in content_matches:
                    content = content.replace('\\n', '\n').replace('\\t', '\t').replace('\\"', '"')

                    if self._is_valid_comment(content, product_name):
                        comments.append({
                            'product_id': item_id,
                            'product_name': product_name,
                            'content': content,
                            'rating': None,
                            'review_time': None,
                            'source': 'taobao_crawler',
                        })

                if comments:
                    print(f"  [通用匹配] 成功提取 {len(comments)} 条有效评论")
                    return comments

            return comments

        except Exception as e:
            print(f"  [JSON提取] 发生错误: {e}")
            import traceback
            traceback.print_exc()
            return comments

    def _extract_json_object(self, text, start_index):
        """从指定位置提取平衡的 JSON 对象文本"""
        try:
            while start_index < len(text) and text[start_index].isspace():
                start_index += 1

            if start_index >= len(text) or text[start_index] != '{':
                return None

            depth = 0
            in_string = False
            escape = False

            for index in range(start_index, len(text)):
                character = text[index]

                if in_string:
                    if escape:
                        escape = False
                    elif character == '\\':
                        escape = True
                    elif character == '"':
                        in_string = False
                else:
                    if character == '"':
                        in_string = True
                    elif character == '{':
                        depth += 1
                    elif character == '}':
                        depth -= 1
                        if depth == 0:
                            return text[start_index:index + 1]

            return None
        except Exception:
            return None

    def _extract_tmall_rate_detail_jsonp(self, page_source):
        """从天猫评价页的 JSONP 响应中提取 rateDetail"""
        try:
            for match in re.finditer(r'jsonp\w*\s*\(', page_source):
                payload = self._extract_json_object(page_source, match.end())
                if not payload:
                    continue

                try:
                    data = json.loads(payload)
                except Exception:
                    continue

                rate_detail = data.get('rateDetail')
                if isinstance(rate_detail, dict):
                    return rate_detail

            return None
        except Exception:
            return None

    def _extract_tmall_rate_list_comments(self, rate_detail, product_name, item_id):
        """把天猫评价页的 rateList 转成通用评论结构"""
        comments = []

        try:
            rate_list = rate_detail.get('rateList') or []
            if not isinstance(rate_list, list):
                return comments

            for item in rate_list:
                if not isinstance(item, dict):
                    continue

                content = (item.get('rateContent') or item.get('content') or '').strip()
                if not content:
                    continue

                review_time = None
                for time_field in ['rateDate', 'gmtCreateTime', 'tradeEndTime', 'createTime', 'dateTime', 'time', 'date']:
                    time_value = item.get(time_field)
                    if time_value:
                        if isinstance(time_value, dict) and 'time' in time_value:
                            time_value = time_value.get('time')
                        review_time = self._parse_time(str(time_value))
                        if review_time:
                            break

                rating = None
                for rating_field in ['score', 'dsr', 'displayRateSum', 'rate', 'star']:
                    rating_value = item.get(rating_field)
                    if rating_value not in (None, ''):
                        try:
                            rating = int(float(rating_value))
                            break
                        except Exception:
                            continue

                comment = {
                    'product_id': item_id,
                    'product_name': product_name,
                    'content': content,
                    'rating': rating,
                    'review_time': review_time,
                    'source': 'taobao_crawler',
                    'user_name': item.get('displayUserNick') or item.get('userName') or '',
                    'sku_info': item.get('auctionSku') or item.get('skuInfo') or '',
                    'feed_id': item.get('id') or item.get('feedId') or '',
                }

                if self._is_valid_comment(content, product_name):
                    comments.append(comment)

            return comments
        except Exception:
            return comments

    def _build_rate_page_candidates(self, item_id):
        """构造可直接请求的评价页候选 URL。"""
        candidates = []

        def add_candidate(url):
            if url and url not in candidates:
                candidates.append(url)

        current_url = self.driver.current_url if self.driver else ''
        current_url_lower = (current_url or '').lower()
        seller_id = getattr(self, '_current_seller_id', None)

        if not seller_id and self.driver and 'tmall.com' in current_url_lower:
            seller_id = self._extract_tmall_seller_id()

        if 'rate.tmall.com' in current_url_lower or 'rate.taobao.com' in current_url_lower:
            add_candidate(current_url)

        if 'tmall.com' in current_url_lower or seller_id:
            if seller_id:
                add_candidate(
                    f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}&sellerId={seller_id}&order=3&currentPage=1'
                )
                add_candidate(
                    f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}&sellerId={seller_id}&order=3'
                )

            add_candidate(f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}&order=3&currentPage=1')
            add_candidate(f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}&order=3')
            add_candidate(f'https://rate.tmall.com/list_detail_rate.htm?itemId={item_id}')

        add_candidate(f'https://rate.taobao.com/detailCommon.htm?auctionNumId={item_id}')
        add_candidate(f'https://rate.taobao.com/user-rate-.htm?auctionNumId={item_id}')

        return candidates

    def _build_cookie_header(self):
        """把 Selenium cookies 拼成 HTTP Cookie 头。"""
        cookies = []

        if self.driver:
            try:
                cookies = self.driver.get_cookies()
            except Exception:
                cookies = []

        if not cookies and self._saved_cookies:
            cookies = self._saved_cookies

        cookie_parts = []
        for cookie in cookies:
            name = cookie.get('name')
            value = cookie.get('value')
            if name and value is not None:
                cookie_parts.append(f'{name}={value}')

        return '; '.join(cookie_parts)

    def _fetch_url_text(self, url, referer=None, timeout=5, prefer_requests=False):
        """使用浏览器 cookies 直接请求页面内容。"""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache',
            'Accept-Encoding': 'identity',
        }

        cookie_header = self._build_cookie_header()
        if cookie_header:
            headers['Cookie'] = cookie_header

        if referer:
            headers['Referer'] = referer

        def fetch_with_requests():
            import requests

            try:
                from requests.packages.urllib3.exceptions import InsecureRequestWarning
                requests.packages.urllib3.disable_warnings(InsecureRequestWarning)
            except Exception:
                pass

            session = requests.Session()
            session.trust_env = False
            session.proxies.update({'http': None, 'https': None})
            response = session.get(url, headers=headers, timeout=timeout, verify=False)
            response.raise_for_status()
            response.encoding = response.apparent_encoding or response.encoding or 'utf-8'
            return response.text

        def fetch_with_urllib():
            from urllib.request import Request, urlopen
            import gzip

            request = Request(url, headers=headers)
            with urlopen(request, timeout=timeout) as response:
                raw_body = response.read()
                content_encoding = (response.headers.get('Content-Encoding') or '').lower()
                if 'gzip' in content_encoding:
                    try:
                        raw_body = gzip.decompress(raw_body)
                    except Exception:
                        pass

                encoding = response.headers.get_content_charset() or 'utf-8'
                try:
                    return raw_body.decode(encoding, errors='replace')
                except Exception:
                    return raw_body.decode('utf-8', errors='replace')

        try:
            if prefer_requests:
                try:
                    return fetch_with_requests()
                except Exception as request_err:
                    print(f"  [直连评价接口] requests 请求失败，回退 urllib: {request_err}")
                    return fetch_with_urllib()

            try:
                return fetch_with_urllib()
            except Exception as urllib_err:
                print(f"  [直连评价接口] urllib 请求失败，回退 requests: {urllib_err}")
                return fetch_with_requests()
        except Exception as e:
            print(f"  [直连评价接口] 请求失败: {e}")
            return None

    def _extract_comments_from_rate_api(self, product_name, item_id, referer=None, max_comments=100):
        """直接请求评价页并分页复用现有解析逻辑。"""
        try:
            print("  [直连评价接口] 尝试直接请求评价页...")
            referer = referer or (self.driver.current_url if self.driver else None)

            def build_comment_signature(comment):
                review_time = comment.get('review_time')
                if hasattr(review_time, 'isoformat'):
                    review_time_key = review_time.isoformat()
                elif review_time:
                    review_time_key = str(review_time)
                else:
                    review_time_key = ''

                return (
                    (comment.get('content') or '').strip(),
                    review_time_key,
                    str(comment.get('rating') or ''),
                    (comment.get('user_name') or '').strip(),
                )

            def build_page_url(base_url, page_number):
                from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

                parsed = urlsplit(base_url)
                query_pairs = dict(parse_qsl(parsed.query, keep_blank_values=True))
                query_pairs['currentPage'] = str(page_number)
                return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query_pairs, doseq=True), parsed.fragment))

            comments = []
            seen_signatures = set()
            max_pages = 8

            def merge_comments(new_comments):
                new_added = 0
                for comment in new_comments:
                    signature = build_comment_signature(comment)
                    if signature in seen_signatures:
                        continue
                    seen_signatures.add(signature)
                    comments.append(comment)
                    new_added += 1
                return new_added

            for rate_url in self._build_rate_page_candidates(item_id):
                rate_url_lower = rate_url.lower()
                is_tmall_rate = 'rate.tmall.com' in rate_url_lower

                if is_tmall_rate:
                    print("  [直连评价接口] 检测到天猫评价页，开始分页抓取...")
                    for page_number in range(1, max_pages + 1):
                        if len(comments) >= max_comments:
                            break

                        page_url = build_page_url(rate_url, page_number)
                        print(f"  [直连评价接口] 请求第 {page_number} 页: {page_url}")
                        page_source = self._fetch_url_text(
                            page_url,
                            referer=referer,
                            timeout=4,
                            prefer_requests=(page_number > 1)
                        )
                        if not page_source:
                            if page_number == 1:
                                break
                            print(f"  [直连评价接口] 第 {page_number} 页请求失败，停止分页")
                            break

                        page_comments = self._extract_comments_from_json(product_name, item_id, page_source=page_source)
                        if not page_comments:
                            preview = (page_source or '')[:200].replace('\n', ' ').replace('\r', ' ')
                            print(f"  [直连评价接口] 第 {page_number} 页响应预览: {preview}")
                            if page_number == 1:
                                break
                            print(f"  [直连评价接口] 第 {page_number} 页未提取到评论，停止分页")
                            break

                        new_added = merge_comments(page_comments)
                        if new_added:
                            print(f"  [直连评价接口] 第 {page_number} 页新增 {new_added} 条，累计 {len(comments)} 条")
                        else:
                            print(f"  [直连评价接口] 第 {page_number} 页没有新增评论，停止分页")
                            break

                        if len(page_comments) < 20:
                            break

                    if comments:
                        print(f"  [直连评价接口] 成功提取 {len(comments)} 条评论")
                        return comments[:max_comments]

                else:
                    print(f"  [直连评价接口] 请求: {rate_url}")
                    page_source = self._fetch_url_text(rate_url, referer=referer, timeout=4, prefer_requests=False)
                    if not page_source:
                        continue

                    page_comments = self._extract_comments_from_json(product_name, item_id, page_source=page_source)
                    if page_comments:
                        new_added = merge_comments(page_comments)
                        if new_added:
                            print(f"  [直连评价接口] 成功提取 {len(comments)} 条评论")
                            return comments[:max_comments]

            return comments[:max_comments]
        except Exception as e:
            print(f"  [直连评价接口] 解析失败: {e}")
            return []
    
    def _fix_json_string(self, json_str):
        """
        修复从HTML中提取的JSON字符串，处理常见的格式问题
        """
        # 处理未闭合的JSON（当后面还有其他内容时）
        # 计算大括号的平衡
        open_braces = json_str.count('{')
        close_braces = json_str.count('}')
        
        if open_braces > close_braces:
            # 需要添加闭合括号
            json_str += '}' * (open_braces - close_braces)
        
        # 处理逗号结尾的问题
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*\]', ']', json_str)
        
        return json_str
    
    def _check_for_blocking_dialog(self):
        """
        检查是否有登录框、验证码等阻断弹窗
        返回True表示有阻断弹窗，False表示没有
        """
        try:
            # 检查常见的登录/验证弹窗
            blocking_selectors = [
                # 登录框
                '.login-dialog', '.login-box', '[class*="login"]', '[class*="Login"]',
                # 验证码
                '.captcha', '[class*="captcha"]', '[class*="Captcha"]',
                # 滑块验证
                '.nc-mask', '[class*="slide"]', '[class*="verify"]', '[class*="Verify"]',
                # 淘宝特定
                '.tmall-login', '.taobao-login', '.tb-login',
                # 二维码登录
                '.qrcode-login', '[class*="qrcode"]', '[class*="QRCode"]',
            ]
            
            for selector in blocking_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for el in elements:
                        if el.is_displayed():
                            text = el.text.strip() if el.text else ""
                            # 检查是否包含登录/验证相关文字
                            if any(keyword in text for keyword in ['登录', '验证', '验证码', '扫码', '密码', '账号']):
                                print(f"  [检测到阻断弹窗] {selector}: {text[:50]}")
                                return True
                except:
                    continue
            
            # 检查页面源码中是否有登录提示
            page_source = self.driver.page_source
            login_keywords = ['请先登录', '需要登录', '登录后查看', '登录查看']
            for keyword in login_keywords:
                if keyword in page_source:
                    print(f"  [检测到登录提示] 页面包含: {keyword}")
                    return True
            
            return False
        except Exception as e:
            print(f"  检查阻断弹窗时出错: {e}")
            return False
    
    def _debug_save_page(self, item_id):
        """保存页面截图和HTML用于调试"""
        if not self.debug_mode:
            return
        try:
            import os
            debug_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'debug')
            if not os.path.exists(debug_dir):
                os.makedirs(debug_dir)
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            # 保存截图
            screenshot_path = os.path.join(debug_dir, f'screenshot_{item_id}_{timestamp}.png')
            self.driver.save_screenshot(screenshot_path)
            print(f"  [调试] 截图已保存: {screenshot_path}")
            
            # 保存HTML
            html_path = os.path.join(debug_dir, f'page_{item_id}_{timestamp}.html')
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(self.driver.page_source)
            print(f"  [调试] HTML已保存: {html_path}")
            
        except Exception as e:
            print(f"  [调试] 保存调试文件失败: {e}")
    
    def _extract_comments_precise(self, product_name, item_id):
        """精确评论提取方法 - 使用特定的评论选择器"""
        comments = []
        
        
        # 淘宝/天猫/京东评论的精确选择器（按优先级排序）
        precise_selectors = [
            # 淘宝2025新版评论结构（根据实际HTML分析）
            {
                'container': '.Comment--H5QmJwe9, [class*="Comment--"]',
                'content': '.content--uonoOhaz, [class*="content--"]',
                'time': '.meta--PLijz6qf, [class*="meta--"], [class*="time--"], [class*="date--"]',
                'name': '淘宝2025精确版'
            },
            # 淘宝2025新版 - 评论列表容器
            {
                'container': '.Comments--eCO6Uz4o .Comment--H5QmJwe9',
                'content': '.content--uonoOhaz',
                'time': '.meta--PLijz6qf, [class*="meta--"], [class*="time--"], [class*="date--"]',
                'name': '淘宝2025列表版'
            },
            # 淘宝2025新版 - 通用选择器
            {
                'container': '[class*="Comments--"] > [class*="Comment--"]',
                'content': '[class*="content--"]',
                'time': '[class*="meta--"], [class*="time--"], [class*="date--"], span[class*="time"], div[class*="date"]',
                'name': '淘宝2025通用版'
            },
            # 淘宝2025新版 - 通过data-tabindex="0"（用户评价标签页）
            {
                'container': '[data-tabindex="0"] [class*="Comment--"]',
                'content': '[class*="content--"]',
                'time': '[class*="meta--"], [class*="time--"], [class*="date--"]',
                'name': '淘宝2025标签页'
            },
            # 淘宝2025新版 - 时间专用选择器
            {
                'container': '[class*="Comment--"]',
                'content': '[class*="content--"]',
                'time': '[class*="Time"], [class*="time"], .comment-time, .review-time, .rate-date',
                'name': '淘宝2025时间专用版'
            },
            # 京东评论结构 - 最常见
            {
                'container': '.comment-item',
                'content': '.comment-con, .comment-content, p',
                'time': '.order-info, .comment-date',
                'name': '京东评论'
            },
            # 京东评论新版
            {
                'container': '.comments-item',
                'content': '.comment-content, .comment-text, p',
                'time': '.comment-date, .time',
                'name': '京东新版'
            },
            # 京东2024/2025新版 - 买家评价区域
            {
                'container': '.comment-list .item, .comment-wrap .item',
                'content': '.comment-con, .comment-content, .content, p',
                'time': '.comment-time, .time, .date',
                'name': '京东2024列表'
            },
            # 京东新版 - 通过data属性
            {
                'container': '[data-tab="detail"] .comment-item, [data-anchor="comment"] .item',
                'content': '.comment-con, .comment-content',
                'time': '.order-info',
                'name': '京东data属性版'
            },
            # 京东 - 大家评区域
            {
                'container': '.J-comment-list .comment-item, .comment-info',
                'content': '.comment-content, .comment-con, .content',
                'time': '.comment-time',
                'name': '京东大家评'
            },
            # 天猫评论结构 - 最常见
            {
                'container': '.tm-rate-item',
                'content': '.tm-rate-content, .tm-rate-text, .tm-rate-bd',
                'time': '.tm-rate-date',
                'name': '天猫评论'
            },
            # 淘宝旧版评论
            {
                'container': '.rate-grid-column, .rate-grid tr',
                'content': '.rate-grid-bd, .tb-rate-content',
                'time': '.rate-grid-date',
                'name': '淘宝旧版'
            },
            # 淘宝新版评论结构（2024）
            {
                'container': 'div[class*="CommentItem"], div[class*="comment-item"]',
                'content': 'div[class*="CommentContent"], div[class*="comment-content"], div[class*="content"]',
                'time': 'span[class*="time"], span[class*="date"]',
                'name': '淘宝2024新版'
            },
        ]
        
        for sel in precise_selectors:
            try:
                containers = self.driver.find_elements(By.CSS_SELECTOR, sel['container'])
                if containers and len(containers) > 0:
                    print(f"  使用 {sel['name']} 选择器，找到 {len(containers)} 个容器")
                    
                    for container in containers:
                        try:
                            # 获取评论内容
                            content_elems = container.find_elements(By.CSS_SELECTOR, sel['content'])
                            
                            for content_elem in content_elems:
                                content = content_elem.text.strip()
                                
                                # 过滤无效内容
                                if self._is_valid_comment(content, product_name):
                                    # 获取时间 - 增强版
                                    comment_time = None
                                    time_text = None
                                    
                                    # 方法1: 通过时间选择器获取
                                    try:
                                        time_elem = container.find_element(By.CSS_SELECTOR, sel['time'])
                                        time_text = time_elem.text.strip()
                                        if time_text:
                                            comment_time = self._parse_time(time_text)
                                    except:
                                        pass
                                    
                                    # 方法2: 如果时间选择器没找到，从整个容器文本中提取日期
                                    if not comment_time:
                                        try:
                                            container_text = container.text
                                            # 尝试匹配常见的日期格式
                                            date_patterns = [
                                                r'(\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}:\d{2})?)',  # 2024-01-15 或 2024-01-15 12:30:45
                                                r'(\d{4}\.\d{2}\.\d{2})',  # 2024.01.15
                                                r'(\d{4}/\d{2}/\d{2})',  # 2024/01/15
                                                r'(\d{4}年\d{2}月\d{2}日)',  # 2024年01月15日
                                                r'((?:\d{2}月)?\d{2}日)',  # 01月15日 或 15日
                                                r'(\d+\s*天前)',  # X天前
                                                r'(\d+\s*小时前)',  # X小时前
                                                r'(\d+\s*分钟前)',  # X分钟前
                                                r'(昨天)',  # 昨天
                                                r'(刚刚)',  # 刚刚
                                            ]
                                            for pattern in date_patterns:
                                                match = re.search(pattern, container_text)
                                                if match:
                                                    time_text = match.group(1)
                                                    comment_time = self._parse_time(time_text)
                                                    if comment_time:
                                                        break
                                        except:
                                            pass
                                    
                                    # 避免重复
                                    if not any(c['content'] == content for c in comments):
                                        comments.append({
                                            'product_id': item_id,
                                            'product_name': product_name,
                                            'content': content,
                                            'rating': self._extract_rating(container),
                                            'review_time': comment_time,
                                            'source': 'taobao_crawler'
                                        })
                        except NoSuchElementException:
                            continue
                    
                    if comments:
                        print(f"  成功提取 {len(comments)} 条有效评论")
                        return comments
                        
            except Exception as e:
                print(f"  {sel['name']} 选择器出错: {e}")
                continue
        
        return comments
    
    def _debug_print_page_elements(self):
        """打印页面中的关键元素，用于调试"""
        try:
            print("\n  [调试] 正在分析页面元素...")
            
            # 检测当前平台
            current_url = self.driver.current_url
            is_jd = 'jd.com' in current_url
            is_taobao = 'taobao.com' in current_url or 'tmall.com' in current_url
            
            if is_jd:
                print("  [调试] 检测到京东页面")
                # 京东特定的检测
                jd_selectors = [
                    ('京东评论项 .comment-item', '.comment-item'),
                    ('京东评论内容 .comment-con', '.comment-con'),
                    ('京东评论列表 .comment-list', '.comment-list'),
                    ('京东评论包装 .comment-wrap', '.comment-wrap'),
                    ('京东评论信息 .comment-info', '.comment-info'),
                    ('通用comment选择器', '[class*="comment-item"]'),
                ]
                
                found_jd = False
                for name, sel in jd_selectors:
                    try:
                        elems = self.driver.find_elements(By.CSS_SELECTOR, sel)
                        if elems:
                            found_jd = True
                            print(f"  [调试] 找到 {len(elems)} 个元素: {name}")
                            if elems[0].text:
                                text = elems[0].text.strip()[:80]
                                print(f"  [调试]   内容示例: {text}...")
                    except:
                        pass
                
                if not found_jd:
                    print("  [调试] 未找到京东评论元素")
                    
            elif is_taobao:
                print("  [调试] 检测到淘宝/天猫页面")
                # 检查淘宝2025新版标签
                tab_elements = self.driver.find_elements(By.CSS_SELECTOR, '.tabTitleItem--z4AoobEz, [class*="tabTitleItem--"]')
                if tab_elements:
                    print(f"  [调试] 找到 {len(tab_elements)} 个标签页:")
                    for i, tab in enumerate(tab_elements[:5]):
                        text = tab.text.strip() if tab.text else ""
                        is_active = "isActive--" in tab.get_attribute('class') or "isActive" in tab.get_attribute('class')
                        print(f"    标签 {i+1}: {text} {'[当前激活]' if is_active else ''}")
                
                # 检查淘宝2025新版评论
                tb2025_selectors = [
                    ('评论容器 .Comments--eCO6Uz4o', '.Comments--eCO6Uz4o'),
                    ('单条评论 .Comment--H5QmJwe9', '.Comment--H5QmJwe9'),
                    ('评论内容 .content--uonoOhaz', '.content--uonoOhaz'),
                    ('通用Comments选择器', '[class*="Comments--"]'),
                    ('通用Comment选择器', '[class*="Comment--"]'),
                ]
                
                found_comments = False
                for name, sel in tb2025_selectors:
                    try:
                        elems = self.driver.find_elements(By.CSS_SELECTOR, sel)
                        if elems:
                            found_comments = True
                            print(f"  [调试] 找到 {len(elems)} 个元素: {name}")
                            if elems[0].text:
                                text = elems[0].text.strip()[:80]
                                print(f"  [调试]   内容示例: {text}...")
                    except:
                        pass
                
                if not found_comments:
                    print("  [调试] 未找到淘宝2025新版评论元素")
            
            # 通用检查
            print(f"  [调试] 当前URL: {current_url}")
            print(f"  [调试] 页面标题: {self.driver.title}")
            
            # 检查是否有评价相关的文本内容
            try:
                page_source = self.driver.page_source
                if '买家评价' in page_source or '用户评价' in page_source:
                    print("  [调试] 页面包含评价相关文本")
            except:
                pass
            
        except Exception as e:
            print(f"  [调试] 打印页面元素出错: {e}")
    
    def _extract_comments_fallback(self, product_name, item_id):
        """备用评论提取方法"""
        comments = []
        
        try:
            # 使用JavaScript提取评论 - 适配淘宝2025新版和京东
            is_jd = 'jd.com' in self.driver.current_url
            
            if is_jd:
                # 京东专用的提取脚本
                script = """
                (function() {
                    var results = [];
                    
                    // 严格排除的关键词
                    var strictExclude = [
                        '登录', '注册', '购物车', '收藏夹', '我的订单',
                        '立即购买', '加入购物车', '确认收货',
                        '京东', 'JD', '京东商城',
                        '企业会员', '一键找同款'
                    ];
                    
                    // 方法1: 通过常见的京东评论class查找
                    var jdSelectors = [
                        '.comment-item',
                        '.comment-con',
                        '.comment-content',
                        '.comments-item',
                        '.J-comment-item',
                        '.comment-wrap .item',
                        '.comment-list .item',
                        '.comment-info .content',
                        '[class*="comment-item"]',
                        '[class*="CommentItem"]'
                    ];
                    
                    jdSelectors.forEach(function(selector) {
                        var elems = document.querySelectorAll(selector);
                        elems.forEach(function(el) {
                            var text = (el.innerText || '').trim();
                            if (text.length >= 10 && text.length <= 500) {
                                // 过滤掉包含排除词的
                                var hasExclude = strictExclude.some(function(kw) {
                                    return text.indexOf(kw) !== -1;
                                });
                                if (!hasExclude) {
                                    results.push({text: text, source: 'jd-selector:' + selector});
                                }
                            }
                        });
                    });
                    
                    // 方法2: 京东新版 - 通过"买家评价"区域查找
                    var commentSection = document.querySelector('[data-anchor="comment"], #comment, .comment-wrap, .J-comment-wrap');
                    if (commentSection) {
                        var allItems = commentSection.querySelectorAll('.item, .comment-item, [class*="comment"]');
                        allItems.forEach(function(item) {
                            var text = item.innerText || '';
                            if (text.length > 20 && text.length < 400) {
                                var hasExclude = strictExclude.some(function(kw) {
                                    return text.indexOf(kw) !== -1;
                                });
                                if (!hasExclude) {
                                    results.push({text: text.trim(), source: 'jd-section'});
                                }
                            }
                        });
                    }
                    
                    // 方法3: 通过关键词查找京东评论
                    var jdKeywords = ['音质清晰', '佩戴舒适', '性价比高', '做工精致', '值得入手', 
                                      '低音', '高音', '音质', '耳机', '听歌', '游戏'];
                    var allDivs = document.querySelectorAll('div, p, span');
                    var seenTexts = {};
                    allDivs.forEach(function(div) {
                        var text = div.innerText || '';
                        if (text.length > 30 && text.length < 300 && !seenTexts[text]) {
                            var hasKeyword = jdKeywords.some(function(kw) {
                                return text.indexOf(kw) !== -1;
                            });
                            if (hasKeyword) {
                                var hasExclude = strictExclude.some(function(kw) {
                                    return text.indexOf(kw) !== -1;
                                });
                                if (!hasExclude) {
                                    seenTexts[text] = true;
                                    results.push({text: text.trim(), source: 'jd-keyword'});
                                }
                            }
                        }
                    });
                    
                    // 方法4: 通过class包含"comment"的元素查找
                    var commentElems = document.querySelectorAll('[class*="comment"], [class*="Comment"]');
                    commentElems.forEach(function(el) {
                        var text = el.innerText || '';
                        // 京东评论通常包含用户名和星星评分
                        if (text.length > 20 && text.length < 300 && 
                            (text.includes('★') || text.includes('星') || /^[^\\n]{2,20}\\n/.test(text))) {
                            var hasExclude = strictExclude.some(function(kw) {
                                return text.indexOf(kw) !== -1;
                            });
                            if (!hasExclude) {
                                results.push({text: text.trim(), source: 'jd-comment-class'});
                            }
                        }
                    });
                    
                    // 过滤和去重
                    var seen = {};
                    var filteredResults = [];
                    results.forEach(function(item) {
                        var text = item.text;
                        
                        // 检查是否包含严格排除关键词
                        var hasExclude = strictExclude.some(function(kw) {
                            return text.indexOf(kw) !== -1;
                        });
                        if (hasExclude) return;
                        
                        // 排除导航文字
                        if (text.split('/').length > 3) return;
                        if (text.split('|').length > 3) return;
                        if (text.split('\\n').length > 10) return; // 排除过长的多行文本
                        
                        // 排除过短的
                        if (text.length < 10) return;
                        
                        // 去重
                        if (!seen[text]) {
                            seen[text] = true;
                            filteredResults.push(text);
                        }
                    });
                    
                    return filteredResults.slice(0, 50);
                })();
                """
            else:
                # 淘宝专用的提取脚本（原有代码）
                script = """
                (function() {
                    var results = [];
                    
                    // 严格排除的关键词（导航、按钮等）
                    var strictExclude = [
                        '登录', '注册', '购物车', '收藏夹', '我的淘宝', '卖家中心',
                        '我的京东', '我的订单', '客户服务',
                        '宝贝详情', '专柜服务', '猜你喜欢',
                        '立即购买', '加入购物车', '确认收货',
                        '淘宝网', '支付宝', '京东', 'JD', '天猫', '淘宝',
                        '阿里巴巴集团', '增值电信业务经营许可证'
                    ];
                    
                    // 方法1: 通过data-tabindex="0"查找（淘宝2025新版用户评价标签页）
                    var tab0 = document.querySelector('[data-tabindex="0"]');
                    if (tab0) {
                        // 获取所有直接的子div，这些通常是评论项
                        var children = tab0.querySelectorAll(':scope > div > div, :scope .Comment--H5QmJwe9, :scope [class*="Comment--"]');
                        children.forEach(function(child) {
                            var text = (child.innerText || '').trim();
                            // 评论通常包含日期和已购信息
                            if (text.length > 20 && (text.includes('已购：') || text.includes('20'))) {
                                // 提取评论内容（通常在最后）
                                var lines = text.split('\\n').filter(function(l) { return l.trim(); });
                                if (lines.length >= 2) {
                                    // 最后几行通常是评论内容
                                    var commentText = lines.slice(-2).join(' ');
                                    if (commentText.length > 5 && commentText.length < 300) {
                                        results.push({text: commentText, source: 'tab0'});
                                    }
                                }
                            }
                        });
                    }
                    
                    // 方法2: 通过关键词直接搜索包含评论的元素
                    var commentKeywords = ['手感和质量', '味道有点大', '还行', '挺好的', '不错', '满意'];
                    var allDivs = document.querySelectorAll('div[class*="content"], div[class*="text"], div[class*="Comment"], span[class*="content"], span[class*="text"]');
                    allDivs.forEach(function(div) {
                        var text = (div.innerText || '').trim();
                        if (text.length >= 5 && text.length <= 300) {
                            var hasKeyword = commentKeywords.some(function(kw) {
                                return text.indexOf(kw) !== -1;
                            });
                            if (hasKeyword) {
                                results.push({text: text, source: 'keyword'});
                            }
                        }
                    });
                    
                    // 方法3: 查找包含用户名和日期的父元素
                    var userElems = document.querySelectorAll('*');
                    for (var i = 0; i < userElems.length; i++) {
                        var el = userElems[i];
                        var text = (el.innerText || '').trim();
                        // 如果元素包含日期格式和已购信息，可能是评论
                        if (text.includes('已购：') && text.includes('20') && text.length > 30) {
                            var lines = text.split('\\n').filter(function(l) { return l.trim(); });
                            // 找评论内容（通常是纯文本行，不包含特殊标记）
                            for (var j = 0; j < lines.length; j++) {
                                var line = lines[j].trim();
                                if (line.length > 10 && line.length < 200 && 
                                    !line.includes('已购：') && !line.includes('20') &&
                                    !line.includes('淘宝') && !line.includes('天猫')) {
                                    results.push({text: line, source: 'pattern'});
                                }
                            }
                        }
                    }
                    
                    // 方法4: 查找所有段落文字
                    var paragraphs = document.querySelectorAll('p, div > span');
                    paragraphs.forEach(function(p) {
                        var text = (p.innerText || '').trim();
                        // 中文评论特征：主要是中文字符，长度适中
                        var chineseChars = (text.match(/[\\u4e00-\\u9fa5]/g) || []).length;
                        if (chineseChars > 10 && text.length >= 10 && text.length <= 200) {
                            var hasExclude = strictExclude.some(function(kw) {
                                return text.indexOf(kw) !== -1;
                            });
                            if (!hasExclude) {
                                results.push({text: text, source: 'paragraph'});
                            }
                        }
                    });
                    
                    // 过滤和去重
                    var seen = {};
                    var filteredResults = [];
                    results.forEach(function(item) {
                        var text = item.text;
                        
                        // 检查是否包含严格排除关键词
                        var hasExclude = strictExclude.some(function(kw) {
                            return text.indexOf(kw) !== -1;
                        });
                        if (hasExclude) return;
                        
                        // 排除导航文字
                        if (text.split('/').length > 3) return;
                        if (text.split('|').length > 3) return;
                        
                        // 排除过短的
                        if (text.length < 5) return;
                        
                        // 去重
                        if (!seen[text]) {
                            seen[text] = true;
                            filteredResults.push(text);
                        }
                    });
                    
                    return filteredResults.slice(0, 50);
                })();
                """
            
            results = self.driver.execute_script(script)
            
            if results:
                print(f"  备用方法提取到 {len(results)} 条候选内容")
                for text in results:
                    # 使用宽松的验证
                    if self._is_valid_comment(text, product_name):
                        # 避免重复
                        if not any(c['content'] == text for c in comments):
                            comments.append({
                                'product_id': item_id,
                                'product_name': product_name,
                                'content': text,
                                'rating': None,
                                'review_time': None,
                                'source': 'taobao_crawler'
                            })
                print(f"  备用方法验证后剩余 {len(comments)} 条有效评论")
                        
        except Exception as e:
            print(f"  备用提取方法出错: {e}")
            import traceback
            traceback.print_exc()
        
        return comments
    
    def _is_valid_comment(self, text, product_name):
        """检查文本是否是有效的评论内容"""
        if not text:
            return False
        
        # 长度检查 - 放宽到5-500字
        if len(text) < 5 or len(text) > 500:
            return False
        
        # 排除商品名称（但允许部分匹配）
        if product_name and len(product_name) > 10:
            # 如果商品名称很长，只检查前10个字符
            if product_name[:10] in text:
                return False
        
        # 排除导航和按钮文字（严格排除）
        strict_exclude = [
            '登录', '注册', '购物车', '收藏夹', '我的淘宝', '卖家中心',
            '宝贝详情', '专柜服务', '猜你喜欢',
            '立即购买', '加入购物车', '确认收货',
            '淘宝网', '支付宝', '投诉', '举报',
            '阿里巴巴集团', '增值电信业务经营许可证', '版权所有',
            '规则协议', '新手上路', '付款方式', '淘宝特色'
        ]
        
        for kw in strict_exclude:
            if kw in text:
                return False
        
        # 检查是否主要是中文（至少30%是中文）
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        if chinese_chars < len(text) * 0.3:
            return False
        
        # 如果文本很短（5-15字），需要包含明显的评论特征词
        if len(text) <= 15:
            short_keywords = ['好', '赞', '快', '值', '棒', '不错', '喜欢', '满意', '好评', '行', '可以', '还行']
            if not any(kw in text for kw in short_keywords):
                # 但如果是纯中文短句，也接受
                if chinese_chars >= len(text) * 0.8:
                    return True
                return False
        
        # 中长评论：检查是否包含评论特征词
        comment_keywords = [
            # 基础评价
            '好', '赞', '快', '值', '棒', '行', 'OK', 'ok', '可以',
            # 产品相关
            '质量', '发货', '物流', '快递', '包装', '服务', '态度', '店',
            '大小', '颜色', '材质', '做工', '款式', '效果', '样子', '尺寸',
            '手感', '防滑', '贴合', '贴', '使用', '体验',
            # 情感表达
            '满意', '不错', '很好', '好看', '喜欢', '值得', '推荐', '惊喜',
            '收到', '宝贝', '下次', '回购', '购买', '买了', '给了', '选的',
            '挺', '比较', '非常', '特别', '真的', '超级', '相当', '太',
            '第一', '第二次', '老客户', '回头客', '多次',
            # 常用表达
            '还是', '就是', '有点', '一点', '没有', '觉得',
            '适合', '正好', '刚好', '原来', '之前', '以后',
            # 负面评价也算评论
            '差', '不好', '失望', '问题', '瑕疵', '损坏', '坏', '慢', '贵'
        ]
        
        has_keyword = any(kw in text for kw in comment_keywords)
        
        # 如果没有关键词，但长度合适且是中文，也可以接受
        if not has_keyword:
            if len(text) >= 8 and len(text) <= 200:
                # 检查是否主要是中文
                if chinese_chars >= len(text) * 0.6:
                    # 排除看起来像导航的文字
                    if text.count('/') <= 1 and text.count('|') <= 1:
                        return True
            return False
        
        # 排除纯导航文字（通常有多个斜杠分隔）
        if text.count('/') > 2 or text.count('|') > 2:
            return False
        
        return True
    

    
    def _extract_time(self, container):
        """提取评论时间"""
        try:
            time_selectors = [
                '.meta--PLijz6qf, [class*="meta--"], [class*="time--"], [class*="date--"]',
                '.comment-time, .review-time, .order-info, .comment-date, .tm-rate-date',
                '.rate-grid-date', '.tm-rate-date', 'time', '.date'
            ]
            for sel in time_selectors:
                try:
                    elem = container.find_element(By.CSS_SELECTOR, sel)
                    time_text = elem.text.strip()
                    if time_text:
                        # 解析时间格式
                        return self._parse_time(time_text)
                except NoSuchElementException:
                    continue
        except:
            pass
        return None
    
    def _extract_rating(self, container):
        """提取评分"""
        try:
            # 查找星星元素
            stars = container.find_elements(By.CSS_SELECTOR, '.rate-grid-star-on, .tm-rate-star, [class*="star"]')
            if stars:
                return len(stars)
        except:
            pass
        return None
    
    def _parse_time(self, time_text):
        """解析时间文本 - 增强版，支持更多格式"""
        if not time_text:
            return None
        
        # 清理文本
        time_text = time_text.strip()
        
        try:
            # 1. 尝试解析 "2024-01-15 12:30:45" 或 "2024-01-15" 格式
            if re.match(r'\d{4}-\d{2}-\d{2}', time_text):
                try:
                    # 尝试解析带时间的格式
                    if ' ' in time_text or 'T' in time_text:
                        # 处理 ISO 格式 (2024-01-15T12:30:45)
                        time_str = time_text.replace('T', ' ').split('.')[0]  # 移除毫秒部分
                        if len(time_str) >= 19:
                            return datetime.strptime(time_str[:19], '%Y-%m-%d %H:%M:%S')
                    return datetime.strptime(time_text[:10], '%Y-%m-%d')
                except:
                    pass
            
            # 2. 尝试解析 "2024.01.15" 格式（点分隔）
            match = re.match(r'(\d{4})\.(\d{2})\.(\d{2})', time_text)
            if match:
                year, month, day = match.groups()
                return datetime(int(year), int(month), int(day))
            
            # 3. 尝试解析 "2024/01/15" 格式（斜杠分隔）
            match = re.match(r'(\d{4})/(\d{2})/(\d{2})', time_text)
            if match:
                year, month, day = match.groups()
                return datetime(int(year), int(month), int(day))
            
            # 4. 尝试解析 "2024年01月15日" 格式（完整中文日期）
            match = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', time_text)
            if match:
                year, month, day = match.groups()
                return datetime(int(year), int(month), int(day))
            
            # 5. 尝试解析 "01月15日" 格式（今年日期）
            match = re.match(r'(\d{1,2})月(\d{1,2})日', time_text)
            if match:
                month, day = match.groups()
                year = datetime.now().year
                return datetime(year, int(month), int(day))
            
            # 6. 尝试解析 "昨天 12:30" 格式
            if '昨天' in time_text:
                yesterday = datetime.now() - timedelta(days=1)
                # 尝试提取时间部分
                time_match = re.search(r'(\d{1,2}):(\d{2})', time_text)
                if time_match:
                    hour, minute = time_match.groups()
                    return yesterday.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
                return yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
            
            # 7. 尝试解析 "X天前" 格式
            match = re.match(r'(\d+)\s*天前', time_text)
            if match:
                days = int(match.group(1))
                return datetime.now() - timedelta(days=days)
            
            # 8. 尝试解析 "X小时前" 格式
            match = re.match(r'(\d+)\s*小时前', time_text)
            if match:
                hours = int(match.group(1))
                return datetime.now() - timedelta(hours=hours)
            
            # 9. 尝试解析 "X分钟前" 格式
            match = re.match(r'(\d+)\s*分钟前', time_text)
            if match:
                minutes = int(match.group(1))
                return datetime.now() - timedelta(minutes=minutes)
            
            # 10. 尝试解析 "刚刚" 格式
            if time_text == '刚刚':
                return datetime.now()
            
            # 11. 尝试解析时间戳（毫秒或秒）
            # 纯数字且长度在10-13位之间
            if re.match(r'^\d{10,13}$', time_text):
                timestamp = int(time_text)
                # 判断是毫秒还是秒（毫秒时间戳通常大于10位）
                if timestamp > 1000000000000:  # 毫秒时间戳
                    timestamp = timestamp / 1000
                return datetime.fromtimestamp(timestamp)
                
        except Exception as e:
            # 调试时打印错误
            # print(f"时间解析失败 '{time_text}': {e}")
            pass
        
        return None
    
    def _next_page(self):
        """翻到下一页"""
        try:
            print("  尝试翻到下一页...")

            current_url = self.driver.current_url
            if 'rate.tmall.com' in current_url or 'rate.taobao.com' in current_url:
                from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

                parsed = urlsplit(current_url)
                query_pairs = dict(parse_qsl(parsed.query, keep_blank_values=True))

                current_page = 1
                for key in ['currentPage', 'pageNo', 'page', 'currentPageNum']:
                    raw_value = query_pairs.get(key)
                    if raw_value:
                        try:
                            current_page = int(raw_value)
                            break
                        except Exception:
                            continue

                next_page = current_page + 1
                query_pairs['currentPage'] = str(next_page)
                query_pairs.pop('pageNo', None)
                query_pairs.pop('page', None)
                query_pairs.pop('currentPageNum', None)

                next_url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query_pairs, doseq=True), parsed.fragment))
                if next_url == current_url:
                    print("  评价页已经没有可切换的下一页")
                    return False

                print(f"  评价页直接跳转到第 {next_page} 页")
                try:
                    self.driver.get(next_url)
                except TimeoutException:
                    print("  评价页跳转加载超时，继续解析当前页面")
                time.sleep(0.03)
                return True
            
            # 先滚动评论容器，再滚动页面底部，确保翻页按钮可见
            scroll_targets = self._find_comment_scroll_targets()
            if scroll_targets:
                print(f"  发现 {len(scroll_targets)} 个可滚动评论容器，先滚动容器")
                for _ in range(3):
                    if not self._scroll_comment_targets(scroll_targets):
                        break

            # 仍然滚动到页面底部，兼容没有独立容器的页面
            self.driver.execute_script("""
                var height = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
                window.scrollTo(0, height);
                window.dispatchEvent(new Event('scroll'));
            """)
            
            # XPath 选择器 - 增强版
            xpath_selectors = [
                # 通用下一页
                "//a[contains(@class, 'next')]",
                "//a[contains(text(), '下一页')]",
                "//button[contains(@class, 'next')]",
                "//a[contains(text(), 'Next')]",
                "//li[contains(@class, 'next')]//a",
                # 淘宝/天猫评价页面
                "//a[contains(@class, 'pg-next')]",
                "//a[contains(@class, 'page-next')]",
                "//a[contains(@rel, 'next')]",
                "//li[contains(@class, 'pagination-next')]//a",
                "//a[contains(@class, 'pagination-next')]",
                "//span[contains(text(), '下一页')]/parent::a",
                "//span[contains(text(), '下一页')]/parent::button",
                "//a[contains(@title, '下一页')]",
                # 通过图标查找
                "//i[contains(@class, 'next')]/parent::a",
                "//i[contains(@class, 'right')]/parent::a",
            ]
            
            for selector in xpath_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        if element.is_displayed():
                            # 检查是否被禁用
                            class_attr = element.get_attribute('class') or ''
                            if 'disabled' in class_attr or 'disable' in class_attr:
                                continue
                            
                            print(f"  找到翻页按钮: {element.text[:20] if element.text else 'Next'}")
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                            time.sleep(0.01)
                            try:
                                element.click()
                                print("  ✓ 点击翻页按钮成功")
                                time.sleep(0.02)
                                return True
                            except Exception as click_err:
                                print(f"  普通点击失败，尝试JavaScript点击: {click_err}")
                                try:
                                    self.driver.execute_script("arguments[0].click();", element)
                                    print("  ✓ JavaScript点击翻页按钮成功")
                                    time.sleep(0.02)
                                    return True
                                except:
                                    continue
                except Exception:
                    continue
            
            # CSS 选择器 - 增强版
            css_selectors = [
                "a[class*='next']",
                "button[class*='next']",
                ".next-page",
                "[data-page='next']",
                "a.pg-next",
                "a.page-next",
                ".pagination-next",
                "a[rel='next']",
                ".page-next a",
                ".pagination .next",
            ]
            
            for selector in css_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        if element.is_displayed():
                            class_attr = element.get_attribute('class') or ''
                            if 'disabled' in class_attr or 'disable' in class_attr:
                                continue
                            
                            print(f"  找到翻页按钮(CSS): {element.text[:20] if element.text else 'Next'}")
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                            time.sleep(0.01)
                            try:
                                element.click()
                                print("  ✓ 点击翻页按钮成功")
                                time.sleep(0.02)
                                return True
                            except:
                                try:
                                    self.driver.execute_script("arguments[0].click();", element)
                                    print("  ✓ JavaScript点击翻页按钮成功")
                                    time.sleep(0.02)
                                    return True
                                except:
                                    continue
                except Exception:
                    continue
            
            # 尝试通过JavaScript查找并点击
            try:
                print("  尝试通过JavaScript查找翻页按钮...")
                result = self.driver.execute_script("""
                    // 方法1: 通过文本内容查找
                    var allElements = document.querySelectorAll('a, button, span');
                    for (var i = 0; i < allElements.length; i++) {
                        var el = allElements[i];
                        var text = el.textContent || el.innerText || '';
                        if (text.includes('下一页') || text.includes('>>') || text === '>') {
                            // 检查是否可见且未被禁用
                            var style = window.getComputedStyle(el);
                            if (style.display !== 'none' && style.visibility !== 'hidden') {
                                var parent = el.parentElement;
                                if (parent && (parent.className.includes('disabled') || parent.disabled)) {
                                    continue;
                                }
                                el.click();
                                return 'Clicked: ' + text;
                            }
                        }
                    }
                    
                    // 方法2: 在分页区域内查找
                    var paginations = document.querySelectorAll('.pagination, .page-nav, .page-navitor, [class*="pagination"], [class*="page-nav"]');
                    for (var i = 0; i < paginations.length; i++) {
                        var links = paginations[i].querySelectorAll('a');
                        for (var j = 0; j < links.length; j++) {
                            var link = links[j];
                            var text = link.textContent || '';
                            // 查找包含 > 或 下一页 的链接
                            if (text.includes('>') || text.includes('下一页') || link.className.includes('next')) {
                                if (!link.className.includes('disabled') && !link.disabled) {
                                    link.click();
                                    return 'Clicked pagination: ' + text;
                                }
                            }
                        }
                    }
                    
                    return null;
                """)
                if result:
                    print(f"  ✓ JavaScript翻页成功: {result}")
                    time.sleep(0.03)
                    return True
            except Exception as e:
                print(f"  JavaScript翻页失败: {e}")
            
            print("  未找到翻页按钮，继续通过滚动尝试加载更多评论")
            time.sleep(0.03)
            return True
            
        except Exception as e:
            print(f"翻页失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()
            self.driver = None
            print("浏览器已关闭")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def extract_item_id(url_or_id):
    """
    从URL或直接获取商品ID
    
    Args:
        url_or_id: 商品URL或商品ID
        
    Returns:
        tuple: (商品ID, 平台) 或 (None, None)
               平台: 'taobao', 'tmall', 'jd', 'unknown'
    """
    url_or_id = url_or_id.strip()
    
    # 如果是纯数字，优先认为是淘宝（因为淘宝ID也可能很长）
    # 让用户在调用时指定平台，或者尝试多个平台
    if url_or_id.isdigit():
        # 京东商品ID通常10-13位，淘宝/天猫通常10-16位
        # 由于无法准确判断，默认返回淘宝，让调用方尝试
        return (url_or_id, 'taobao')
    
    # 先进行URL解码，处理被编码的URL
    try:
        from urllib.parse import unquote
        decoded_url = unquote(url_or_id)
        # 如果解码后有变化，使用解码后的URL
        if decoded_url != url_or_id:
            url_or_id = decoded_url
    except:
        pass
    
    # 京东商品链接（优先检查，因为格式最明确）
    jd_patterns = [
        r'item\.jd\.com/(\d+)\.html',
        r'item\.jd\.com/(\d+)\.htm',
        r'item\.m\.jd\.com/product/(\d+)\.html',
        r'item\.m\.jd\.com/ware/view\.action\?wareId=(\d+)',
        r'jd\.com/(\d+)\.html',
        r'jd\.com/product/(\d+)',
    ]
    for pattern in jd_patterns:
        match = re.search(pattern, url_or_id)
        if match:
            return (match.group(1), 'jd')
    
    # 天猫商品链接（优先于淘宝，因为tmall.com域名明确）
    tmall_patterns = [
        r'detail\.tmall\.com/item\.htm\?id=(\d+)',
        r'detail\.tmall\.com/item\.htm.*[?&]id=(\d+)',
        r'tmall\.com/item\.htm\?id=(\d+)',
        r'tmall\.com/item/.*id=(\d+)',
        r'detail\.m\.tmall\.com/item\.htm\?id=(\d+)',
    ]
    for pattern in tmall_patterns:
        match = re.search(pattern, url_or_id)
        if match:
            return (match.group(1), 'tmall')
    
    # 淘宝商品链接
    taobao_patterns = [
        r'item\.taobao\.com/item\.htm\?id=(\d+)',
        r'item\.taobao\.com/item\.htm.*[?&]id=(\d+)',
        r'm\.tb\.cn/h\.[a-zA-Z0-9]+',  # 淘宝短链接
        r'taobao\.com/item\.htm\?id=(\d+)',
        r'a\.m\.taobao\.com/i(\d+)',
        r'm\.taobao\.com/detail/detail\.html\?id=(\d+)',
    ]
    for pattern in taobao_patterns:
        match = re.search(pattern, url_or_id)
        if match:
            # 如果是短链接，返回特殊标记
            if 'm.tb.cn' in url_or_id:
                return (url_or_id, 'taobao')  # 返回完整URL，让爬虫处理短链接
            return (match.group(1), 'taobao')
    
    # 通用模式：从任何URL中提取id参数
    generic_patterns = [
        r'[?&]id=(\d{10,20})',  # id参数，通常是10-20位数字
    ]
    for pattern in generic_patterns:
        match = re.search(pattern, url_or_id)
        if match:
            item_id = match.group(1)
            # 根据域名判断平台
            if 'jd.com' in url_or_id:
                return (item_id, 'jd')
            elif 'tmall.com' in url_or_id:
                return (item_id, 'tmall')
            elif 'taobao.com' in url_or_id:
                return (item_id, 'taobao')
            else:
                return (item_id, 'taobao')  # 默认淘宝
    
    return (None, None)


if __name__ == '__main__':
    # 测试代码
    print("电商评论爬虫测试")
    print("=" * 50)
    
    # 示例商品ID（请替换为实际的商品ID）
    test_item_id = input("请输入商品ID或商品链接: ")
    
    item_id, platform = extract_item_id(test_item_id)
    if not item_id:
        print("无效的商品ID或链接")
        exit(1)
    
    print(f"商品ID: {item_id}")
    print(f"平台: {platform}")
    
    with TaobaoCommentCrawler(headless=False) as crawler:
        # 登录
        if crawler.login(wait_time=120):
            # 爬取评论
            comments = crawler.crawl_comments(item_id, max_comments=30)
            
            print("\n爬取结果:")
            print(f"共获取 {len(comments)} 条评论")
            
            for i, comment in enumerate(comments[:5], 1):
                print(f"\n--- 评论 {i} ---")
                print(f"内容: {comment['content'][:100]}...")
                print(f"商品: {comment['product_name']}")
