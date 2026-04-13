"""
综合测试脚本 - 测试所有模块功能
"""
import sys
import os

# 添加backend目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

def test_imports():
    """测试所有模块导入"""
    print("=" * 50)
    print("测试模块导入...")
    
    modules = [
        ('database', '数据库模块'),
        ('models', '模型模块'),
        ('sentiment', '情感分析模块'),
        ('topic', '主题挖掘模块'),
        ('preprocess', '预处理模块'),
        ('utils', '工具模块'),
        ('app', 'Flask应用'),
    ]
    
    failed = []
    for module_name, desc in modules:
        try:
            __import__(module_name)
            print(f"  ✓ {desc} ({module_name}) 导入成功")
        except Exception as e:
            print(f"  ✗ {desc} ({module_name}) 导入失败: {e}")
            failed.append((module_name, e))
    
    return len(failed) == 0, failed

def test_sentiment_analysis():
    """测试情感分析功能"""
    print("=" * 50)
    print("测试情感分析功能...")
    
    try:
        from sentiment import SentimentAnalyzer
        
        analyzer = SentimentAnalyzer()
        
        test_cases = [
            ('这个商品真的很好，非常满意！', 'positive'),
            ('质量太差了，不推荐购买', 'negative'),
            ('一般般吧，没什么特别的', 'neutral'),
        ]
        
        failed = []
        for text, expected in test_cases:
            label, confidence = analyzer.predict(text)
            status = "✓" if label == expected else "✗"
            print(f"  {status} 文本: {text[:20]}... -> 预测: {label}, 期望: {expected}")
            if label != expected:
                failed.append((text, label, expected))
        
        return len(failed) == 0, failed
    except Exception as e:
        print(f"  ✗ 情感分析测试失败: {e}")
        return False, [e]

def test_topic_extraction():
    """测试主题提取功能"""
    print("=" * 50)
    print("测试主题提取功能...")
    
    try:
        from topic import TopicExtractor
        
        test_texts = [
            '这个手机拍照效果很好，电池续航也很长',
            '物流速度很快，包装很完整，客服态度很好',
            '质量太差了，用了一周就坏了，客服也不处理',
            '性价比很高，外观漂亮，功能齐全',
            '发货慢，物流差，客服态度恶劣'
        ]
        
        extractor = TopicExtractor(num_topics=2)
        topics = extractor.extract(test_texts)
        
        if topics and len(topics) > 0:
            print(f"  ✓ 成功提取 {len(topics)} 个主题")
            for i, keywords in enumerate(topics):
                print(f"    主题{i+1}: {', '.join(keywords[:5])}")
            return True, []
        else:
            print("  ✗ 主题提取失败，未提取到主题")
            return False, ["No topics extracted"]
    except Exception as e:
        print(f"  ✗ 主题提取测试失败: {e}")
        return False, [e]

def test_preprocess():
    """测试文本预处理功能"""
    print("=" * 50)
    print("测试文本预处理功能...")
    
    try:
        from preprocess import clean_text, cut_words, remove_stopwords
        
        text = "这是一个测试文本，包含特殊字符！@#￥%……&*（）"
        
        # 测试clean_text
        cleaned = clean_text(text)
        print(f"  ✓ 清洗文本成功: {cleaned}")
        
        # 测试cut_words
        words = cut_words("测试中文分词功能")
        print(f"  ✓ 分词成功: {', '.join(words)}")
        
        # 测试remove_stopwords
        words = ['这', '是', '一个', '测试']
        stopwords = ['这', '是']
        filtered = remove_stopwords(words, stopwords)
        print(f"  ✓ 停用词过滤成功: {', '.join(filtered)}")
        
        return True, []
    except Exception as e:
        print(f"  ✗ 预处理测试失败: {e}")
        return False, [e]

def test_utils():
    """测试工具函数"""
    print("=" * 50)
    print("测试工具函数...")
    
    try:
        from utils import md5_encrypt
        
        result = md5_encrypt("test")
        expected = "098f6bcd4621d373cade4e832627b4f6"
        
        if result == expected:
            print(f"  ✓ MD5加密成功: {result}")
            return True, []
        else:
            print(f"  ✗ MD5加密结果不匹配: {result} != {expected}")
            return False, ["MD5 mismatch"]
    except Exception as e:
        print(f"  ✗ 工具函数测试失败: {e}")
        return False, [e]

def test_flask_app():
    """测试Flask应用"""
    print("=" * 50)
    print("测试Flask应用...")
    
    try:
        from app import app
        
        # 测试应用配置
        print(f"  ✓ Flask应用创建成功")
        print(f"  ✓ 调试模式: {app.debug}")
        print(f"  ✓ 模板文件夹: {app.template_folder}")
        print(f"  ✓ 静态文件夹: {app.static_folder}")
        
        return True, []
    except Exception as e:
        print(f"  ✗ Flask应用测试失败: {e}")
        return False, [e]

def main():
    """运行所有测试"""
    print("\n" + "=" * 50)
    print("开始运行综合测试")
    print("=" * 50 + "\n")
    
    results = []
    
    # 运行各项测试
    tests = [
        ("模块导入测试", test_imports),
        ("情感分析测试", test_sentiment_analysis),
        ("主题提取测试", test_topic_extraction),
        ("预处理测试", test_preprocess),
        ("工具函数测试", test_utils),
        ("Flask应用测试", test_flask_app),
    ]
    
    for test_name, test_func in tests:
        try:
            success, errors = test_func()
            results.append((test_name, success, errors))
        except Exception as e:
            print(f"  ✗ 测试执行异常: {e}")
            results.append((test_name, False, [e]))
        print()
    
    # 打印测试结果汇总
    print("=" * 50)
    print("测试结果汇总")
    print("=" * 50)
    
    passed = 0
    failed = 0
    for test_name, success, errors in results:
        status = "✓ 通过" if success else "✗ 失败"
        print(f"{status}: {test_name}")
        if not success and errors:
            for error in errors:
                print(f"    错误: {error}")
        if success:
            passed += 1
        else:
            failed += 1
    
    print("=" * 50)
    print(f"总计: {passed} 通过, {failed} 失败")
    print("=" * 50)
    
    # 返回退出码
    return 0 if failed == 0 else 1

if __name__ == '__main__':
    exit_code = main()
    sys.exit(exit_code)
