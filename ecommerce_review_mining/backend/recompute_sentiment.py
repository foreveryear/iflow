"""全量重跑历史评论情感分析并刷新结果。"""

import os
import sys


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)


from database import SessionLocal  # noqa: E402
from models import Review, Sentiment  # noqa: E402
from sentiment import SentimentAnalyzer  # noqa: E402


def refresh_all_sentiments(batch_size=200):
    """重新计算所有评论的情感结果并覆盖旧数据。"""
    db = SessionLocal()
    analyzer = SentimentAnalyzer()

    try:
        reviews = db.query(Review).order_by(Review.id.asc()).all()
        total_reviews = len(reviews)

        db.query(Sentiment).delete(synchronize_session=False)
        db.commit()

        results = []
        for index, review in enumerate(reviews, 1):
            if not review.content or not str(review.content).strip():
                continue

            label, confidence = analyzer.predict(review.content)
            results.append(
                Sentiment(
                    review_id=review.id,
                    sentiment=label,
                    confidence=confidence,
                )
            )

            if len(results) >= batch_size:
                db.add_all(results)
                db.commit()
                results.clear()
                print(f"已处理 {index}/{total_reviews} 条评论")

        if results:
            db.add_all(results)
            db.commit()

        saved_count = db.query(Sentiment).count()
        return total_reviews, saved_count
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    total_reviews, saved_count = refresh_all_sentiments()
    print(f"全量情感重跑完成：评论 {total_reviews} 条，已刷新情感结果 {saved_count} 条")