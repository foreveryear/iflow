"""
情感分析模块
使用机器学习模型进行情感倾向分析
"""
import joblib
import os
import jieba
import re
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 模型文件路径
MODEL_DIR = os.path.join(os.path.dirname(__file__), '..', 'models')
MODEL_PATH = os.path.join(MODEL_DIR, 'sentiment_model.pkl')
VEC_PATH = os.path.join(MODEL_DIR, 'tfidf_vectorizer.pkl')


class SentimentAnalyzer:
    """情感分析器"""
    
    def __init__(self):
        """初始化分析器，加载模型"""
        self.model = None
        self.vectorizer = None
        self._load_model()
    
    def _load_model(self):
        """加载训练好的模型"""
        try:
            if os.path.exists(MODEL_PATH) and os.path.exists(VEC_PATH):
                self.model = joblib.load(MODEL_PATH)
                self.vectorizer = joblib.load(VEC_PATH)
                logger.info("情感分析模型加载成功")
            else:
                # 如果模型不存在，创建一个简单的基于规则的分析器
                logger.warning("模型文件不存在，使用基于规则的情感分析")
                self.model = None
                self.vectorizer = None
        except Exception as e:
            logger.error(f"加载模型失败: {str(e)}")
            self.model = None
            self.vectorizer = None
    
    def preprocess_text(self, text):
        """预处理文本"""
        if not text:
            return ""
        # 去除HTML标签
        text = re.sub(r'<[^>]+>', '', text)
        # 去除特殊字符
        text = re.sub(r'[^\w\s\u4e00-\u9fff]', '', text)
        # 分词
        words = jieba.cut(text)
        return ' '.join(words)
    
    def predict(self, text):
        """
        预测单条文本的情感倾向
        
        Args:
            text: 待分析的文本内容
            
        Returns:
            label: 情感标签 (positive/negative/neutral)
            confidence: 置信度
        """
        try:
            # 检查空文本
            if not text or not isinstance(text, str):
                logger.warning("输入文本为空或无效")
                return 'neutral', 0.5
            
            # 清理文本
            text = text.strip()
            if len(text) == 0:
                return 'neutral', 0.5
            
            if self.model and self.vectorizer:
                try:
                    # 使用机器学习模型预测
                    processed_text = self.preprocess_text(text)
                    if not processed_text or len(processed_text.strip()) == 0:
                        logger.warning("预处理后文本为空，使用规则分析")
                        return self._rule_based_predict(text)
                    
                    X = self.vectorizer.transform([processed_text])
                    probs = self.model.predict_proba(X)[0]
                    label_idx = probs.argmax()
                    label = self.model.classes_[label_idx]
                    confidence = probs[label_idx]
                    return label, float(confidence)
                except Exception as e:
                    logger.error(f"模型预测失败: {str(e)}，回退到规则分析")
                    return self._rule_based_predict(text)
            else:
                # 使用基于规则的方法
                return self._rule_based_predict(text)
        except Exception as e:
            logger.error(f"情感分析预测失败: {str(e)}")
            return 'neutral', 0.5
    
    def _rule_based_predict(self, text):
        """基于词典规则的情感分析（备用方案）"""
        # 定义简单的情感词典
        positive_words = [
            '好', '棒', '喜欢', '满意', '不错', '推荐', '值得', '很好', '非常好',
            '优秀', '出色', '完美', '赞', '好评', '质量好', '舒服', '舒适', '漂亮',
            '好看', '精美', '精致', '惊喜', '开心', '高兴', '感谢', '谢谢', '给力',
            '强大', '耐用', '实用', '方便', '快捷', '实惠', '便宜', '划算', '超值',
            '正品', '真品', '物流快', '发货快', '包装好', '服务好', '态度好'
        ]
        negative_words = [
            '差', '坏', '烂', '垃圾', '失望', '后悔', '不好', '质量差', '很差',
            '太差', '不行', '糟糕', '难看', '难用', '难闻', '瑕疵', '破损', '损坏',
            '退货', '退款', '投诉', '差评', '假货', '骗子', '骗人', '坑人', '不值',
            '贵', '慢', '延迟', '缺件', '少件', '发错', '错误', '问题', '缺陷',
            '不满意', '不推荐', '不好用', '质量不好', '物流慢', '包装差'
        ]
        
        if not text:
            return 'neutral', 0.5
        
        # 统计情感词出现次数
        pos_count = sum(1 for word in positive_words if word in text)
        neg_count = sum(1 for word in negative_words if word in text)
        
        total = pos_count + neg_count
        if total == 0:
            return 'neutral', 0.5
        
        # 计算情感倾向
        pos_ratio = pos_count / total
        neg_ratio = neg_count / total
        
        if pos_ratio > neg_ratio:
            return 'positive', min(0.9, 0.5 + pos_ratio * 0.4)
        elif neg_ratio > pos_ratio:
            return 'negative', min(0.9, 0.5 + neg_ratio * 0.4)
        else:
            return 'neutral', 0.5
    
    def predict_batch(self, texts):
        """
        批量预测多条文本的情感倾向
        
        Args:
            texts: 文本列表
            
        Returns:
            labels: 情感标签列表
            confidences: 置信度列表
        """
        labels = []
        confidences = []
        for text in texts:
            label, conf = self.predict(text)
            labels.append(label)
            confidences.append(conf)
        return labels, confidences


if __name__ == '__main__':
    # 测试情感分析器
    analyzer = SentimentAnalyzer()
    
    test_texts = [
        '这个商品真的很好，非常满意！',
        '质量太差了，不推荐购买',
        '一般般吧，没什么特别的'
    ]
    
    for text in test_texts:
        label, conf = analyzer.predict(text)
        print(f"文本: {text}")
        print(f"情感: {label}, 置信度: {conf:.4f}")
        print("-" * 50)