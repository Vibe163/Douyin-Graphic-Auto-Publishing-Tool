# -*- coding: utf-8 -*-
"""
抖音自动发布 - 主入口
使用方法：python main.py
"""

import sys
import os
import time

# 添加 libs 目录到 Python 路径（用于安装在D盘的依赖）
libs_dir = os.path.join(os.path.dirname(__file__), 'libs')
if os.path.exists(libs_dir):
    sys.path.insert(0, libs_dir)

from config import load素材, validate_config
from douyin_poster import DouyinPoster
from utils import log, take_screenshot


def wait_for_login(poster):
    """
    等待用户扫码登录
    打开创作者中心首页，如果未登录则等待用户扫码
    """
    log("正在检测登录状态...")
    poster.driver.get("https://creator.douyin.com/creator-micro/home")
    time.sleep(4)

    # 检测页面内容判断是否已登录
    try:
        from selenium.webdriver.common.by import By
        page_text = poster.driver.find_element(By.TAG_NAME, "body").text

        # 如果有"扫码登录"或"验证码登录" → 未登录
        if "扫码登录" in page_text or "验证码登录" in page_text:
            log("")
            log("=" * 50)
            log("  [!] 未登录，请在浏览器中扫码登录")
            log("  登录成功后，等待5秒自动继续...")
            log("=" * 50)
            log("")

            # 自动等待用户扫码（最多等120秒）
            for i in range(120):
                time.sleep(1)
                try:
                    page_text = poster.driver.find_element(By.TAG_NAME, "body").text
                    if "扫码登录" not in page_text and "验证码登录" not in page_text:
                        log("[OK] 登录成功！")
                        time.sleep(2)
                        return True
                except Exception:
                    pass

            log("等待超时，仍未登录", "ERROR")
            return False
        else:
            log("[OK] 已登录，继续执行")
            return True

    except Exception as e:
        log(f"登录检测异常: {e}", "WARN")
        return True


def main():
    """主函数"""
    log("=" * 50)
    log("抖音自动发布工具 v1.0")
    log("=" * 50)

    # 1. 加载素材（直接用桌面的素材文件夹，不用副本）
    素材文件夹 = os.path.join(os.path.dirname(os.path.dirname(__file__)), '素材')

    log(f"正在加载素材: {素材文件夹}")
    try:
        config = load素材(素材文件夹)
    except FileNotFoundError as e:
        log(str(e), "ERROR")
        return

    # 2. 显示加载结果
    log(f"描述: {config.description[:50]}...")
    log(f"标签: {config.tags}")
    log(f"图片: {[os.path.basename(p) for p in config.images]}")
    if config.music_mode == "favorite":
        log(f"音乐: 收藏列表第{config.music_index+1}个")
    else:
        log(f"音乐: 搜索'{config.music_query}' -> 选择'{config.music_select}'")

    # 3. 校验配置
    errors = validate_config(config)
    if errors:
        for err in errors:
            log(f"配置错误: {err}", "ERROR")
        return

    log("素材加载完成，准备发布")
    log("-" * 50)

    # 4. 启动浏览器
    poster = DouyinPoster()
    try:
        poster.setup_driver()

        # 5. 检测并等待登录
        wait_for_login(poster)

        # 6. 进入发布页面
        poster.go_to_upload_page()

        # 7. 执行发布
        success = poster.publish_post(config)

        log("=" * 50)
        if success:
            log("[SUCCESS] 发布流程完成！")
        else:
            log("[WARN] 发布可能失败，请查看截图确认", "WARN")
            log(f"截图目录: {os.path.join(os.path.dirname(__file__), 'screenshots')}")
        log("=" * 50)

    except Exception as e:
        log(f"程序异常: {e}", "ERROR")
        import traceback
        traceback.print_exc()

    finally:
        # 关闭浏览器
        log("3秒后关闭浏览器...")
        time.sleep(3)
        poster.close()


if __name__ == '__main__':
    main()
