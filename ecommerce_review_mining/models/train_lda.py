# LDA主题模型训练脚本
import pandas as pd
import jieba
from gensim import corpora, models

train_data = pd.read_csv('../data/sample_data/topic_train.csv')
stopwords = set([line.strip() for line in open('../data/stopwords.txt', encoding='utf-8')])
def preprocess(text):
    return [w for w in jieba.cut(text) if w not in stopwords and w.strip()]
tokenized = train_data['content'].astype(str).apply(preprocess).tolist()
dictionary = corpora.Dictionary(tokenized)
corpus = [dictionary.doc2bow(text) for text in tokenized]
lda = models.LdaModel(corpus, num_topics=5, id2word=dictionary, passes=10)
lda.save('../models/lda_model.gensim')
dictionary.save('../models/lda_dict.gensim')
