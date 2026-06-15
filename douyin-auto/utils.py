# -*- coding: utf-8 -*-
"""
工具函数模块
日志、截图、等待等通用工具
"""

import os
import time
from datetime import datetime


def log(msg: str, level: str = "INFO"):
    """打印带时间戳的日志"""
    now = datetime.now().strftime("%H:%M:%S")
    try:
        print(f"[{now}] [{level}] {msg}")
    except Exception:
        try:
            safe_msg = msg.encode('gbk', errors='replace').decode('gbk', errors='replace')
            print(f"[{now}] [{level}] {safe_msg}")
        except Exception:
            print(f"[{now}] [{level}] [encoding error]")


def take_screenshot(driver, name: str = "screenshot"):
    """
    截图保存到项目目录的 screenshots 文件夹
    """
    screenshot_dir = os.path.join(os.path.dirname(__file__), "screenshots")
    os.makedirs(screenshot_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # 只用英文和数字作为文件名，避免编码问题
    safe_name = ''.join(c for c in name if c.isascii() and c.isalnum()) or "shot"
    filename = f"{safe_name}_{timestamp}.png"
    filepath = os.path.join(screenshot_dir, filename)

    try:
        driver.save_screenshot(filepath)
    except Exception:
        try:
            filepath = os.path.join(screenshot_dir, f"shot_{timestamp}.png")
            driver.save_screenshot(filepath)
        except Exception:
            pass
    return filepath


def wait(seconds: float, reason: str = ""):
    """等待指定秒数，带日志"""
    if reason:
        log(f"等待 {seconds}秒 - {reason}")
    time.sleep(seconds)


def safe_click(driver, element, description: str = ""):
    """
    安全点击元素：先滚动到可见，再点击
    """
    try:
        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", element
        )
        time.sleep(0.3)
        element.click()
        if description:
            log(f"点击: {description}")
        return True
    except Exception as e:
        log(f"点击失败 [{description}]: {e}", "WARN")
        # 尝试用JS点击
        try:
            driver.execute_script("arguments[0].click();", element)
            if description:
                log(f"JS点击成功: {description}")
            return True
        except Exception as e2:
            log(f"JS点击也失败 [{description}]: {e2}", "ERROR")
            return False


def safe_send_keys(element, text: str, description: str = ""):
    """
    安全输入文字：先清空，再输入
    """
    try:
        element.clear()
        time.sleep(0.2)
        element.send_keys(text)
        if description:
            log(f"输入 [{description}]: {text[:30]}...")
        return True
    except Exception as e:
        log(f"输入失败 [{description}]: {e}", "ERROR")
        return False


def format_tags(tags: list) -> str:
    """格式化标签列表为显示字符串"""
    return " ".join(tags)


def get_file_size_mb(filepath: str) -> float:
    """获取文件大小（MB）"""
    return os.path.getsize(filepath) / (1024 * 1024)
