# -*- coding: utf-8 -*-
"""
配置解析模块
读取素材文件夹中的要发布的内容，要求(AI必须牢记).txt
"""

import os
import re
from dataclasses import dataclass, field


@dataclass
class PostConfig:
    """发布配置"""
    description: str = ""                  # 作品描述（文案内容）
    tags: list = field(default_factory=list)       # 标签列表
    images: list = field(default_factory=list)      # 图片路径列表（按顺序）
    music_mode: str = ""                  # 音乐模式：search/favorite
    music_query: str = ""                # 音乐搜索关键词
    music_select: str = ""               # 音乐选择名称
    music_index: int = 0                 # 选第几首（从0开始）


def parse发布内容(file_path: str) -> tuple:
    """
    解析要发布的内容，要求(AI必须牢记).txt
    返回: (description, tags_list, music_query, music_select)
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    description = ""
    tags = []
    music_query = ""
    music_select = ""

    # 1. 解析文案（"1.文案：" 后面的内容，直到 "2.标签"）
    文案_match = re.search(r'1\.文案[：:]\s*\n([\s\S]*?)(?=2\.标签)', content)
    if 文案_match:
        description = 文案_match.group(1).strip()

    # 2. 解析标签（"2.标签：" 后面的内容，直到 "3.音乐"）
    标签_match = re.search(r'2\.标签[：:]\s*\n([\s\S]*?)(?=3\.音乐)', content)
    if 标签_match:
        标签_text = 标签_match.group(1).strip()
        tags = re.findall(r'#\S+', 标签_text)

    # 3. 解析音乐配置
    music_mode = ""
    music_query = ""
    music_select = ""
    music_index = 0

    音乐行 = ""
    m = re.search(r'3\.音乐选取[：:]\s*(.+?)(?:\n|$)', content)
    if m:
        音乐行 = m.group(1).strip()

    if '收藏' in 音乐行:
        music_mode = "favorite"
        # 解析"选择第N个"
        idx_match = re.search(r'第(\d+)个', 音乐行)
        if idx_match:
            music_index = int(idx_match.group(1)) - 1
        elif '第一个' in 音乐行:
            music_index = 0
        elif '第二个' in 音乐行:
            music_index = 1
    elif '搜索' in 音乐行:
        music_mode = "search"
        q_match = re.search(r'搜索[：:]\s*(.+?)[，,]', 音乐行)
        if q_match:
            music_query = q_match.group(1).strip()
        s_match = re.search(r'选择[：:]\s*(.+?)(?:\n|$)', 音乐行)
        if s_match:
            music_select = s_match.group(1).strip()

    return description, tags, music_mode, music_query, music_select, music_index


def load素材(素材文件夹: str) -> PostConfig:
    """
    加载素材文件夹中的所有内容
    返回: PostConfig 对象
    """
    if not os.path.exists(素材文件夹):
        raise FileNotFoundError(f"素材文件夹不存在: {素材文件夹}")

    config = PostConfig()

    # 1. 读取发布内容
    发布内容文件 = os.path.join(素材文件夹, '要发布的内容，要求(AI必须牢记).txt')
    if os.path.exists(发布内容文件):
        config.description, config.tags, config.music_mode, config.music_query, config.music_select, config.music_index = \
            parse发布内容(发布内容文件)

    # 2. 读取图片（按文件名排序）
    作品素材文件夹 = os.path.join(素材文件夹, '作品素材内容')
    if os.path.exists(作品素材文件夹):
        image_files = []
        for f in os.listdir(作品素材文件夹):
            if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.webp')):
                image_files.append(os.path.join(作品素材文件夹, f))
        image_files.sort()  # 按文件名排序（111.jpg, 222.jpg）
        config.images = image_files

    return config


def validate_config(config: PostConfig) -> list:
    """
    校验配置是否完整
    返回: 错误信息列表，空列表表示无错误
    """
    errors = []

    if not config.description:
        errors.append("缺少文案/作品描述")

    if not config.tags:
        errors.append("缺少标签")

    if not config.images:
        errors.append("缺少图片素材")

    if not config.music_mode:
        errors.append("缺少音乐选取")

    for img in config.images:
        if not os.path.exists(img):
            errors.append(f"图片不存在: {img}")

    return errors
