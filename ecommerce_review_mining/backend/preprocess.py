import jieba
import pandas as pd
import re

def clean_text(text):
    text = re.sub(r'[\W_]+', '', text)
    return text.strip()

def cut_words(text):
    return list(jieba.cut(text))

def remove_stopwords(words, stopwords):
    return [w for w in words if w not in stopwords and w.strip()]

def preprocess(text, stopwords):
    cleaned = clean_text(text)
    words = cut_words(cleaned)
    filtered = remove_stopwords(words, stopwords)
    return filtered
