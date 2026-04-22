"""
主题挖掘模块
使用LDA模型进行主题提取
"""
from gensim import corpora, models
import jieba
import os
import re


class TopicExtractor:
    """主题提取器"""
    
    def __init__(self, num_topics=5):
        """
        初始化主题提取器
        
        Args:
            num_topics: 要提取的主题数量
        """
        self.num_topics = num_topics
        self.model = None
        self.dictionary = None
        self.stopwords = self._load_stopwords()
    
    def _load_stopwords(self):
        """加载停用词表"""
        stopwords = set()
        stopwords_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'stopwords.txt')
        if os.path.exists(stopwords_path):
            with open(stopwords_path, 'r', encoding='utf-8') as f:
                for line in f:
                    word = line.strip()
                    if word:
                        stopwords.add(word)
        # 添加默认停用词
        default_stopwords = [
            '的', '了', '是', '在', '我', '有', '和', '就', '不', '人', '都', '一', '一个',
            '上', '也', '很', '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好',
            '自己', '这', '那', '这个', '那个', '什么', '怎么', '为什么', '哪', '哪里',
            '可以', '没', '还', '啊', '吧', '呢', '哦', '嗯', '哈', '啦', '呀', '哎',
            '因为', '所以', '但是', '而且', '或者', '如果', '虽然', '还是', '只是',
            '已经', '可能', '应该', '需要', '觉得', '感觉', '比较', '非常', '特别',
            '真的', '真的', '真的', '有些', '一些', '这些', '那些', '其他', '另外'
        ]
        stopwords.update(default_stopwords)
        return stopwords
    
    def preprocess(self, text):
        """
        预处理单条文本
        
        Args:
            text: 原始文本
            
        Returns:
            分词后的词列表
        """
        if not text:
            return []
        
        # 去除HTML标签
        text = re.sub(r'<[^>]+>', '', text)
        # 去除特殊字符和数字
        text = re.sub(r'[^\w\s\u4e00-\u9fff]', '', text)
        text = re.sub(r'\d+', '', text)
        
        # 分词
        words = jieba.cut(text)
        
        # 过滤停用词和短词
        filtered_words = [
            word.lower() for word in words
            if word.strip() and len(word) >= 2 and word not in self.stopwords
        ]
        
        return filtered_words
    
    def extract(self, texts, topn=10):
        """
        从文本集合中提取主题
        
        Args:
            texts: 文本列表
            topn: 每个主题返回的关键词数量
            
        Returns:
            topics: 主题列表，每个主题包含关键词
        """
        # 预处理所有文本
        tokenized_texts = [self.preprocess(text) for text in texts]
        
        # 过滤空文档
        tokenized_texts = [t for t in tokenized_texts if t]
        
        if not tokenized_texts:
            return []
        
        # 构建词汇映射
        self.dictionary = corpora.Dictionary(tokenized_texts)
        
        # 过滤极端频率的词
        self.dictionary.filter_extremes(no_below=2, no_above=0.8)
        
        # 创建语料库
        corpus = [self.dictionary.doc2bow(text) for text in tokenized_texts]
        
        # 训练LDA模型
        self.model = models.LdaModel(
            corpus,
            num_topics=self.num_topics,
            id2word=self.dictionary,
            passes=10,
            random_state=42
        )
        
        # 提取主题关键词
        topics = []
        for topic_id in range(self.num_topics):
            topic_words = self.model.show_topic(topic_id, topn=topn)
            keywords = [word for word, prob in topic_words]
            topics.append(keywords)
        
        return topics
    
    def get_topic_distribution(self, text):
        """
        获取单条文本的主题分布
        
        Args:
            text: 文本内容
            
        Returns:
            distribution: 主题分布列表 [(topic_id, probability), ...]
        """
        if not self.model or not self.dictionary:
            return []
        
        tokens = self.preprocess(text)
        bow = self.dictionary.doc2bow(tokens)
        distribution = self.model.get_document_topics(bow)
        
        return distribution


class LDATopicModel:
    """LDA主题模型类（保留兼容性）"""
    
    def __init__(self, num_topics=5):
        self.num_topics = num_topics
        self.model = None
        self.dictionary = None

    def train(self, texts):
        tokenized = [list(jieba.cut(t)) for t in texts]
        self.dictionary = corpora.Dictionary(tokenized)
        corpus = [self.dictionary.doc2bow(text) for text in tokenized]
        self.model = models.LdaModel(corpus, num_topics=self.num_topics, id2word=self.dictionary, passes=10)
        return self.model

    def get_topics(self, topn=8):
        topics = self.model.show_topics(num_topics=self.num_topics, num_words=topn, formatted=False)
        return topics


if __name__ == '__main__':
    # 测试主题提取
    test_texts = [
        '这个手机拍照效果很好，电池续航也很长',
        '物流速度很快，包装很完整，客服态度很好',
        '质量太差了，用了一周就坏了，客服也不处理',
        '性价比很高，外观漂亮，功能齐全',
        '发货慢，物流差，客服态度恶劣'
    ]
    
    extractor = TopicExtractor(num_topics=3)
    topics = extractor.extract(test_texts)
    
    print("提取的主题：")
    for i, keywords in enumerate(topics):
        print(f"主题{i+1}: {', '.join(keywords)}")