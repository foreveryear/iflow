import os
import sys

import pytest


sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))


def test_sentiment_positive_fallback_for_unknown_vocab():
    from sentiment import SentimentAnalyzer

    analyzer = SentimentAnalyzer()
    label, _ = analyzer.predict('还送了折星星的纸，很好')

    # 回归用例：该评论是正向表达，不应因为模型词表未命中而默认判为negative
    assert label == 'positive'


def test_sentiment_strong_negative_override():
    from sentiment import SentimentAnalyzer

    analyzer = SentimentAnalyzer()
    label, confidence = analyzer.predict('这个客服是我遇到最垃圾的一个 无语到极致……以后再也不会到他家买了')

    # 回归用例：强负面词应直接覆盖模型偏差
    assert label == 'negative'
    assert confidence >= 0.9


@pytest.mark.parametrize(
    'text',
    [
        '这个商品太差了，根本不想再买',
        '我要申请退款，体验太糟糕了',
    ],
)
def test_sentiment_additional_strong_negative_terms(text):
    from sentiment import SentimentAnalyzer

    analyzer = SentimentAnalyzer()
    label, confidence = analyzer.predict(text)

    # 回归用例：新增的强负面短语应直接覆盖模型偏差
    assert label == 'negative'
    assert confidence >= 0.9
