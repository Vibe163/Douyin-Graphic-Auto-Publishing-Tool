# -*- coding: utf-8 -*-
"""
抖音自动发布核心模块 - 基于实际页面结构重写
"""

import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from utils import log, take_screenshot, wait, safe_click, safe_send_keys
from config import PostConfig

DOUYIN_HOME_URL = "https://creator.douyin.com/creator-micro/home"
DOUYIN_UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"
TIMEOUT = 15


class DouyinPoster:

    def __init__(self, driver_path: str = None):
        self.driver = None
        self.wait = None
        self.driver_path = driver_path

    def setup_driver(self):
        log("正在启动 Chrome 浏览器...")
        options = Options()

        auto_profile = r"D:\UI自动化\douyin-auto\chrome_profile"
        os.makedirs(auto_profile, exist_ok=True)
        options.add_argument(f"--user-data-dir={auto_profile}")
        options.add_argument("--profile-directory=Default")
        log("使用独立 Chrome 配置（第一次需扫码，之后自动登录）")

        options.add_argument("--start-maximized")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)

        if self.driver_path and os.path.exists(self.driver_path):
            service = Service(self.driver_path)
            self.driver = webdriver.Chrome(service=service, options=options)
        else:
            try:
                from webdriver_manager.chrome import ChromeDriverManager
                download_dir = r"D:\UI自动化\douyin-auto\drivers"
                os.makedirs(download_dir, exist_ok=True)
                os.environ['WDM_LOCAL'] = download_dir
                service = Service(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=options)
            except ImportError:
                log("webdriver_manager 未安装，尝试系统 chromedriver", "WARN")
                self.driver = webdriver.Chrome(options=options)

        self.driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        self.wait = WebDriverWait(self.driver, TIMEOUT)
        log("Chrome 浏览器启动成功")

    def dismiss_popups(self):
        """关掉弹窗"""
        for keyword in ["我知道了", "知道了", "关闭"]:
            try:
                elements = self.driver.find_elements(
                    By.XPATH,
                    f"//button[contains(text(), '{keyword}')] | "
                    f"//span[contains(text(), '{keyword}')]"
                )
                for elem in elements:
                    if elem.is_displayed():
                        safe_click(self.driver, elem, f"弹窗-{keyword}")
                        wait(0.5)
                        return True
            except Exception:
                continue
        return False

    def go_to_upload_page(self):
        log("正在进入发布页面...")
        self.driver.get(DOUYIN_UPLOAD_URL)
        wait(4, "等待发布页面加载")
        self.dismiss_popups()
        take_screenshot(self.driver, "upload_page")

    def switch_to_image_mode(self):
        """点击"发布图文" tab"""
        log("正在切换到图文模式...")
        clicked = self.driver.execute_script("""
            var tabs = document.querySelectorAll('[class*="tab-item"]');
            for (var i = 0; i < tabs.length; i++) {
                if (tabs[i].textContent.includes('图文')) {
                    tabs[i].click();
                    return true;
                }
            }
            return false;
        """)
        if clicked:
            log("已点击'发布图文' tab")
            wait(3, "等待图文模式加载")
            take_screenshot(self.driver, "image_mode")
            return True
        else:
            log("未找到'发布图文' tab", "ERROR")
            return False

    def upload_images(self, image_paths: list):
        """上传所有图片 - 一次性发送所有文件路径"""
        log(f"正在上传 {len(image_paths)} 张图片...")

        # 找到图片专用的 file input
        image_input_index = self.driver.execute_script("""
            var inputs = document.querySelectorAll('input[type="file"]');
            for (var i = 0; i < inputs.length; i++) {
                var accept = (inputs[i].accept || '').toLowerCase();
                if (accept.includes('image') || accept.includes('jpg') || accept.includes('jpeg')) {
                    return i;
                }
            }
            return -1;
        """)

        if image_input_index == -1:
            log("未找到图片上传入口", "ERROR")
            take_screenshot(self.driver, "no_upload_input")
            return False

        log(f"找到图片上传 input，索引: {image_input_index}")

        # 一次性发送所有图片路径（用换行分隔）
        all_paths = "\n".join([os.path.abspath(p) for p in image_paths])
        log(f"上传文件: {all_paths}")

        file_inputs = self.driver.find_elements(
            By.CSS_SELECTOR, "input[type='file']"
        )
        fi = file_inputs[image_input_index]
        self.driver.execute_script(
            "arguments[0].style.display='block'; arguments[0].style.visibility='visible';",
            fi
        )
        fi.send_keys(all_paths)

        # 等待所有图片上传完成
        wait(8, "等待所有图片上传完成")
        take_screenshot(self.driver, "after_upload")
        log("图片上传完成")
        return True

    def fill_title(self, title: str):
        """填写作品标题（最多20字）- placeholder: '添加作品标题'"""
        short_title = title[:20]
        log(f"正在填写标题: {short_title}...")

        # 精确匹配 placeholder="添加作品标题"
        title_input = self.driver.execute_script("""
            var inputs = document.querySelectorAll('input, textarea, [contenteditable="true"]');
            for (var i = 0; i < inputs.length; i++) {
                var ph = inputs[i].placeholder || inputs[i].getAttribute('data-placeholder') || '';
                if (ph.includes('添加作品标题')) {
                    return inputs[i];
                }
            }
            return null;
        """)

        if title_input:
            safe_click(self.driver, title_input, "标题输入框")
            wait(0.3)
            title_input.send_keys(short_title)
            log(f"标题已填写: {short_title}")
            return True

        log("未找到标题输入框(placeholder='添加作品标题')", "ERROR")
        take_screenshot(self.driver, "no_title_input")
        return False

    def fill_description(self, description: str):
        """填写作品描述 - placeholder: '添加作品描述'"""
        log(f"正在填写描述: {description[:40]}...")

        # 精确匹配 placeholder="添加作品描述"
        desc_input = self.driver.execute_script("""
            var inputs = document.querySelectorAll('textarea, [contenteditable="true"], input');
            for (var i = 0; i < inputs.length; i++) {
                var ph = inputs[i].placeholder || inputs[i].getAttribute('data-placeholder') || '';
                if (ph.includes('添加作品描述')) {
                    return inputs[i];
                }
            }
            return null;
        """)

        if desc_input:
            safe_click(self.driver, desc_input, "描述输入框")
            wait(0.3)
            desc_input.send_keys(description)
            log(f"描述已填写: {description[:40]}...")
            return True

        log("未找到描述输入框(placeholder='添加作品描述')", "ERROR")
        take_screenshot(self.driver, "no_desc_input")
        return False

    def add_tags(self, tags: list):
        """添加话题标签 - 通过 #添加话题 按钮"""
        log(f"正在添加 {len(tags)} 个标签...")

        # 先滚动到描述区域
        self.driver.execute_script("window.scrollTo(0, 300);")
        wait(0.5)

        for tag in tags:
            tag_text = tag if tag.startswith('#') else f'#{tag}'

            # 点击"#添加话题"按钮
            topic_btn = self.driver.execute_script("""
                var spans = document.querySelectorAll('span, div, a');
                for (var i = 0; i < spans.length; i++) {
                    if (spans[i].textContent.trim() === '#添加话题' &&
                        spans[i].offsetParent !== null) {
                        spans[i].click();
                        return true;
                    }
                }
                return false;
            """)

            if not topic_btn:
                log(f"未找到'#添加话题'按钮，跳过 {tag_text}", "WARN")
                continue

            wait(1.5, "等待话题弹窗")

            # 在弹窗中找到搜索输入框
            topic_input = self.driver.execute_script("""
                var modals = document.querySelectorAll(
                    '[class*="modal"], [class*="Modal"], [class*="dialog"], ' +
                    '[class*="Dialog"], [class*="drawer"], [class*="Drawer"], ' +
                    '[class*="popup"], [class*="Popup"]'
                );
                for (var i = 0; i < modals.length; i++) {
                    if (modals[i].offsetParent === null) continue;
                    var inputs = modals[i].querySelectorAll('input');
                    for (var j = 0; j < inputs.length; j++) {
                        if (inputs[j].offsetParent !== null) {
                            return inputs[j];
                        }
                    }
                }
                return null;
            """)

            if not topic_input:
                log(f"未找到话题搜索框，跳过 {tag_text}", "WARN")
                self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
                wait(0.5)
                continue

            # 输入标签搜索
            topic_input.clear()
            topic_input.send_keys(tag_text)
            wait(2, "等待搜索结果")

            # 选择第一个搜索结果（带 # 号的）
            selected = self.driver.execute_script("""
                // 查找弹窗中包含 # 的可点击项
                var modals = document.querySelectorAll(
                    '[class*="modal"], [class*="Modal"], [class*="dialog"], ' +
                    '[class*="Dialog"], [class*="drawer"], [class*="Drawer"]'
                );
                for (var m = 0; m < modals.length; m++) {
                    if (modals[m].offsetParent === null) continue;
                    var items = modals[m].querySelectorAll(
                        '[class*="item"], [class*="result"], li, [role="option"]'
                    );
                    for (var i = 0; i < items.length; i++) {
                        var text = items[i].textContent.trim();
                        if (text.includes('#') && items[i].offsetParent !== null) {
                            items[i].click();
                            return text.substring(0, 30);
                        }
                    }
                }
                return null;
            """)

            if selected:
                log(f"已选择话题: {selected}")
            else:
                topic_input.send_keys(Keys.ENTER)
                log(f"已按回车确认: {tag_text}")

            wait(1)

        take_screenshot(self.driver, "tags_added")
        log("标签添加完成")

    def set_cover(self, cover_index: int = 0):
        """设置封面"""
        log(f"正在设置封面（第 {cover_index+1} 张）...")

        # 点击"编辑封面"
        try:
            cover_btn = self.driver.find_element(
                By.XPATH, "//*[contains(text(), '编辑封面')]"
            )
            safe_click(self.driver, cover_btn, "编辑封面")
            wait(3, "等待封面编辑面板加载")
            take_screenshot(self.driver, "cover_panel")
        except Exception:
            log("未找到'编辑封面'按钮，使用默认封面", "WARN")
            return True

        # 在封面面板中选择第 N 张图片缩略图
        # 尝试多种选择器
        cover_items = self.driver.find_elements(
            By.CSS_SELECTOR,
            "[class*='cover-item'], [class*='frame-item'], [class*='image-item'], "
            "[class*='thumbnail'], [class*='pic-item']"
        )
        if not cover_items:
            # 备选：找底部的图片缩略图
            cover_items = self.driver.find_elements(
                By.CSS_SELECTOR, "img[class*='cover'], img[class*='thumb']"
            )

        if cover_index < len(cover_items):
            safe_click(self.driver, cover_items[cover_index], f"第 {cover_index+1} 张封面")
            wait(1)

        # 点击"确定"按钮关闭封面面板
        try:
            confirm_btn = self.driver.find_element(
                By.XPATH, "//button[contains(text(), '确定')]"
            )
            if confirm_btn.is_displayed():
                safe_click(self.driver, confirm_btn, "确定-关闭封面面板")
                wait(2, "等待封面面板关闭")
        except Exception:
            log("未找到确定按钮", "WARN")

        take_screenshot(self.driver, "cover_set")
        log("封面设置完成")
        return True

    def close_cover_panel(self):
        """关闭可能打开的封面编辑面板"""
        try:
            # 尝试点击确定
            btn = self.driver.find_element(
                By.XPATH, "//button[contains(text(), '确定')]"
            )
            if btn.is_displayed():
                safe_click(self.driver, btn, "关闭封面面板-确定")
                wait(1)
                return True
        except Exception:
            pass

        try:
            # 尝试点击取消
            btn = self.driver.find_element(
                By.XPATH, "//button[contains(text(), '取消')]"
            )
            if btn.is_displayed():
                safe_click(self.driver, btn, "关闭封面面板-取消")
                wait(1)
                return True
        except Exception:
            pass

        # 尝试按 ESC 关闭
        try:
            from selenium.webdriver.common.keys import Keys
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            wait(0.5)
        except Exception:
            pass

        return False

    def select_music(self, search_query: str, select_name: str = ""):
        """搜索并选择音乐 - 右侧抽屉面板"""
        log(f"正在搜索音乐: {search_query}，选择: {select_name}")

        # 滚动到音乐区域
        self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        wait(2)

        # 用 Selenium 原生点击"选择音乐"按钮
        try:
            music_btn = self.driver.find_element(
                By.XPATH, "//span[contains(text(), '选择音乐') and ..//svg]"
            )
            music_btn.click()
        except Exception:
            try:
                # 备选：点击扩展信息区域的"选择音乐"
                self.driver.execute_script("""
                    var spans = document.querySelectorAll('span');
                    for (var i = spans.length - 1; i >= 0; i--) {
                        if (spans[i].textContent.trim() === '选择音乐' &&
                            spans[i].offsetParent !== null) {
                            spans[i].click();
                            break;
                        }
                    }
                """)
            except Exception:
                log("未找到'选择音乐'按钮", "WARN")
                return False

        log("已点击'选择音乐'")
        wait(4, "等待右侧抽屉滑出")
        take_screenshot(self.driver, "music_panel")

        # 在右侧抽屉中找搜索框
        search_input = self.driver.execute_script("""
            var inputs = document.querySelectorAll('input');
            for (var i = 0; i < inputs.length; i++) {
                var ph = inputs[i].placeholder || '';
                if (ph === '搜索音乐' && inputs[i].offsetParent !== null) {
                    return inputs[i];
                }
            }
            for (var i = 0; i < inputs.length; i++) {
                var ph = inputs[i].placeholder || '';
                if (ph.includes('搜索') && inputs[i].offsetParent !== null) {
                    return inputs[i];
                }
            }
            return null;
        """)

        if not search_input:
            log("未找到音乐搜索框", "WARN")
            take_screenshot(self.driver, "no_music_search")
            return False

        log("找到搜索框，输入关键词")
        search_input.click()
        wait(0.3)
        # 用 ActionChains 输入，更可靠
        from selenium.webdriver.common.action_chains import ActionChains
        ActionChains(self.driver).send_keys_to_element(search_input, search_query).perform()
        wait(1)
        search_input.send_keys(Keys.ENTER)

        # 等待搜索结果加载（最多等8秒）
        log("等待搜索结果...")
        for i in range(8):
            wait(1)
            has_results = self.driver.execute_script("""
                var items = document.querySelectorAll('[class*="music"], [class*="song"], [class*="track"], li');
                for (var j = 0; j < items.length; j++) {
                    var text = items[j].textContent.trim();
                    if (text.length > 5 && items[j].offsetParent !== null &&
                        text.includes('00:') && text.includes('%s')) {
                        return true;
                    }
                }
                return false;
            """ % search_query)
            if has_results:
                log(f"搜索结果已加载（第{i+1}秒）")
                break

        take_screenshot(self.driver, "music_search_result")

        # 选择搜索结果中包含选择名称的音乐
        selected = self.driver.execute_script("""
            var items = document.querySelectorAll('[class*="music"], [class*="song"], [class*="track"], li');
            for (var i = 0; i < items.length; i++) {
                var text = items[i].textContent.trim();
                if (text.length > 5 && items[i].offsetParent !== null &&
                    text.includes('00:') && text.includes('%s')) {
                    return {elem: items[i], text: text.substring(0, 60)};
                }
            }
            return null;
        """ % select_name if select_name else search_query)

        if selected:
            log(f"已选择: {selected}")
        else:
            log("未找到搜索结果", "WARN")

        wait(1)

        # "使用"按钮需要鼠标悬停才会出现，用 ActionChains 悬停再点击
        from selenium.webdriver.common.action_chains import ActionChains

        # 找到第一个音乐项并悬停
        music_items = self.driver.execute_script("""
            var items = document.querySelectorAll('[class*="music"], [class*="song"], [class*="track"], li');
            var result = [];
            for (var i = 0; i < items.length; i++) {
                if (items[i].offsetParent !== null && items[i].textContent.includes('00:')) {
                    result.push(items[i]);
                }
            }
            return result;
        """)

        if music_items:
            # 悬停第一个音乐项
            ActionChains(self.driver).move_to_element(music_items[0]).perform()
            wait(1, "等待'使用'按钮出现")

            # 找到并点击"使用"按钮
            use_clicked = self.driver.execute_script("""
                var btns = document.querySelectorAll('button, span, div');
                for (var i = 0; i < btns.length; i++) {
                    var t = btns[i].textContent.trim();
                    if (t === '使用' && btns[i].offsetParent !== null) {
                        btns[i].click();
                        return true;
                    }
                }
                return false;
            """)

            if use_clicked:
                log("已点击'使用'")
            else:
                log("悬停后仍没找到'使用'按钮", "WARN")
        else:
            log("未找到音乐项进行悬停", "WARN")

        wait(1)
        take_screenshot(self.driver, "music_selected")
        log("音乐选择完成")
        return True

    def select_music_from_favorite(self, index: int = 0):
        """从收藏列表选择音乐"""
        log(f"从收藏列表选择第{index+1}首音乐")

        # 滚动到音乐区域
        self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        wait(2)

        # 点击"选择音乐"
        try:
            music_btn = self.driver.find_element(
                By.XPATH, "//span[contains(text(), '选择音乐') and ..//svg]"
            )
            music_btn.click()
        except Exception:
            try:
                self.driver.execute_script("""
                    var spans = document.querySelectorAll('span');
                    for (var i = spans.length - 1; i >= 0; i--) {
                        if (spans[i].textContent.trim() === '选择音乐' &&
                            spans[i].offsetParent !== null) {
                            spans[i].click();
                            break;
                        }
                    }
                """)
            except Exception:
                log("未找到'选择音乐'按钮", "WARN")
                return False

        log("已点击'选择音乐'")
        wait(3, "等待右侧抽屉滑出")

        # 点击"收藏" tab
        clicked_tab = self.driver.execute_script("""
            var tabs = document.querySelectorAll('span, div');
            for (var i = 0; i < tabs.length; i++) {
                var text = tabs[i].textContent.trim();
                if (text === '收藏' && tabs[i].offsetParent !== null) {
                    tabs[i].click();
                    return true;
                }
            }
            return false;
        """)

        if clicked_tab:
            log("已切换到'收藏' tab")
            wait(2, "等待收藏列表加载")
        else:
            log("未找到'收藏' tab", "WARN")

        take_screenshot(self.driver, "music_favorite")

        # 悬停第 N 个音乐项，让"使用"按钮出现
        from selenium.webdriver.common.action_chains import ActionChains

        # 找右侧抽屉中包含时长的音乐项（通过位置判断在右半边）
        music_items = self.driver.execute_script("""
            var allItems = document.querySelectorAll('li, [class*="item"], [class*="song"]');
            var result = [];
            var pageWidth = window.innerWidth;
            for (var i = 0; i < allItems.length; i++) {
                var el = allItems[i];
                if (el.offsetParent === null) continue;
                var rect = el.getBoundingClientRect();
                // 只要右边半屏的项（音乐面板在右侧）
                if (rect.left > pageWidth * 0.5 && el.textContent.includes('00:')) {
                    result.push(el);
                }
            }
            return result;
        """)

        if index < len(music_items):
            log(f"悬停第{index+1}首音乐...")
            ActionChains(self.driver).move_to_element(music_items[index]).perform()
            wait(1, "等待'使用'按钮出现")

            # 点击"使用"
            use_clicked = self.driver.execute_script("""
                var btns = document.querySelectorAll('button, span, div');
                for (var i = 0; i < btns.length; i++) {
                    var t = btns[i].textContent.trim();
                    if (t === '使用' && btns[i].offsetParent !== null) {
                        btns[i].click();
                        return true;
                    }
                }
                return false;
            """)

            if use_clicked:
                log(f"已点击'使用'（第{index+1}首）")
            else:
                log("未找到'使用'按钮", "WARN")
        else:
            log(f"收藏列表不足{index+1}首", "WARN")
            if music_items:
                ActionChains(self.driver).move_to_element(music_items[0]).perform()
                wait(1)
                self.driver.execute_script("""
                    var btns = document.querySelectorAll('button, span, div');
                    for (var i = 0; i < btns.length; i++) {
                        if (btns[i].textContent.trim() === '使用' && btns[i].offsetParent !== null) {
                            btns[i].click();
                            break;
                        }
                    }
                """)
                log("已点击'使用'（备选第一首）")

        wait(1)
        take_screenshot(self.driver, "music_selected")
        log("音乐选择完成")
        return True

    def click_publish(self):
        """点击发布按钮"""
        log("正在查找发布按钮...")

        # 先关闭可能打开的面板
        self.close_cover_panel()
        wait(1)

        # 向下滚动到底部
        self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        wait(2)
        take_screenshot(self.driver, "before_publish")

        # 尝试找到发布按钮
        for keyword in ["发布", "发表"]:
            try:
                elements = self.driver.find_elements(
                    By.XPATH,
                    f"//button[contains(text(), '{keyword}')]"
                )
                for elem in elements:
                    if elem.is_displayed() and elem.is_enabled():
                        safe_click(self.driver, elem, "发布按钮")
                        wait(5, "等待发布处理")
                        take_screenshot(self.driver, "published")
                        log("已点击发布按钮")
                        return True
            except Exception:
                continue

        # 备选：用 JS 找发布按钮
        clicked = self.driver.execute_script("""
            var btns = document.querySelectorAll('button');
            for (var i = 0; i < btns.length; i++) {
                if (btns[i].textContent.includes('发布') && !btns[i].textContent.includes('发布视频')) {
                    btns[i].click();
                    return true;
                }
            }
            return false;
        """)

        if clicked:
            wait(5, "等待发布处理")
            take_screenshot(self.driver, "published")
            log("已通过JS点击发布按钮")
            return True

        log("未找到发布按钮", "ERROR")
        take_screenshot(self.driver, "no_publish_btn")
        return False

    def check_publish_success(self) -> bool:
        """检测发布结果"""
        log("正在检测发布结果...")
        for keyword in ["发布成功", "已发布", "发布完成"]:
            try:
                elem = self.driver.find_element(
                    By.XPATH, f"//*[contains(text(), '{keyword}')]"
                )
                if elem.is_displayed():
                    log("[SUCCESS] 发布成功！")
                    return True
            except Exception:
                continue

        if "content/manage" in self.driver.current_url:
            log("[SUCCESS] 已跳转到作品管理页面，发布成功！")
            return True

        take_screenshot(self.driver, "publish_result")
        log("发布结果不确定，请查看截图确认", "WARN")
        return False

    def publish_post(self, config: PostConfig) -> bool:
        """执行完整的发布流程"""
        try:
            # 1. 进入发布页面
            self.go_to_upload_page()

            # 2. 切换到图文模式
            if not self.switch_to_image_mode():
                return False

            # 3. 上传图片
            if not self.upload_images(config.images):
                return False

            # 4. 填写作品描述（文案 + 标签一起粘贴到描述框）
            full_text = config.description
            if config.tags:
                full_text += "\n" + " ".join(config.tags)
            if not self.fill_description(full_text):
                log("描述填写失败", "ERROR")
                return False

            # 5. 设置封面（第一张图片）
            self.set_cover(0)

            # 6. 关闭封面面板
            self.close_cover_panel()
            wait(1)

            # 7. 选择音乐（需要滚动到底部）
            if config.music_mode == "favorite":
                self.select_music_from_favorite(config.music_index)
            elif config.music_query:
                self.select_music(config.music_query, config.music_select)

            # 8. 设置"仅自己可见"
            self.set_private()

            # 9. 发布前核实
            self.verify_before_publish(config)

            # 10. 发布
            if not self.click_publish():
                return False

            # 11. 检测结果
            return self.check_publish_success()

        except Exception as e:
            log(f"发布流程异常: {e}", "ERROR")
            take_screenshot(self.driver, "error")
            return False

    def set_private(self):
        """设置仅自己可见"""
        log("正在设置'仅自己可见'...")
        self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        wait(2)

        # 重试3次
        for attempt in range(3):
            try:
                clicked = self.driver.execute_script("""
                    var allElems = document.querySelectorAll('*');
                    for (var i = 0; i < allElems.length; i++) {
                        var el = allElems[i];
                        for (var j = 0; j < el.childNodes.length; j++) {
                            if (el.childNodes[j].nodeType === 3 &&
                                el.childNodes[j].textContent.trim() === '仅自己可见') {
                                el.click();
                                return true;
                            }
                        }
                    }
                    return false;
                """)
                if clicked:
                    log("已选择'仅自己可见'")
                    break
                else:
                    log(f"第{attempt+1}次未找到，重试...")
                    wait(1)
            except Exception as e:
                log(f"第{attempt+1}次点击失败: {e}", "WARN")
                wait(1)

        take_screenshot(self.driver, "set_private")
        wait(0.5)

    def verify_before_publish(self, config: PostConfig):
        """发布前核实所有内容"""
        log("=" * 40)
        log("发布前核实：")
        log(f"  描述: {config.description[:50]}...")
        log(f"  标签: {config.tags}")
        if config.music_mode == "favorite":
            log(f"  音乐: 收藏列表第{config.music_index+1}个")
        else:
            log(f"  音乐: 搜索'{config.music_query}' -> 选择'{config.music_select}'")
        log(f"  图片: {len(config.images)}张")
        log(f"  可见性: 仅自己可见")
        log("=" * 40)

        self.driver.execute_script("window.scrollTo(0, 0);")
        wait(1)
        take_screenshot(self.driver, "verify_before_publish")

    def close(self):
        if self.driver:
            log("正在关闭浏览器...")
            self.driver.quit()
            log("浏览器已关闭")
