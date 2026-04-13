"""
朴素贝叶斯情感模型训练脚本
使用示例数据训练情感分类模型
"""
import pandas as pd
import jieba
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
import joblib
import os

# 获取当前脚本所在目录
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, '..', 'data')
MODEL_DIR = SCRIPT_DIR


def train_sentiment_model():
    """训练情感分析模型"""
    # 数据文件路径
    train_file = os.path.join(DATA_DIR, 'sample_data', 'sentiment_train.csv')
    stopwords_file = os.path.join(DATA_DIR, 'stopwords.txt')
    
    # 检查训练数据是否存在
    if not os.path.exists(train_file):
        print(f"错误: 训练数据文件不存在 - {train_file}")
        return False
    
    # 加载停用词
    stopwords = set()
    if os.path.exists(stopwords_file):
        with open(stopwords_file, 'r', encoding='utf-8') as f:
            for line in f:
                word = line.strip()
                if word:
                    stopwords.add(word)
    
    # 默认停用词
    default_stopwords = ['的', '了', '是', '在', '我', '有', '和', '就', '不', '都', '一', '也', '很', '到', '要']
    stopwords.update(default_stopwords)
    
    # 加载训练数据
    print("加载训练数据...")
    train_data = pd.read_csv(train_file)
    print(f"加载了 {len(train_data)} 条训练数据")
    
    # 预处理函数
    def preprocess(text):
        if pd.isna(text):
            return ''
        words = [w for w in jieba.cut(str(text)) if w not in stopwords and len(w.strip()) > 1]
        return ' '.join(words)
    
    # 预处理文本
    print("预处理文本...")
    train_data['content_cut'] = train_data['content'].astype(str).apply(preprocess)
    
    # 特征提取
    print("提取特征...")
    vectorizer = TfidfVectorizer(max_features=5000)
    X = vectorizer.fit_transform(train_data['content_cut'])
    y = train_data['label']
    
    # 训练模型
    print("训练模型...")
    model = MultinomialNB()
    model.fit(X, y)
    
    # 保存模型
    model_path = os.path.join(MODEL_DIR, 'sentiment_model.pkl')
    vec_path = os.path.join(MODEL_DIR, 'tfidf_vectorizer.pkl')
    
    joblib.dump(model, model_path)
    joblib.dump(vectorizer, vec_path)
    
    print(f"模型已保存到: {model_path}")
    print(f"向量化器已保存到: {vec_path}")
    
    # 测试模型
    print("\n测试模型...")
    test_texts = [
        '这个商品真的很好，非常满意！',
        '质量太差了，不推荐购买',
        '一般般吧，没什么特别的'
    ]
    
    for text in test_texts:
        processed = preprocess(text)
        X_test = vectorizer.transform([processed])
        pred = model.predict(X_test)[0]
        proba = model.predict_proba(X_test).max()
        print(f"文本: {text}")
        print(f"预测: {pred}, 置信度: {proba:.4f}")
        print("-" * 50)
    
    return True


if __name__ == '__main__':
    train_sentiment_model()