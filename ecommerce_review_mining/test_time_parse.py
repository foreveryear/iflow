#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试时间解析功能的修复
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend', 'crawler'))

from datetime import datetime, timedelta
import re

def parse_time(time_text):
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
        print(f"  解析失败 '{time_text}': {e}")
        pass
    
    return None


def test_parse_time():
    """测试时间解析功能"""
    test_cases = [
        # (输入, 描述, 期望是否能解析出时间)
        ("2024-01-15", "标准日期", True),
        ("2024-01-15 12:30:45", "带时间的日期", True),
        ("2024.01.15", "点分隔日期", True),
        ("2024/01/15", "斜杠分隔日期", True),
        ("2024年01月15日", "完整中文日期", True),
        ("2026年2月28日", "完整中文日期(单数字月份)", True),
        ("01月15日", "今年中文日期", True),
        ("3月8日", "短中文日期", True),
        ("昨天", "昨天", True),
        ("昨天 14:30", "昨天带时间", True),
        ("3天前", "X天前", True),
        ("5小时前", "X小时前", True),
        ("30分钟前", "X分钟前", True),
        ("刚刚", "刚刚", True),
        ("1705312800000", "毫秒时间戳", True),
        ("1705312800", "秒时间戳", True),
        ("", "空字符串", False),
        (None, "None值", False),
    ]
    
    print("=" * 60)
    print("时间解析功能测试")
    print("=" * 60)
    
    success_count = 0
    fail_count = 0
    
    for test_input, description, should_parse in test_cases:
        result = parse_time(test_input)
        if (result is not None) == should_parse:
            success_count += 1
            status = "✓"
            result_str = result.strftime('%Y-%m-%d %H:%M:%S') if result else "解析失败(符合预期)"
        else:
            fail_count += 1
            status = "✗"
            result_str = result.strftime('%Y-%m-%d %H:%M:%S') if result else "解析失败"
        
        print(f"{status} {description:20s} | 输入: {str(test_input):25s} | 结果: {result_str}")
    
    print("=" * 60)
    print(f"测试结果: 成功 {success_count} 项, 失败 {fail_count} 项")
    print("=" * 60)
    
    return success_count > 0


if __name__ == '__main__':
    test_parse_time()
