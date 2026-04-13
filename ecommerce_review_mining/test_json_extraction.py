#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试JSON评论提取功能
使用已有的调试HTML文件进行测试
"""
import re
import json

def fix_json_string(json_str):
    """修复从HTML中提取的JSON字符串"""
    # 处理未闭合的JSON
    open_braces = json_str.count('{')
    close_braces = json_str.count('}')
    if open_braces > close_braces:
        json_str += '}' * (open_braces - close_braces)
    
    # 处理逗号结尾
    json_str = re.sub(r',\s*}', '}', json_str)
    json_str = re.sub(r',\s*\]', ']', json_str)
    
    return json_str

def test_json_extraction():
    """测试从HTML中提取评论JSON"""
    print("=" * 70)
    print("测试JSON评论提取功能")
    print("=" * 70)
    
    # 读取已有的HTML文件
    html_path = r'C:\Users\86175\Desktop\iflow\ecommerce_review_mining\backend\crawler\debug\page_696692165026_20260404_021500.html'
    
    try:
        with open(html_path, 'r', encoding='utf-8') as f:
            page_source = f.read()
        
        print(f"\n已加载HTML文件，大小: {len(page_source)} 字符")
        
        comments = []
        
        # 方法1: 查找 ICE_APP_CONTEXT（淘宝2025新版格式）
        print("\n[测试1] 查找 __ICE_APP_CONTEXT__ 对象...")
        # 格式: var b = {...}; for (var k in a) {b[k] = a[k]} window.__ICE_APP_CONTEXT__=b;
        ice_match = re.search(r'var\s+\w+\s*=\s*({\s*"appData".*?"rateVO".*?});\s*for\s*\(var\s+\w+\s+in', page_source, re.DOTALL)
        
        if ice_match:
            print("  ✓ 找到 ICE_APP_CONTEXT")
            try:
                ice_json_str = ice_match.group(1)
                ice_json_str = fix_json_string(ice_json_str)
                
                ice_data = json.loads(ice_json_str)
                
                # 调试: 查看顶层键
                print(f"  [调试] JSON顶层键: {list(ice_data.keys())}")
                
                # 导航到 rateVO: loaderData.home.data.res.rateVO
                loader_data = ice_data.get('loaderData', {})
                print(f"  [调试] loaderData键: {list(loader_data.keys()) if loader_data else '空'}")
                
                home_data = loader_data.get('home', {}).get('data', {}) if loader_data else {}
                print(f"  [调试] home.data键: {list(home_data.keys()) if home_data else '空'}")
                
                res_data = home_data.get('res', {}) if home_data else {}
                print(f"  [调试] res键: {list(res_data.keys())[:10] if res_data else '空'}...")  # 只显示前10个
                
                # rateVO 可能在 res 中，也可能在 componentsVO 中
                rate_vo = res_data.get('rateVO', {}) if res_data else {}
                
                # 如果在 res 中没找到，尝试 componentsVO
                if not rate_vo:
                    components_vo = res_data.get('componentsVO', {}) if res_data else {}
                    print(f"  [调试] componentsVO键: {list(components_vo.keys()) if components_vo else '空'}")
                    rate_vo = components_vo.get('rateVO', {}) if components_vo else {}
                
                if rate_vo:
                    items = rate_vo.get('group', {}).get('items', [])
                    total_count = rate_vo.get('totalCount', '0')
                    print(f"  ✓ 找到 rateVO，总评论数: {total_count}")
                    print(f"  ✓ 当前页面包含 {len(items)} 条评论")
                    
                    print("\n" + "-" * 70)
                    print("评论列表:")
                    print("-" * 70)
                    
                    for i, item in enumerate(items, 1):
                        print(f"\n【评论 {i}】")
                        print(f"  用户: {item.get('userName', 'N/A')}")
                        content = item.get('content', 'N/A')
                        # 清理内容中的换行
                        content = content.replace('\\n', ' ').replace('\n', ' ')
                        if len(content) > 100:
                            print(f"  内容: {content[:100]}...")
                        else:
                            print(f"  内容: {content}")
                        print(f"  时间: {item.get('dateTime', 'N/A')}")
                        print(f"  SKU: {item.get('skuInfo', 'N/A')}")
                        
                        # 构建评论字典
                        comment = {
                            'product_id': '696692165026',
                            'product_name': '雷蛇毒蝰V2PRO鼠标防滑贴',
                            'content': content,
                            'rating': None,
                            'review_time': item.get('dateTime'),
                            'source': 'taobao_crawler',
                            'user_name': item.get('userName', ''),
                            'sku_info': item.get('skuInfo', ''),
                        }
                        comments.append(comment)
                    
                    print("\n" + "=" * 70)
                    print(f"✓ 成功提取 {len(comments)} 条评论!")
                    print("=" * 70)
                else:
                    print("  ✗ ICE_APP_CONTEXT 中没有找到 rateVO")
                    
            except json.JSONDecodeError as e:
                print(f"  ✗ JSON解析失败: {e}")
                print(f"     错误位置: 字符 {e.pos}")
            except Exception as e:
                print(f"  ✗ 解析失败: {e}")
                import traceback
                traceback.print_exc()
        else:
            print("  ✗ 未找到 ICE_APP_CONTEXT")
        
        # 方法2: 检查是否包含关键词
        print("\n[验证] 检查页面关键词...")
        keywords = ['手感和质量', '味道有点大', '用户评价', 'rateVO']
        for kw in keywords:
            if kw in page_source:
                print(f"  ✓ '{kw}'")
            else:
                print(f"  ✗ '{kw}'")
        
        print("\n" + "=" * 70)
        print("测试完成!")
        print("=" * 70)
        
        return comments
        
    except FileNotFoundError:
        print(f"错误: 找不到文件 {html_path}")
        print("请先运行爬虫生成调试HTML文件")
        return []
    except Exception as e:
        print(f"测试过程出错: {e}")
        import traceback
        traceback.print_exc()
        return []

if __name__ == '__main__':
    comments = test_json_extraction()
