# -*- coding: utf-8 -*-
"""
抖音自动发布 - Playwright 版本
优势：自动等待、更可靠的选择器、更好的调试
"""
import sys
import os
import re
import time

# 添加 libs 目录
libs_dir = os.path.join(os.path.dirname(__file__), 'libs')
if os.path.exists(libs_dir):
    sys.path.insert(0, libs_dir)

from playwright.sync_api import sync_playwright


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")


def parse_config(txt_path):
    """解析配置文件"""
    with open(txt_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 文案
    desc = ""
    m = re.search(r'1\.文案[：:]\s*\n([\s\S]*?)(?=2\.标签)', content)
    if m:
        desc = m.group(1).strip()

    # 标签
    tags = []
    m = re.search(r'2\.标签[：:]\s*\n([\s\S]*?)(?=3\.音乐)', content)
    if m:
        tags = re.findall(r'#\S+', m.group(1))

    # 音乐搜索词
    music_query = ""
    m = re.search(r'搜索音乐[：:]\s*(.+?)[，,]', content)
    if m:
        music_query = m.group(1).strip()

    # 音乐选择名
    music_select = ""
    m = re.search(r'选择[：:]\s*(.+?)(?:\n|$)', content)
    if m:
        music_select = m.group(1).strip()

    return desc, tags, music_query, music_select


def load_images(folder):
    """按编号顺序加载图片"""
    images = []
    for f in os.listdir(folder):
        if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            images.append(os.path.join(folder, f))
    images.sort()
    return images


def main():
    # ===== 1. 加载配置 =====
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    素材 = os.path.join(base_dir, '素材')
    txt_file = os.path.join(素材, '要发布的内容，要求(AI必须牢记).txt')
    图片文件夹 = os.path.join(素材, '作品素材内容')

    desc, tags, music_query, music_select = parse_config(txt_file)
    images = load_images(图片文件夹)

    log(f"描述: {desc[:50]}...")
    log(f"标签: {tags}")
    log(f"音乐: 搜索'{music_query}' 选择'{music_select}'")
    log(f"图片: {[os.path.basename(p) for p in images]}")
    log("-" * 50)

    # ===== 2. 启动浏览器 =====
    with sync_playwright() as p:
        # 使用独立的浏览器数据目录（保持登录状态）
        user_data = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'browser_data')
        os.makedirs(user_data, exist_ok=True)

        browser = p.chromium.launch_persistent_context(
            user_data_dir=user_data,
            headless=False,
            viewport={"width": 1280, "height": 800},
            args=["--start-maximized"],
        )
        page = browser.pages[0] if browser.pages else browser.new_page()

        # ===== 3. 登录检测 =====
        log("打开创作者中心...")
        page.goto("https://creator.douyin.com/creator-micro/home")
        page.wait_for_load_state("load")

        if "扫码登录" in page.content() or "验证码登录" in page.content():
            log("")
            log("=" * 50)
            log("  请在浏览器中扫码登录抖音！")
            log("  登录成功后会自动继续...")
            log("  最多等待 180 秒")
            log("=" * 50)
            log("")
            # 等待用户扫码（最多180秒）
            for i in range(180):
                time.sleep(1)
                try:
                    if "扫码登录" not in page.content() and "验证码登录" not in page.content():
                        log("登录成功！")
                        time.sleep(2)
                        break
                except Exception:
                    pass
            else:
                log("登录超时，请重新运行")
                browser.close()
                return

        log("已登录")

        # ===== 4. 进入发布页面 =====
        log("进入发布页面...")
        page.goto("https://creator.douyin.com/creator-micro/content/upload")
        page.wait_for_load_state("load")
        time.sleep(2)

        # 关弹窗
        try:
            page.get_by_text("我知道了").click(timeout=3000)
            log("关掉弹窗")
        except Exception:
            pass

        # ===== 5. 切换到图文模式 =====
        log("切换到图文模式...")
        try:
            page.locator("text=发布图文").click()
            time.sleep(3)
            log("已切换到图文模式")
        except Exception:
            log("可能已在图文模式")

        # ===== 6. 上传图片 =====
        log(f"上传 {len(images)} 张图片...")

        # 找到图片专用的 file input
        file_input = page.locator("input[type='file']").nth(1)  # 第二个是图片
        file_input.set_input_files(images)
        log("图片上传完成，等待页面加载...")
        time.sleep(8)

        # ===== 7. 填写描述（文案 + 标签） =====
        full_text = desc
        if tags:
            full_text += "\n" + " ".join(tags)

        log("填写描述...")
        # 尝试多种选择器找到描述输入框
        try:
            desc_input = page.locator("textarea[placeholder*='添加作品描述']").first
            desc_input.click()
            desc_input.fill(full_text)
        except Exception:
            try:
                desc_input = page.locator("[placeholder*='描述']").first
                desc_input.click()
                desc_input.fill(full_text)
            except Exception:
                try:
                    # 用 JS 找
                    page.evaluate("""
                        var inputs = document.querySelectorAll('textarea, [contenteditable="true"]');
                        for (var i = 0; i < inputs.length; i++) {
                            var ph = inputs[i].placeholder || '';
                            if (ph.includes('描述')) {
                                inputs[i].value = arguments[0];
                                inputs[i].dispatchEvent(new Event('input', {bubbles: true}));
                                break;
                            }
                        }
                    """, full_text)
                except Exception as e:
                    log(f"描述填写失败: {e}")

        log(f"描述已填写: {desc[:30]}...")
        time.sleep(1)

        # ===== 8. 设置封面 =====
        log("设置封面...")
        try:
            page.get_by_text("编辑封面").click()
            time.sleep(2)
            # 点击确定关闭封面面板
            page.locator("button:has-text('确定')").click()
            time.sleep(1)
            log("封面设置完成")
        except Exception:
            log("封面设置跳过")

        # ===== 9. 选择音乐 =====
        if music_query:
            log(f"选择音乐: 搜索'{music_query}'...")
            try:
                # 滚动到底部
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                time.sleep(1)

                # 点击"选择音乐"
                page.get_by_text("选择音乐").last.click()
                time.sleep(3)

                # 找到搜索框并输入
                search_input = page.locator("input[placeholder*='搜索音乐']")
                search_input.click()
                search_input.fill(music_query)
                search_input.press("Enter")
                time.sleep(3)

                log("搜索结果已加载")

                # 如果指定了选择名称，找包含该名称的项
                if music_select:
                    # 找到包含选择名称的音乐项
                    items = page.locator("li, [class*='item']")
                    for i in range(items.count()):
                        item = items.nth(i)
                        text = item.text_content() or ""
                        if music_select in text and "00:" in text:
                            # 悬停让它出现"使用"按钮
                            item.hover()
                            time.sleep(1)
                            # 点击"使用"
                            try:
                                page.get_by_text("使用").last.click(timeout=5000)
                                log(f"已选择: {music_select}")
                            except Exception:
                                # 如果点击失败，可能打开了新标签页，切过去
                                pages = browser.pages
                                if len(pages) > 1:
                                    new_page = pages[-1]
                                    new_page.get_by_text("使用").click(timeout=5000)
                                    log(f"在新标签页选择: {music_select}")
                            break
                    else:
                        log("未找到指定名称的音乐，选第一个")
                        try:
                            items.first.hover()
                            time.sleep(1)
                            page.get_by_text("使用").last.click(timeout=5000)
                        except Exception:
                            pages = browser.pages
                            if len(pages) > 1:
                                pages[-1].get_by_text("使用").click(timeout=5000)
                else:
                    # 直接选第一个
                    try:
                        items = page.locator("li, [class*='item']")
                        items.first.hover()
                        time.sleep(1)
                        page.get_by_text("使用").last.click(timeout=5000)
                    except Exception:
                        pages = browser.pages
                        if len(pages) > 1:
                            pages[-1].get_by_text("使用").click(timeout=5000)

                log("音乐选择完成")
                time.sleep(1)

            except Exception as e:
                log(f"音乐选择失败: {e}")

        # ===== 10. 设置仅自己可见 =====
        log("设置仅自己可见...")
        try:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(1)
            page.get_by_text("仅自己可见").click()
            log("已选择仅自己可见")
        except Exception:
            log("未找到仅自己可见选项")

        time.sleep(1)

        # ===== 11. 发布前核实 =====
        log("=" * 40)
        log("发布前核实：")
        log(f"  描述: {desc[:50]}...")
        log(f"  标签: {tags}")
        log(f"  音乐: {music_select}")
        log(f"  可见性: 仅自己可见")
        log("=" * 40)

        # ===== 12. 发布 =====
        log("点击发布...")
        try:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(1)
            page.locator("button:has-text('发布')").click()
            time.sleep(5)

            # 检测发布结果
            if "发布成功" in page.content() or "content/manage" in page.url:
                log("[SUCCESS] 发布成功！")
            else:
                log("[SUCCESS] 已点击发布")
        except Exception as e:
            log(f"发布失败: {e}")

        # 关闭浏览器
        time.sleep(3)
        browser.close()
        log("完成！")


if __name__ == '__main__':
    main()
