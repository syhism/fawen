#!/usr/bin/env python3
"""
符合课程报告要求的入口脚本：文档解析 + 标签关联。

委托给 preprocess.py 执行全部 6 步预处理流水线：
  1. 建立文件清单（去重 + 多格式兼容）
  2. 解析 .docx / .doc / .pdf 文档
  3. 按章节-条款结构化分割
  4. 加载 Excel 标签并关联元数据
  5. 文本清洗（去页眉/页码/目录/空白压缩/标点统一）
  6. 输出 corpus.json + 统计报告

用法：在项目根目录运行：
    python data_preparation/parse_and_tag.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from preprocess import main

if __name__ == "__main__":
    main()
