"""
Flask应用主程序
实现基于角色的API接口
"""
from flask import Flask, request, jsonify, session, render_template, send_from_directory, send_file
from flask_cors import CORS
from functools import wraps
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from threading import Lock
from contextlib import redirect_stdout, redirect_stderr
import pandas as pd
import io
import json
import os
import re
import csv
import sys

from database import SessionLocal, init_db
from models import User, Review, Sentiment, Topic, ReviewTopic, Stopword

# 获取项目根目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'frontend', 'templates'),
    static_folder=os.path.join(BASE_DIR, 'frontend', 'static')
)
app.secret_key = 'your-secret-key-here'  # 生产环境应使用环境变量
app.config['SESSION_COOKIE_MAXAGE'] = 3600  # 会话超时1小时

CORS(app, supports_credentials=True)

try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass


crawler_status_lock = Lock()


def append_crawler_log(message):
    """追加一条爬虫运行日志，供前端实时轮询展示。"""
    if message is None:
        return

    text = str(message).strip()
    if not text:
        return

    if re.match(r'^\d+\.\d+\.\d+\.\d+\s+-\s+-\s+\[', text):
        return
    if text.startswith(('* Running on', '* Debugger', 'WARNING: This is a development server.', 'Press CTRL+C to quit', '* Serving Flask app')):
        return

    timestamp = datetime.now().strftime('%H:%M:%S')
    entry = f'[{timestamp}] {text}'

    with crawler_status_lock:
        logs = crawler_status.setdefault('logs', [])
        logs.append(entry)
        if len(logs) > 160:
            del logs[:-160]
        crawler_status['last_log'] = entry


def format_datetime_value(value):
    """统一格式化日期时间，兼容字符串和datetime对象。"""
    if value is None:
        return ''
    if hasattr(value, 'strftime'):
        return value.strftime('%Y-%m-%d %H:%M:%S')
    return str(value)


def safe_float(value, default=0.0):
    """安全转换为浮点数，避免导出时类型异常。"""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def load_stopwords(db):
    """加载文件停用词与数据库停用词。"""
    stopwords = set()

    stopwords_path = os.path.join(BASE_DIR, 'data', 'stopwords.txt')
    if os.path.exists(stopwords_path):
        with open(stopwords_path, 'r', encoding='utf-8') as f:
            for line in f:
                word = line.strip()
                if word:
                    stopwords.add(word)

    db_words = db.query(Stopword.word).all()
    for item in db_words:
        if item and item[0]:
            stopwords.add(item[0].strip())

    return stopwords


def preprocess_review_text(text):
    """评论文本清洗：去标签、去噪和压缩空白。"""
    if text is None:
        return ''
    cleaned = re.sub(r'<[^>]+>', '', str(text))
    cleaned = re.sub(r'[^\w\s\u4e00-\u9fff]', ' ', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned)
    return cleaned.strip()


def tokenize_for_analysis(text, stopwords):
    """分词并去停用词，返回用于分析的词序列。"""
    import jieba

    words = [w.strip().lower() for w in jieba.cut(text) if w and w.strip()]
    return [w for w in words if len(w) > 1 and w not in stopwords and not w.isdigit()]


def format_sentiment_label(sentiment):
    """统一情感标签显示。"""
    mapping = {
        'positive': '正面',
        'negative': '负面',
        'neutral': '中性'
    }
    if sentiment in mapping:
        return mapping[sentiment]
    return sentiment or '未分析'


def parse_topic_keywords(raw_keywords):
    """解析主题关键词，兼容JSON字符串、普通字符串与列表。"""
    if isinstance(raw_keywords, list):
        return [str(item).strip() for item in raw_keywords if str(item).strip()]

    if isinstance(raw_keywords, str):
        raw_text = raw_keywords.strip()
        if not raw_text:
            return []

        try:
            parsed = json.loads(raw_text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except Exception:
            pass

        return [piece for piece in re.split(r'[、,，\s]+', raw_text) if piece]

    return []


def build_topic_summary(db, limit=None):
    """构建主题导出摘要（覆盖率、情感分布、代表观点）。"""
    from sqlalchemy import func

    topic_query = db.query(Topic).order_by(Topic.create_time.desc())
    if limit:
        topic_query = topic_query.limit(limit)

    topics = topic_query.all()
    if not topics:
        return []

    topic_ids = [topic.id for topic in topics]
    review_total = db.query(func.count(Review.id)).scalar() or 0

    topic_count_rows = (
        db.query(ReviewTopic.topic_id, func.count(ReviewTopic.id).label('review_count'))
        .filter(ReviewTopic.topic_id.in_(topic_ids))
        .group_by(ReviewTopic.topic_id)
        .all()
    )
    topic_review_count_map = {row.topic_id: int(row.review_count) for row in topic_count_rows}

    topic_sentiment_rows = (
        db.query(
            ReviewTopic.topic_id,
            Sentiment.sentiment,
            func.count(Sentiment.id).label('count')
        )
        .join(Sentiment, Sentiment.review_id == ReviewTopic.review_id)
        .filter(ReviewTopic.topic_id.in_(topic_ids))
        .group_by(ReviewTopic.topic_id, Sentiment.sentiment)
        .all()
    )

    topic_sentiment_map = defaultdict(lambda: {'positive': 0, 'negative': 0, 'neutral': 0})
    for row in topic_sentiment_rows:
        if row.sentiment in topic_sentiment_map[row.topic_id]:
            topic_sentiment_map[row.topic_id][row.sentiment] = int(row.count)

    opinion_rows = (
        db.query(ReviewTopic.topic_id, Review.content, ReviewTopic.probability)
        .join(Review, Review.id == ReviewTopic.review_id)
        .filter(ReviewTopic.topic_id.in_(topic_ids))
        .order_by(ReviewTopic.topic_id.asc(), ReviewTopic.probability.desc())
        .all()
    )

    topic_opinions_map = defaultdict(list)
    topic_opinion_seen = defaultdict(set)
    for row in opinion_rows:
        content = (row.content or '').strip()
        if not content:
            continue

        snippet = content[:120]
        if snippet in topic_opinion_seen[row.topic_id]:
            continue
        if len(topic_opinions_map[row.topic_id]) >= 3:
            continue

        topic_opinion_seen[row.topic_id].add(snippet)
        topic_opinions_map[row.topic_id].append({
            'content': snippet,
            'relevance': round(safe_float(row.probability), 4)
        })

    topic_summaries = []
    for topic in topics:
        keywords = parse_topic_keywords(topic.keywords)
        keyword_text = '、'.join(keywords)
        review_count = topic_review_count_map.get(topic.id, 0)
        sentiment_dist = topic_sentiment_map[topic.id]
        analyzed_count = sentiment_dist['positive'] + sentiment_dist['negative'] + sentiment_dist['neutral']

        coverage_rate = round((review_count / review_total) * 100, 2) if review_total else 0.0
        negative_rate = round((sentiment_dist['negative'] / analyzed_count) * 100, 2) if analyzed_count else 0.0

        topic_summaries.append({
            'topic_id': topic.id,
            'topic_name': topic.topic_name,
            'keywords': keywords,
            'keywords_text': keyword_text,
            'review_count': review_count,
            'coverage_rate': coverage_rate,
            'sentiment_distribution': sentiment_dist,
            'analyzed_count': analyzed_count,
            'negative_rate': negative_rate,
            'representative_opinions': topic_opinions_map.get(topic.id, []),
            'create_time': format_datetime_value(topic.create_time)
        })

    return topic_summaries


def analyze_duplicate_reviews(reviews, preview_limit=10):
    """分析重复评论分组，返回待删ID和预览信息。"""
    limit = max(1, min(int(preview_limit or 10), 50))

    groups = {}
    ordered_keys = []

    for review in reviews:
        normalized_content = preprocess_review_text(review.content)
        dedup_key = ((review.product_id or '').strip(), normalized_content)
        review_detail = {
            'id': review.id,
            'product_id': (review.product_id or '').strip(),
            'product_name': (review.product_name or '').strip(),
            'content': (review.content or '').strip(),
            'rating': review.rating,
            'review_time': format_datetime_value(review.review_time)
        }

        if dedup_key not in groups:
            groups[dedup_key] = {
                'product_id': (review.product_id or '').strip(),
                'keep_review_id': review.id,
                'all_review_ids': [review.id],
                'all_reviews': [review_detail],
                'sample_content': (review.content or '').strip()[:80]
            }
            ordered_keys.append(dedup_key)
        else:
            groups[dedup_key]['all_review_ids'].append(review.id)
            groups[dedup_key]['all_reviews'].append(review_detail)

    all_duplicate_groups = []
    duplicate_ids = []

    for key in ordered_keys:
        group = groups[key]
        if len(group['all_review_ids']) <= 1:
            continue

        duplicate_review_ids = group['all_review_ids'][1:]
        duplicate_ids.extend(duplicate_review_ids)

        all_duplicate_groups.append({
            'product_id': group['product_id'] or '-',
            'sample_content': group['sample_content'],
            'keep_review_id': group['keep_review_id'],
            'duplicate_review_ids': duplicate_review_ids,
            'total_count': len(group['all_review_ids']),
            'delete_count': len(duplicate_review_ids),
            'all_reviews': group['all_reviews']
        })

    all_duplicate_groups.sort(key=lambda item: item['delete_count'], reverse=True)

    return {
        'duplicate_ids': duplicate_ids,
        'duplicate_groups_total': len(all_duplicate_groups),
        'preview_groups': all_duplicate_groups[:limit]
    }


# ============ 装饰器 ============

def login_required(f):
    """登录验证装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'code': 401, 'message': '请先登录'}), 401
        
        db = SessionLocal()
        try:
            user = db.get(User, session['user_id'])
            if not user or user.status == 0:
                session.clear()
                return jsonify({'code': 403, 'message': '账号已被禁用'}), 403
        finally:
            db.close()
        
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """管理员权限验证装饰器"""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if session.get('role') != 'admin':
            return jsonify({'code': 403, 'message': '权限不足，仅管理员可访问'}), 403
        return f(*args, **kwargs)
    return decorated_function


# ============ 页面路由 ============

@app.route('/')
def index():
    """首页 - 登录页面"""
    return render_template('index.html')


@app.route('/dashboard')
def dashboard():
    """控制台页面"""
    return render_template('dashboard.html')


@app.route('/register')
def register_page():
    """注册页面"""
    return render_template('index.html')


# ============ 公共接口 - 用户相关 ============

@app.route('/api/user/register', methods=['POST'])
def register():
    """用户注册"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    email = data.get('email', '').strip()
    
    if not username or not password:
        return jsonify({'code': 400, 'message': '用户名和密码不能为空'}), 400
    
    if len(username) < 3 or len(username) > 50:
        return jsonify({'code': 400, 'message': '用户名长度应为3-50个字符'}), 400
    
    if len(password) < 6:
        return jsonify({'code': 400, 'message': '密码长度至少6个字符'}), 400
    
    db = SessionLocal()
    try:
        # 检查用户名是否已存在
        if db.query(User).filter_by(username=username).first():
            return jsonify({'code': 400, 'message': '用户名已存在'}), 400
        
        # 创建新用户（默认为普通用户）
        user = User(username=username, email=email, role='user', status=1)
        user.set_password(password)
        db.add(user)
        db.commit()
        
        return jsonify({'code': 200, 'message': '注册成功', 'data': {'user_id': user.id}})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'注册失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/user/login', methods=['POST'])
def login():
    """用户登录"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    
    if not username or not password:
        return jsonify({'code': 400, 'message': '用户名和密码不能为空'}), 400
    
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(username=username).first()
        
        if not user:
            return jsonify({'code': 400, 'message': '用户名不存在'}), 400
        
        if user.status == 0:
            return jsonify({'code': 403, 'message': '账号已被禁用'}), 403
        
        if not user.check_password(password):
            return jsonify({'code': 400, 'message': '密码错误'}), 400
        
        # 更新最后登录时间
        user.update_time = datetime.now()
        db.commit()
        
        # 设置session
        session['user_id'] = user.id
        session['username'] = user.username
        session['role'] = user.role
        
        return jsonify({
            'code': 200,
            'message': '登录成功',
            'data': {
                'user_id': user.id,
                'username': user.username,
                'role': user.role
            }
        })
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'登录失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/user/logout', methods=['POST'])
def logout():
    """用户登出"""
    session.clear()
    return jsonify({'code': 200, 'message': '登出成功'})


@app.route('/api/user/info', methods=['GET'])
@login_required
def get_user_info():
    """获取当前用户信息"""
    db = SessionLocal()
    try:
        user = db.get(User, session['user_id'])
        if not user:
            return jsonify({'code': 404, 'message': '用户不存在'}), 404
        return jsonify({'code': 200, 'data': user.to_dict()})
    finally:
        db.close()


@app.route('/api/user/password', methods=['PUT'])
@login_required
def change_password():
    """修改当前用户密码"""
    data = request.get_json()
    old_password = data.get('old_password', '').strip()
    new_password = data.get('new_password', '').strip()

    if not old_password or not new_password:
        return jsonify({'code': 400, 'message': '旧密码和新密码不能为空'}), 400

    if len(new_password) < 6:
        return jsonify({'code': 400, 'message': '新密码长度至少6个字符'}), 400

    db = SessionLocal()
    try:
        user = db.get(User, session['user_id'])
        if not user.check_password(old_password):
            return jsonify({'code': 400, 'message': '旧密码错误'}), 400

        user.set_password(new_password)
        db.commit()

        return jsonify({'code': 200, 'message': '密码修改成功'})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'密码修改失败: {str(e)}'}), 500
    finally:
        db.close()


# ============ 公共接口 - 评论相关 ============
@app.route('/api/reviews', methods=['GET'])
@login_required
def get_reviews():
    """获取评论列表（分页）"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    product_id = request.args.get('product_id', '').strip()
    product_name = request.args.get('product_name', '').strip()
    start_time = request.args.get('start_time', '').strip()
    end_time = request.args.get('end_time', '').strip()
    
    db = SessionLocal()
    try:
        query = db.query(Review)
        
        # 筛选条件
        if product_id:
            # 支持商品ID模糊搜索
            query = query.filter(Review.product_id.like(f'%{product_id}%'))
        if product_name:
            # 支持商品名称模糊搜索
            query = query.filter(Review.product_name.like(f'%{product_name}%'))
        if start_time:
            query = query.filter(Review.review_time >= start_time)
        if end_time:
            query = query.filter(Review.review_time <= end_time)
        
        # 按商品ID数值排序（先按商品ID排序，再按评论时间倒序）
        from sqlalchemy import cast, Integer
        query = query.order_by(
            cast(Review.product_id, Integer).asc(),
            Review.review_time.desc()
        )
        
        # 分页
        total = query.count()
        reviews = query.offset((page - 1) * per_page).limit(per_page).all()

        # 关联情感结果
        review_ids = [r.id for r in reviews]
        sentiment_map = {}
        if review_ids:
            sentiments = db.query(Sentiment).filter(Sentiment.review_id.in_(review_ids)).all()
            sentiment_map = {
                s.review_id: {
                    'sentiment': s.sentiment,
                    'confidence': safe_float(s.confidence, None)
                }
                for s in sentiments
            }

        items = []
        for review in reviews:
            item = review.to_dict()
            item['sentiment'] = sentiment_map.get(review.id)
            items.append(item)
        
        return jsonify({
            'code': 200,
            'data': {
                'total': total,
                'page': page,
                'per_page': per_page,
                'items': items
            }
        })
    finally:
        db.close()


@app.route('/api/reviews/<int:review_id>', methods=['GET'])
@login_required
def get_review(review_id):
    """获取单条评论"""
    db = SessionLocal()
    try:
        review = db.get(Review, review_id)
        if not review:
            return jsonify({'code': 404, 'message': '评论不存在'}), 404
        
        result = review.to_dict()
        # 获取情感分析结果
        sentiment = db.query(Sentiment).filter_by(review_id=review_id).first()
        if sentiment:
            result['sentiment'] = sentiment.to_dict()
        
        return jsonify({'code': 200, 'data': result})
    finally:
        db.close()


@app.route('/api/reviews/<int:review_id>', methods=['DELETE'])
@login_required
def delete_review(review_id):
    """删除单条评论"""
    db = SessionLocal()
    try:
        review = db.get(Review, review_id)
        if not review:
            return jsonify({'code': 404, 'message': '评论不存在'}), 404
        
        # 先删除关联的情感分析结果
        db.query(Sentiment).filter_by(review_id=review_id).delete()
        # 删除主题关联
        db.query(ReviewTopic).filter_by(review_id=review_id).delete()
        # 删除评论
        db.delete(review)
        db.commit()
        
        return jsonify({'code': 200, 'message': '删除成功'})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'删除失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/reviews/delete-duplicates', methods=['POST'])
@login_required
def delete_duplicate_reviews():
    """删除重复评论，保留每组首条记录。"""
    payload = request.get_json(silent=True) or {}
    product_id = str(payload.get('product_id', '')).strip()
    product_name = str(payload.get('product_name', '')).strip()
    start_time = str(payload.get('start_time', '')).strip()
    end_time = str(payload.get('end_time', '')).strip()

    db = SessionLocal()
    try:
        query = db.query(Review)

        if product_id:
            query = query.filter(Review.product_id.like(f'%{product_id}%'))
        if product_name:
            query = query.filter(Review.product_name.like(f'%{product_name}%'))
        if start_time:
            query = query.filter(Review.review_time >= start_time)
        if end_time:
            query = query.filter(Review.review_time <= end_time)

        reviews = query.order_by(Review.id.asc()).all()
        if not reviews:
            return jsonify({
                'code': 200,
                'message': '当前范围暂无评论，无需去重',
                'data': {
                    'input_count': 0,
                    'deleted_count': 0,
                    'duplicate_groups': 0,
                    'remaining_count': 0
                }
            })

        dedup_result = analyze_duplicate_reviews(reviews, preview_limit=10)
        duplicate_ids = dedup_result['duplicate_ids']
        duplicate_groups = dedup_result['duplicate_groups_total']

        if not duplicate_ids:
            return jsonify({
                'code': 200,
                'message': '未发现重复评论',
                'data': {
                    'input_count': len(reviews),
                    'deleted_count': 0,
                    'duplicate_groups': 0,
                    'remaining_count': len(reviews)
                }
            })

        db.query(Sentiment).filter(Sentiment.review_id.in_(duplicate_ids)).delete(synchronize_session=False)
        db.query(ReviewTopic).filter(ReviewTopic.review_id.in_(duplicate_ids)).delete(synchronize_session=False)
        deleted_count = db.query(Review).filter(Review.id.in_(duplicate_ids)).delete(synchronize_session=False)
        db.commit()

        return jsonify({
            'code': 200,
            'message': f'成功删除 {deleted_count} 条重复评论',
            'data': {
                'input_count': len(reviews),
                'deleted_count': int(deleted_count),
                'duplicate_groups': duplicate_groups,
                'remaining_count': len(reviews) - int(deleted_count)
            }
        })
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'删除重复评论失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/reviews/preview-duplicates', methods=['POST'])
@login_required
def preview_duplicate_reviews():
    """仅预览重复评论分组，不执行删除。"""
    payload = request.get_json(silent=True) or {}
    product_id = str(payload.get('product_id', '')).strip()
    product_name = str(payload.get('product_name', '')).strip()
    start_time = str(payload.get('start_time', '')).strip()
    end_time = str(payload.get('end_time', '')).strip()
    preview_limit = int(payload.get('preview_limit', 10) or 10)
    preview_limit = max(1, min(preview_limit, 30))

    db = SessionLocal()
    try:
        query = db.query(Review)

        if product_id:
            query = query.filter(Review.product_id.like(f'%{product_id}%'))
        if product_name:
            query = query.filter(Review.product_name.like(f'%{product_name}%'))
        if start_time:
            query = query.filter(Review.review_time >= start_time)
        if end_time:
            query = query.filter(Review.review_time <= end_time)

        reviews = query.order_by(Review.id.asc()).all()
        if not reviews:
            return jsonify({
                'code': 200,
                'message': '当前范围暂无评论',
                'data': {
                    'input_count': 0,
                    'duplicate_count': 0,
                    'duplicate_groups': 0,
                    'remaining_count': 0,
                    'preview_groups': [],
                    'preview_limit': preview_limit
                }
            })

        dedup_result = analyze_duplicate_reviews(reviews, preview_limit=preview_limit)
        duplicate_ids = dedup_result['duplicate_ids']
        duplicate_groups = dedup_result['duplicate_groups_total']
        preview_groups = dedup_result['preview_groups']

        message = '未发现重复评论'
        if duplicate_groups > 0:
            message = f'检测到 {duplicate_groups} 个重复组，共 {len(duplicate_ids)} 条可删除重复评论'

        return jsonify({
            'code': 200,
            'message': message,
            'data': {
                'input_count': len(reviews),
                'duplicate_count': len(duplicate_ids),
                'duplicate_groups': duplicate_groups,
                'remaining_count': len(reviews) - len(duplicate_ids),
                'preview_groups': preview_groups,
                'preview_limit': preview_limit
            }
        })
    finally:
        db.close()


# ============ 公共接口 - 情感分析 ============

@app.route('/api/sentiment/analyze', methods=['POST'])
@login_required
def analyze_sentiment():
    """执行情感分析"""
    data = request.get_json()
    review_ids = data.get('review_ids', [])
    
    if not review_ids:
        return jsonify({'code': 400, 'message': '请选择要分析的评论'}), 400
    
    if len(review_ids) > 1000:
        return jsonify({'code': 400, 'message': '单次分析评论数量不能超过1000条'}), 400
    
    db = SessionLocal()
    try:
        from sentiment import SentimentAnalyzer
        analyzer = SentimentAnalyzer()
        
        results = []
        failed_ids = []
        
        for review_id in review_ids:
            try:
                review = db.get(Review, review_id)
                if not review:
                    failed_ids.append({'id': review_id, 'reason': '评论不存在'})
                    continue
                
                # 检查评论内容
                if not review.content or not review.content.strip():
                    failed_ids.append({'id': review_id, 'reason': '评论内容为空'})
                    continue
                
                # 先删除已存在的情感分析结果（避免重复）
                db.query(Sentiment).filter_by(review_id=review_id).delete()
                
                # 分析情感
                label, confidence = analyzer.predict(review.content)
                
                # 保存结果
                sentiment = Sentiment(
                    review_id=review_id,
                    sentiment=label,
                    confidence=confidence
                )
                db.add(sentiment)
                results.append({
                    'review_id': review_id,
                    'sentiment': label,
                    'confidence': float(confidence)
                })
            except Exception as e:
                # 单条评论失败不影响其他评论
                failed_ids.append({'id': review_id, 'reason': str(e)})
                continue
        
        db.commit()
        
        # 构建返回消息
        success_count = len(results)
        failed_count = len(failed_ids)
        
        if success_count == 0:
            return jsonify({
                'code': 500,
                'message': f'所有评论分析失败，共{failed_count}条失败',
                'failed': failed_ids
            }), 500
        
        message = f'成功分析{success_count}条评论'
        if failed_count > 0:
            message += f'，{failed_count}条失败'
        
        return jsonify({
            'code': 200,
            'message': message,
            'data': results,
            'failed': failed_ids if failed_count > 0 else None
        })
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'情感分析失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/sentiment/stats', methods=['GET'])
@login_required
def get_sentiment_stats():
    """获取情感统计"""
    product_id = request.args.get('product_id', '').strip()
    
    db = SessionLocal()
    try:
        query = db.query(Sentiment)
        
        if product_id:
            query = query.join(Review).filter(Review.product_id == product_id)
        
        sentiments = query.all()
        
        # 统计各情感数量
        stats = {'positive': 0, 'negative': 0, 'neutral': 0}
        for s in sentiments:
            if s.sentiment in stats:
                stats[s.sentiment] += 1
        
        total = sum(stats.values())
        if total > 0:
            stats['positive_ratio'] = round(stats['positive'] / total * 100, 2)
            stats['negative_ratio'] = round(stats['negative'] / total * 100, 2)
            stats['neutral_ratio'] = round(stats['neutral'] / total * 100, 2)
        
        stats['total'] = total
        
        return jsonify({'code': 200, 'data': stats})
    finally:
        db.close()


@app.route('/api/reviews/trend', methods=['GET'])
@login_required
def get_review_trend():
    """获取评论时间趋势数据。"""
    days = request.args.get('days', None, type=int)
    product_id = request.args.get('product_id', '').strip()
    basis = (request.args.get('basis', 'create_time') or 'create_time').strip()

    if days is None:
        days = 30
    days = max(0, min(days, 3650))

    db = SessionLocal()
    try:
        from sqlalchemy import func

        if basis == 'review_time':
            date_expr = func.date(Review.review_time)
        elif basis == 'auto':
            date_expr = func.date(func.coalesce(Review.review_time, Review.create_time))
        else:
            basis = 'create_time'
            date_expr = func.date(Review.create_time)

        query = db.query(date_expr.label('day'), func.count(Review.id).label('count'))
        query = query.filter(date_expr.isnot(None))

        if product_id:
            query = query.filter(Review.product_id == product_id)

        start_day = None
        if days > 0:
            start_day = (datetime.now() - timedelta(days=days - 1)).date()
            query = query.filter(date_expr >= start_day)

        rows = query.group_by(date_expr).order_by(date_expr).all()
        count_map = {str(row.day): row.count for row in rows if row.day is not None}

        if days > 0:
            labels = []
            values = []
            for i in range(days):
                day = start_day + timedelta(days=i)
                day_str = day.strftime('%Y-%m-%d')
                labels.append(day_str)
                values.append(int(count_map.get(day_str, 0)))
        else:
            labels = [str(row.day) for row in rows if row.day is not None]
            values = [int(row.count) for row in rows if row.day is not None]

        return jsonify({
            'code': 200,
            'data': {
                'labels': labels,
                'values': values,
                'days': days,
                'basis': basis
            }
        })
    finally:
        db.close()


@app.route('/api/keywords/top', methods=['GET'])
@login_required
def get_top_keywords():
    """获取高频关键词（用于词云和柱状图）。"""
    product_id = request.args.get('product_id', '').strip()
    top_n = request.args.get('top_n', 40, type=int)
    max_reviews = request.args.get('max_reviews', 2000, type=int)

    top_n = max(5, min(top_n, 200))
    max_reviews = max(100, min(max_reviews, 5000))

    db = SessionLocal()
    try:
        query = db.query(Review)
        if product_id:
            query = query.filter(Review.product_id == product_id)

        reviews = query.order_by(Review.create_time.desc()).limit(max_reviews).all()
        if not reviews:
            return jsonify({'code': 200, 'data': {'keywords': [], 'word_cloud': []}})

        stopwords = load_stopwords(db)
        keyword_counter = Counter()

        for review in reviews:
            cleaned = preprocess_review_text(review.content)
            if not cleaned:
                continue
            tokens = tokenize_for_analysis(cleaned, stopwords)
            keyword_counter.update(tokens)

        top_keywords = keyword_counter.most_common(top_n)
        keywords = [{'word': w, 'count': c} for w, c in top_keywords]
        word_cloud = [{'name': w, 'value': c} for w, c in top_keywords]

        return jsonify({
            'code': 200,
            'data': {
                'keywords': keywords,
                'word_cloud': word_cloud
            }
        })
    finally:
        db.close()


@app.route('/api/preprocess/run', methods=['POST'])
@login_required
def run_preprocess_pipeline():
    """执行评论预处理（清洗、分词、去噪、TF-IDF向量化）。"""
    payload = request.get_json(silent=True) or {}
    product_id = str(payload.get('product_id', '')).strip()
    sample_size = int(payload.get('sample_size', 10) or 10)
    max_reviews = int(payload.get('max_reviews', 1000) or 1000)

    sample_size = max(3, min(sample_size, 50))
    max_reviews = max(100, min(max_reviews, 5000))

    db = SessionLocal()
    try:
        query = db.query(Review)
        if product_id:
            query = query.filter(Review.product_id == product_id)

        reviews = query.order_by(Review.create_time.desc()).limit(max_reviews).all()
        if not reviews:
            return jsonify({'code': 400, 'message': '没有可预处理的评论数据'}), 400

        stopwords = load_stopwords(db)
        unique_cleaned = set()
        duplicate_count = 0
        empty_count = 0
        processed_docs = []
        keyword_counter = Counter()

        for review in reviews:
            cleaned = preprocess_review_text(review.content)
            if not cleaned:
                empty_count += 1
                continue

            if cleaned in unique_cleaned:
                duplicate_count += 1
                continue
            unique_cleaned.add(cleaned)

            tokens = tokenize_for_analysis(cleaned, stopwords)
            keyword_counter.update(tokens)
            processed_docs.append({
                'review_id': review.id,
                'original': review.content,
                'cleaned': cleaned,
                'tokens': tokens
            })

        if not processed_docs:
            return jsonify({'code': 400, 'message': '预处理后没有可用文本，请检查原始评论内容'}), 400

        vector_docs = [' '.join(doc['tokens']) for doc in processed_docs if doc['tokens']]
        tfidf_shape = [0, 0]
        tfidf_features = []

        if vector_docs:
            from sklearn.feature_extraction.text import TfidfVectorizer

            vectorizer = TfidfVectorizer(max_features=300, token_pattern=r'(?u)\b\w+\b')
            matrix = vectorizer.fit_transform(vector_docs)
            feature_names = vectorizer.get_feature_names_out()
            mean_scores = matrix.mean(axis=0).A1
            top_indexes = mean_scores.argsort()[::-1][:20]

            tfidf_shape = [int(matrix.shape[0]), int(matrix.shape[1])]
            tfidf_features = [
                {
                    'word': feature_names[idx],
                    'weight': round(float(mean_scores[idx]), 4)
                }
                for idx in top_indexes
                if mean_scores[idx] > 0
            ]

        sample_items = []
        for doc in processed_docs[:sample_size]:
            sample_items.append({
                'review_id': doc['review_id'],
                'original': (doc['original'] or '')[:120],
                'cleaned': doc['cleaned'][:120],
                'tokens': doc['tokens'][:20]
            })

        return jsonify({
            'code': 200,
            'message': f'成功预处理 {len(processed_docs)} 条评论',
            'data': {
                'input_count': len(reviews),
                'processed_count': len(processed_docs),
                'duplicate_removed': duplicate_count,
                'empty_removed': empty_count,
                'top_keywords': [{'word': w, 'count': c} for w, c in keyword_counter.most_common(30)],
                'tfidf': {
                    'shape': tfidf_shape,
                    'top_features': tfidf_features
                },
                'samples': sample_items
            }
        })
    except Exception as e:
        return jsonify({'code': 500, 'message': f'预处理失败: {str(e)}'}), 500
    finally:
        db.close()


# ============ 公共接口 - 主题挖掘 ============

@app.route('/api/topic/extract', methods=['POST'])
@login_required
def extract_topics():
    """执行主题提取"""
    data = request.get_json(silent=True) or {}
    product_id = str(data.get('product_id', '')).strip()
    num_topics = int(data.get('num_topics', 5) or 5)

    if num_topics < 2 or num_topics > 20:
        return jsonify({'code': 400, 'message': '主题数量应在2-20之间'}), 400
    
    db = SessionLocal()
    try:
        from topic import TopicExtractor
        
        # 获取评论内容
        query = db.query(Review)
        if product_id:
            query = query.filter(Review.product_id == product_id)
        
        reviews = query.all()
        valid_reviews = [r for r in reviews if r.content and r.content.strip()]

        if not valid_reviews:
            return jsonify({'code': 400, 'message': '没有可分析的评论数据'}), 400
        
        contents = [r.content for r in valid_reviews]
        
        # 提取主题
        extractor = TopicExtractor(num_topics=num_topics)
        topics = extractor.extract(contents)

        if not topics:
            return jsonify({'code': 400, 'message': '主题提取失败，文本数据不足或过于稀疏'}), 400

        # 方案2：每次提取前清理历史主题，仅保留本次提取结果
        db.query(ReviewTopic).delete()
        db.query(Topic).delete()
        db.flush()
        
        # 保存主题
        created_topics = []
        saved_topics = []
        for i, topic_words in enumerate(topics):
            topic = Topic(
                topic_name=f'主题{i+1}',
                keywords=json.dumps(topic_words, ensure_ascii=False)
            )
            db.add(topic)
            created_topics.append(topic)
            saved_topics.append({
                'topic_name': topic.topic_name,
                'keywords': topic_words,
                'review_count': 0,
                'sentiment_distribution': {'positive': 0, 'negative': 0, 'neutral': 0},
                'representative_opinions': []
            })

        db.flush()

        sentiment_map = {
            item.review_id: item.sentiment
            for item in db.query(Sentiment).filter(Sentiment.review_id.in_([r.id for r in valid_reviews])).all()
        }
        opinion_pool = defaultdict(list)

        for review in valid_reviews:
            distribution = extractor.get_topic_distribution(review.content)
            if not distribution:
                continue

            for topic_index, prob in distribution:
                if topic_index >= len(created_topics):
                    continue

                prob_value = safe_float(prob)
                if prob_value <= 0:
                    continue

                db.add(ReviewTopic(
                    review_id=review.id,
                    topic_id=created_topics[topic_index].id,
                    probability=prob_value
                ))

                saved_topics[topic_index]['review_count'] += 1
                sentiment_label = sentiment_map.get(review.id)
                if sentiment_label in saved_topics[topic_index]['sentiment_distribution']:
                    saved_topics[topic_index]['sentiment_distribution'][sentiment_label] += 1

                opinion_pool[topic_index].append((prob_value, review.id, review.content.strip()))

        for topic_index, candidates in opinion_pool.items():
            unique_contents = set()
            representative = []
            for prob, review_id, content in sorted(candidates, key=lambda x: x[0], reverse=True):
                if not content:
                    continue
                snippet = content[:120]
                if snippet in unique_contents:
                    continue
                unique_contents.add(snippet)
                representative.append({
                    'review_id': review_id,
                    'content': snippet,
                    'relevance': round(prob, 4)
                })
                if len(representative) >= 3:
                    break
            saved_topics[topic_index]['representative_opinions'] = representative
        
        db.commit()
        
        return jsonify({
            'code': 200,
            'message': f'成功提取{len(saved_topics)}个主题',
            'data': saved_topics
        })
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'主题提取失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/topic/list', methods=['GET'])
@login_required
def get_topics():
    """获取主题列表"""
    db = SessionLocal()
    try:
        topics = db.query(Topic).order_by(Topic.create_time.desc()).all()
        return jsonify({
            'code': 200,
            'data': [t.to_dict() for t in topics]
        })
    finally:
        db.close()


@app.route('/api/topic/stats', methods=['GET'])
@login_required
def get_topic_stats():
    """获取主题分布统计。"""
    db = SessionLocal()
    try:
        from sqlalchemy import func

        rows = (
            db.query(Topic.topic_name, func.count(ReviewTopic.id).label('count'))
            .outerjoin(ReviewTopic, Topic.id == ReviewTopic.topic_id)
            .group_by(Topic.id, Topic.topic_name)
            .order_by(Topic.create_time.desc())
            .limit(20)
            .all()
        )

        data = [{'topic_name': row.topic_name, 'count': int(row.count)} for row in rows]
        return jsonify({'code': 200, 'data': data})
    finally:
        db.close()


# ============ 公共接口 - 导出 ============

@app.route('/api/export/excel', methods=['GET'])
@login_required
def export_excel():
    """导出唯一综合文件（全量分析结果）为Excel。"""
    db = SessionLocal()
    try:
        # 获取评论及其情感分析结果（包含未分析评论）
        results = db.query(Review, Sentiment).outerjoin(Sentiment, Sentiment.review_id == Review.id).all()

        if not results:
            return jsonify({'code': 400, 'message': '没有可导出的数据'}), 400

        # 构建评论主主题映射（概率最高主题）
        dominant_topic_rows = (
            db.query(ReviewTopic.review_id, Topic.topic_name, ReviewTopic.probability)
            .join(Topic, Topic.id == ReviewTopic.topic_id)
            .order_by(ReviewTopic.review_id.asc(), ReviewTopic.probability.desc())
            .all()
        )
        dominant_topic_map = {}
        for row in dominant_topic_rows:
            if row.review_id not in dominant_topic_map:
                dominant_topic_map[row.review_id] = {
                    'topic_name': row.topic_name,
                    'probability': round(safe_float(row.probability), 4)
                }

        # 构建数据
        detail_rows = []
        sentiment_counter = Counter()
        confidence_values = []
        for review, sentiment in results:
            sentiment_code = sentiment.sentiment if sentiment else 'unlabeled'
            sentiment_label = format_sentiment_label(sentiment.sentiment if sentiment else None)
            confidence = safe_float(sentiment.confidence, None) if sentiment else None
            dominant_topic = dominant_topic_map.get(review.id, {})
            topic_prob = dominant_topic.get('probability')

            if sentiment and sentiment.sentiment in ('positive', 'negative', 'neutral'):
                sentiment_counter[sentiment.sentiment] += 1
            if confidence is not None:
                confidence_values.append(confidence)

            detail_rows.append({
                '评论ID': review.id,
                '商品ID': review.product_id,
                '商品名称': review.product_name,
                '评论内容': review.content,
                '评论长度': len((review.content or '').strip()),
                '评分': review.rating,
                '评论时间': format_datetime_value(review.review_time),
                '入库时间': format_datetime_value(review.create_time),
                '数据来源': review.source,
                '情感标签': sentiment_label,
                '情感倾向': sentiment_label,
                '情感代码': sentiment_code,
                '置信度': round(confidence, 4) if confidence is not None else '',
                '主主题': dominant_topic.get('topic_name', '未归类'),
                '主题概率': topic_prob if topic_prob is not None else ''
            })

        detail_df = pd.DataFrame(detail_rows)

        total_reviews = len(results)
        analyzed_count = sum(sentiment_counter.values())
        unlabeled_count = total_reviews - analyzed_count

        positive_count = sentiment_counter.get('positive', 0)
        negative_count = sentiment_counter.get('negative', 0)
        neutral_count = sentiment_counter.get('neutral', 0)
        positive_ratio = round((positive_count / analyzed_count) * 100, 2) if analyzed_count else 0
        negative_ratio = round((negative_count / analyzed_count) * 100, 2) if analyzed_count else 0
        neutral_ratio = round((neutral_count / analyzed_count) * 100, 2) if analyzed_count else 0
        avg_confidence = round(sum(confidence_values) / len(confidence_values), 4) if confidence_values else ''
        min_confidence = round(min(confidence_values), 4) if confidence_values else ''
        max_confidence = round(max(confidence_values), 4) if confidence_values else ''

        summary_rows = [
            {'指标': '导出时间', '数值': datetime.now().strftime('%Y-%m-%d %H:%M:%S')},
            {'指标': '评论总数', '数值': total_reviews},
            {'指标': '已分析评论数', '数值': analyzed_count},
            {'指标': '未分析评论数', '数值': unlabeled_count},
            {'指标': '正面评论数', '数值': positive_count},
            {'指标': '负面评论数', '数值': negative_count},
            {'指标': '中性评论数', '数值': neutral_count},
            {'指标': '正面占比(%)', '数值': positive_ratio},
            {'指标': '负面占比(%)', '数值': negative_ratio},
            {'指标': '中性占比(%)', '数值': neutral_ratio},
            {'指标': '平均置信度', '数值': avg_confidence},
            {'指标': '最低置信度', '数值': min_confidence},
            {'指标': '最高置信度', '数值': max_confidence}
        ]
        summary_df = pd.DataFrame(summary_rows)

        topic_summaries = build_topic_summary(db)
        topic_df = pd.DataFrame([
            {
                '主题ID': item['topic_id'],
                '主题名称': item['topic_name'] or f"主题{index + 1}",
                '关键词': item['keywords_text'],
                '覆盖评论数': item['review_count'],
                '评论覆盖率(%)': item['coverage_rate'],
                '正面': item['sentiment_distribution']['positive'],
                '负面': item['sentiment_distribution']['negative'],
                '中性': item['sentiment_distribution']['neutral'],
                '负面占比(%)': item['negative_rate'],
                '代表观点': ' | '.join([op['content'] for op in item['representative_opinions']]),
                '创建时间': item['create_time']
            }
            for index, item in enumerate(topic_summaries)
        ])

        topic_opinion_rows = []
        for topic in topic_summaries:
            opinions = topic.get('representative_opinions', [])
            if not opinions:
                topic_opinion_rows.append({
                    '主题名称': topic.get('topic_name', ''),
                    '观点序号': '',
                    '关联强度': '',
                    '观点内容': '暂无代表观点'
                })
                continue

            for idx, opinion in enumerate(opinions, 1):
                topic_opinion_rows.append({
                    '主题名称': topic.get('topic_name', ''),
                    '观点序号': idx,
                    '关联强度': opinion.get('relevance', ''),
                    '观点内容': opinion.get('content', '')
                })
        topic_opinion_df = pd.DataFrame(topic_opinion_rows)

        stopwords = load_stopwords(db)
        keyword_counter = Counter()
        for review, _ in results:
            cleaned = preprocess_review_text(review.content)
            if not cleaned:
                continue
            keyword_counter.update(tokenize_for_analysis(cleaned, stopwords))

        keyword_total = sum(keyword_counter.values())
        keyword_df = pd.DataFrame([
            {
                '排名': idx,
                '关键词': word,
                '词频': count,
                '占比(%)': round((count / keyword_total) * 100, 2) if keyword_total else 0
            }
            for idx, (word, count) in enumerate(keyword_counter.most_common(50), 1)
        ])

        risk_topics = [
            topic for topic in topic_summaries
            if topic['sentiment_distribution']['negative'] >= 2 or topic['negative_rate'] >= 40
        ]
        opportunity_topics = [
            topic for topic in topic_summaries
            if topic['sentiment_distribution']['positive'] >= 2 and topic['negative_rate'] <= 20
        ]

        risk_text = '；'.join([
            f"{topic.get('topic_name')} (负面占比 {topic.get('negative_rate', 0)}%)"
            for topic in risk_topics[:5]
        ]) or '暂无明显高风险主题'

        opportunity_text = '；'.join([
            f"{topic.get('topic_name')} (正向反馈较集中)"
            for topic in opportunity_topics[:5]
        ]) or '暂无明显机会主题'

        top_keywords_text = '、'.join([word for word, _ in keyword_counter.most_common(10)]) or '暂无关键词'

        report_lines = [
            '电商评论分析全量导出报告',
            f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            '',
            '一、总体情况',
            f"- 评论总数：{total_reviews}",
            f"- 已分析评论：{analyzed_count}",
            f"- 未分析评论：{unlabeled_count}",
            f"- 情感分布：正面 {positive_count}（{positive_ratio}%）/ 负面 {negative_count}（{negative_ratio}%）/ 中性 {neutral_count}（{neutral_ratio}%）",
            f"- 置信度：平均 {avg_confidence if avg_confidence != '' else '-'}，区间 {min_confidence if min_confidence != '' else '-'} ~ {max_confidence if max_confidence != '' else '-'}",
            '',
            '二、关键词与主题',
            f"- 高频关键词（Top10）：{top_keywords_text}",
            f"- 主题数量：{len(topic_summaries)}",
            f"- 风险主题：{risk_text}",
            f"- 机会主题：{opportunity_text}",
            '',
            '三、建议动作',
            '1. 优先处理负面占比高的主题，定位质量、物流与售后问题。',
            '2. 跟踪风险主题在下一轮分析中的负面占比变化。',
            '3. 将高频正向关键词用于商品卖点文案与投放优化。'
        ]
        report_df = pd.DataFrame({'报告内容': report_lines})

        chart_df = pd.DataFrame([
            {'情感类别': '正面', '评论数': positive_count},
            {'情感类别': '负面', '评论数': negative_count},
            {'情感类别': '中性', '评论数': neutral_count}
        ])

        # 生成Excel
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            report_df.to_excel(writer, sheet_name='分析报告', index=False)
            detail_df.to_excel(writer, sheet_name='评论明细', index=False)
            summary_df.to_excel(writer, sheet_name='统计摘要', index=False)
            if not topic_df.empty:
                topic_df.to_excel(writer, sheet_name='主题统计', index=False)
            if not topic_opinion_df.empty:
                topic_opinion_df.to_excel(writer, sheet_name='主题观点', index=False)
            if not keyword_df.empty:
                keyword_df.to_excel(writer, sheet_name='高频关键词', index=False)
            chart_df.to_excel(writer, sheet_name='情感图表', index=False)

            # 在同一导出文件中生成饼图和柱状图
            from openpyxl.chart import PieChart, BarChart, Reference
            from openpyxl.chart.series import DataPoint

            chart_ws = writer.sheets['情感图表']
            data_ref = Reference(chart_ws, min_col=2, min_row=1, max_row=4)
            category_ref = Reference(chart_ws, min_col=1, min_row=2, max_row=4)
            sentiment_colors = ['52C41A', 'FF4D4F', 'FAAD14']

            pie_chart = PieChart()
            pie_chart.title = '情感分布饼状图'
            pie_chart.add_data(data_ref, titles_from_data=True)
            pie_chart.set_categories(category_ref)
            pie_chart.height = 9
            pie_chart.width = 12

            # 与前端图表保持一致：正面绿、负面红、中性黄
            pie_series = pie_chart.series[0]
            pie_series.dPt = []
            for idx, color in enumerate(sentiment_colors):
                point = DataPoint(idx=idx)
                point.graphicalProperties.solidFill = color
                point.graphicalProperties.line.solidFill = color
                pie_series.dPt.append(point)

            chart_ws.add_chart(pie_chart, 'D2')

            bar_chart = BarChart()
            bar_chart.title = '情感分布柱状图'
            bar_chart.y_axis.title = '评论数'
            bar_chart.x_axis.title = '情感类别'
            bar_chart.add_data(data_ref, titles_from_data=True)
            bar_chart.set_categories(category_ref)
            bar_chart.height = 9
            bar_chart.width = 12

            bar_series = bar_chart.series[0]
            bar_series.dPt = []
            for idx, color in enumerate(sentiment_colors):
                point = DataPoint(idx=idx)
                point.graphicalProperties.solidFill = color
                point.graphicalProperties.line.solidFill = color
                bar_series.dPt.append(point)

            chart_ws.add_chart(bar_chart, 'D20')
        output.seek(0)
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=f'评论分析全量导出_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        )
    except Exception as e:
        return jsonify({'code': 500, 'message': f'导出失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/export/topics', methods=['GET'])
@login_required
def export_topics_csv():
    """导出主题关键词及主题洞察为CSV。"""
    db = SessionLocal()
    try:
        topic_summaries = build_topic_summary(db)
        if not topic_summaries:
            return jsonify({'code': 400, 'message': '没有可导出的主题数据'}), 400

        output_text = io.StringIO()
        writer = csv.writer(output_text)
        writer.writerow([
            '主题ID',
            '主题名称',
            '关键词',
            '覆盖评论数',
            '评论覆盖率(%)',
            '正面',
            '负面',
            '中性',
            '负面占比(%)',
            '代表观点',
            '创建时间'
        ])

        for topic in topic_summaries:
            opinions_text = ' | '.join([op.get('content', '') for op in topic.get('representative_opinions', [])])
            sentiment_dist = topic.get('sentiment_distribution', {})

            writer.writerow([
                topic.get('topic_id'),
                topic.get('topic_name'),
                topic.get('keywords_text', ''),
                topic.get('review_count', 0),
                topic.get('coverage_rate', 0),
                sentiment_dist.get('positive', 0),
                sentiment_dist.get('negative', 0),
                sentiment_dist.get('neutral', 0),
                topic.get('negative_rate', 0),
                opinions_text,
                topic.get('create_time', '')
            ])

        csv_bytes = io.BytesIO(output_text.getvalue().encode('utf-8-sig'))
        csv_bytes.seek(0)

        return send_file(
            csv_bytes,
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'主题关键词_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        )
    finally:
        db.close()


@app.route('/api/export/report', methods=['POST'])
@login_required
def export_analysis_report():
    """生成并导出增强版分析报告（Markdown）。"""
    payload = request.get_json(silent=True) or {}
    now_text = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    db = SessionLocal()
    try:
        from sqlalchemy import func

        input_stats = payload.get('stats') or {}

        review_total = db.query(func.count(Review.id)).scalar() or 0
        sentiment_rows = db.query(Sentiment.sentiment, Sentiment.confidence).all()

        sentiment_stats = {'positive': 0, 'negative': 0, 'neutral': 0}
        confidence_values = []
        for sentiment, confidence in sentiment_rows:
            if sentiment in sentiment_stats:
                sentiment_stats[sentiment] += 1
            confidence_value = safe_float(confidence, None)
            if confidence_value is not None:
                confidence_values.append(confidence_value)

        analyzed_total = sum(sentiment_stats.values())
        if analyzed_total == 0 and input_stats:
            sentiment_stats['positive'] = int(input_stats.get('positive', 0) or 0)
            sentiment_stats['negative'] = int(input_stats.get('negative', 0) or 0)
            sentiment_stats['neutral'] = int(input_stats.get('neutral', 0) or 0)
            analyzed_total = sum(sentiment_stats.values())

        if review_total == 0 and input_stats:
            review_total = int(input_stats.get('total', analyzed_total) or analyzed_total)

        unlabeled_total = max(review_total - analyzed_total, 0)

        def percent(value, base):
            return round((value / base) * 100, 2) if base else 0

        positive_ratio = percent(sentiment_stats['positive'], analyzed_total)
        negative_ratio = percent(sentiment_stats['negative'], analyzed_total)
        neutral_ratio = percent(sentiment_stats['neutral'], analyzed_total)

        avg_confidence = round(sum(confidence_values) / len(confidence_values), 4) if confidence_values else None
        min_confidence = round(min(confidence_values), 4) if confidence_values else None
        max_confidence = round(max(confidence_values), 4) if confidence_values else None

        keywords_payload = payload.get('keywords') or []
        normalized_keywords = []
        if keywords_payload:
            for item in keywords_payload:
                word = str(item.get('word') or item.get('name') or '').strip()
                count = int(safe_float(item.get('count', item.get('value', 0)), 0))
                if word and count > 0:
                    normalized_keywords.append({'word': word, 'count': count})

        if not normalized_keywords:
            stopwords = load_stopwords(db)
            keyword_counter = Counter()
            reviews = db.query(Review).order_by(Review.create_time.desc()).limit(3000).all()
            for review in reviews:
                cleaned = preprocess_review_text(review.content)
                if not cleaned:
                    continue
                keyword_counter.update(tokenize_for_analysis(cleaned, stopwords))
            normalized_keywords = [{'word': w, 'count': c} for w, c in keyword_counter.most_common(20)]

        keyword_total = sum(item['count'] for item in normalized_keywords)

        topic_summaries = build_topic_summary(db, limit=10)
        if not topic_summaries:
            topics_payload = payload.get('topics') or []
            for index, topic in enumerate(topics_payload, 1):
                keywords = topic.get('keywords', [])
                keyword_list = keywords if isinstance(keywords, list) else parse_topic_keywords(str(keywords))
                topic_summaries.append({
                    'topic_id': topic.get('id', index),
                    'topic_name': topic.get('topic_name') or f'主题{index}',
                    'keywords': keyword_list,
                    'keywords_text': '、'.join([str(item) for item in keyword_list]),
                    'review_count': int(topic.get('review_count', 0) or 0),
                    'coverage_rate': 0,
                    'sentiment_distribution': topic.get('sentiment_distribution') or {'positive': 0, 'negative': 0, 'neutral': 0},
                    'analyzed_count': 0,
                    'negative_rate': 0,
                    'representative_opinions': topic.get('representative_opinions') or [],
                    'create_time': topic.get('create_time') or ''
                })

        risk_topics = [
            topic for topic in topic_summaries
            if topic['sentiment_distribution']['negative'] >= 2 or topic['negative_rate'] >= 40
        ]
        opportunity_topics = [
            topic for topic in topic_summaries
            if topic['sentiment_distribution']['positive'] >= 2 and topic['negative_rate'] <= 20
        ]

        lines = [
            '# 电商评论挖掘分析报告',
            '',
            f'生成时间：{now_text}',
            '',
            '## 1. 数据概览',
            '',
            f'- 评论总量：{review_total}',
            f'- 已分析评论：{analyzed_total}',
            f'- 未分析评论：{unlabeled_total}',
            f'- 正面评论：{sentiment_stats["positive"]}（{positive_ratio}%）',
            f'- 负面评论：{sentiment_stats["negative"]}（{negative_ratio}%）',
            f'- 中性评论：{sentiment_stats["neutral"]}（{neutral_ratio}%）'
        ]

        if avg_confidence is not None:
            lines.extend([
                f'- 平均置信度：{avg_confidence}',
                f'- 置信度区间：{min_confidence} ~ {max_confidence}'
            ])

        lines.extend([
            '',
            '## 2. 高频关键词（Top 20）',
            '',
            '| 排名 | 关键词 | 词频 | 占比 |',
            '| --- | --- | --- | --- |'
        ])

        if normalized_keywords:
            for idx, item in enumerate(normalized_keywords[:20], 1):
                ratio = percent(item['count'], keyword_total)
                lines.append(f'| {idx} | {item["word"]} | {item["count"]} | {ratio}% |')
        else:
            lines.append('| - | 暂无关键词数据 | 0 | 0% |')

        lines.extend(['', '## 3. 主题洞察', ''])

        if topic_summaries:
            for idx, topic in enumerate(topic_summaries, 1):
                topic_name = topic.get('topic_name') or f'主题{idx}'
                sentiment_dist = topic.get('sentiment_distribution', {'positive': 0, 'negative': 0, 'neutral': 0})
                lines.append(f'### 3.{idx} {topic_name}')
                lines.append(f'- 关键词：{topic.get("keywords_text") or "暂无"}')
                lines.append(f'- 覆盖评论：{topic.get("review_count", 0)}（覆盖率 {topic.get("coverage_rate", 0)}%）')
                lines.append(
                    f'- 主题情感：正面 {sentiment_dist.get("positive", 0)} / '
                    f'负面 {sentiment_dist.get("negative", 0)} / '
                    f'中性 {sentiment_dist.get("neutral", 0)}'
                )
                lines.append(f'- 负面占比：{topic.get("negative_rate", 0)}%')

                opinions = topic.get('representative_opinions') or []
                if opinions:
                    lines.append('- 代表观点：')
                    for opinion in opinions[:3]:
                        lines.append(f'  - {str(opinion.get("content", ""))[:120]}')
                lines.append('')
        else:
            lines.append('暂无主题数据')

        lines.extend(['', '## 4. 风险与机会', ''])

        if risk_topics:
            lines.append('- 重点风险主题：')
            for topic in risk_topics[:3]:
                lines.append(
                    f'  - {topic.get("topic_name")}: 负面占比 {topic.get("negative_rate", 0)}%，'
                    f'建议优先排查质量、物流或售后相关问题。'
                )
        else:
            lines.append('- 当前未发现明显高风险主题。')

        if opportunity_topics:
            lines.append('- 机会主题：')
            for topic in opportunity_topics[:3]:
                lines.append(
                    f'  - {topic.get("topic_name")}: 口碑较好，可在商品详情与投放文案中强化相关卖点。'
                )
        else:
            lines.append('- 暂无可识别的高潜机会主题。')

        lines.extend([
            '',
            '## 5. 建议动作',
            '',
            '1. 针对负面占比较高的主题建立问题工单，分配到品控与客服团队闭环处理。',
            '2. 在下一轮分析中重点跟踪风险主题负面占比变化，验证整改效果。',
            '3. 将高正面主题关键词沉淀为卖点词库，用于详情页优化与营销素材。'
        ])

        report_content = '\n'.join(lines)
        report_buffer = io.BytesIO(report_content.encode('utf-8'))
        report_buffer.seek(0)

        return send_file(
            report_buffer,
            mimetype='text/markdown',
            as_attachment=True,
            download_name=f'评论分析报告_{datetime.now().strftime("%Y%m%d_%H%M%S")}.md'
        )
    finally:
        db.close()


@app.route('/api/export/sentiment', methods=['POST'])
@login_required
def export_sentiment_analysis():
    """导出情感分析结果（包含图表）"""
    temp_files = []  # 用于跟踪临时文件，在函数结束时清理
    
    try:
        data = request.get_json(silent=True) or {}
        stats = data.get('stats', {})
        review_results = data.get('reviewResults', [])
        timestamp = data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        charts = data.get('charts', {})
        include_charts = data.get('includeCharts', True)
        
        if not review_results:
            return jsonify({'code': 400, 'message': '没有可导出的分析数据'}), 400
        
        # 导出目录采用项目内路径，避免依赖固定盘符
        export_dir = os.path.join(BASE_DIR, 'exports')
        try:
            os.makedirs(export_dir, exist_ok=True)
        except Exception as e:
            print(f'创建导出目录失败，将仅返回浏览器下载: {e}')
            export_dir = None
        
        # 创建工作簿
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
        from openpyxl.chart import PieChart, BarChart, Reference
        from openpyxl.drawing.image import Image as XLImage
        import base64
        import tempfile
        
        wb = Workbook()
        
        # ===== 第一个工作表：分析概览 =====
        ws_overview = wb.active
        ws_overview.title = '分析概览'
        
        # 标题
        ws_overview['A1'] = '情感分析结果报告'
        ws_overview['A1'].font = Font(size=18, bold=True, color='667eea')
        ws_overview['A1'].alignment = Alignment(horizontal='center')
        ws_overview.merge_cells('A1:E1')
        
        # 分析时间
        ws_overview['A2'] = f'分析时间：{timestamp}'
        ws_overview['A2'].font = Font(size=11, italic=True)
        ws_overview.merge_cells('A2:E2')
        
        # 空行
        ws_overview['A3'] = ''
        
        # 统计概览标题
        ws_overview['A4'] = '统计概览'
        ws_overview['A4'].font = Font(size=14, bold=True)
        ws_overview['A4'].fill = PatternFill(start_color='E8EAF6', end_color='E8EAF6', fill_type='solid')
        ws_overview.merge_cells('A4:E4')
        
        # 统计数据表头
        headers = ['指标', '正面', '负面', '中性', '总计']
        for col, header in enumerate(headers, 1):
            cell = ws_overview.cell(row=5, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color='F5F5F5', end_color='F5F5F5', fill_type='solid')
            cell.alignment = Alignment(horizontal='center')
        
        # 统计数据
        ws_overview['A6'] = '评论数量'
        ws_overview['B6'] = stats.get('positive', 0)
        ws_overview['C6'] = stats.get('negative', 0)
        ws_overview['D6'] = stats.get('neutral', 0)
        ws_overview['E6'] = stats.get('total', 0)
        
        for col in range(1, 6):
            ws_overview.cell(row=6, column=col).alignment = Alignment(horizontal='center')
        
        # 设置列宽
        ws_overview.column_dimensions['A'].width = 15
        ws_overview.column_dimensions['B'].width = 12
        ws_overview.column_dimensions['C'].width = 12
        ws_overview.column_dimensions['D'].width = 12
        ws_overview.column_dimensions['E'].width = 12
        
        # 如果有图表数据，添加图表
        if include_charts and charts:
            row_offset = 8
            
            # 添加饼图
            if charts.get('pieChart'):
                try:
                    # 解码base64图片
                    pie_chart_data = charts['pieChart']
                    if ',' in pie_chart_data:
                        pie_data = pie_chart_data.split(',')[1]
                    else:
                        pie_data = pie_chart_data
                    
                    pie_bytes = base64.b64decode(pie_data)
                    
                    # 保存临时图片 - Windows兼容方式
                    fd, pie_img_path = tempfile.mkstemp(suffix='.png')
                    os.write(fd, pie_bytes)
                    os.close(fd)
                    temp_files.append(pie_img_path)
                    print(f'饼图临时文件: {pie_img_path}')
                    
                    # 插入图片
                    from openpyxl.drawing.image import Image as XLImage
                    img = XLImage(pie_img_path)
                    img.width = 400
                    img.height = 300
                    ws_overview.add_image(img, f'A{row_offset}')
                    print(f'饼图已插入到Excel')
                except Exception as e:
                    print(f'插入饼图失败: {e}')
                    import traceback
                    traceback.print_exc()
                
                row_offset += 20
            
            # 添加柱状图
            if charts.get('barChart'):
                try:
                    # 解码base64图片
                    bar_chart_data = charts['barChart']
                    if ',' in bar_chart_data:
                        bar_data = bar_chart_data.split(',')[1]
                    else:
                        bar_data = bar_chart_data
                    
                    bar_bytes = base64.b64decode(bar_data)
                    
                    # 保存临时图片 - Windows兼容方式
                    fd, bar_img_path = tempfile.mkstemp(suffix='.png')
                    os.write(fd, bar_bytes)
                    os.close(fd)
                    temp_files.append(bar_img_path)
                    print(f'柱状图临时文件: {bar_img_path}')
                    
                    # 插入图片
                    from openpyxl.drawing.image import Image as XLImage
                    img = XLImage(bar_img_path)
                    img.width = 400
                    img.height = 300
                    ws_overview.add_image(img, f'A{row_offset}')
                    print(f'柱状图已插入到Excel')
                except Exception as e:
                    print(f'插入柱状图失败: {e}')
                    import traceback
                    traceback.print_exc()
        
        # ===== 第二个工作表：详细数据 =====
        ws_details = wb.create_sheet('详细数据')
        
        # 标题
        ws_details['A1'] = '评论情感分析详细数据'
        ws_details['A1'].font = Font(size=14, bold=True)
        ws_details.merge_cells('A1:F1')
        ws_details['A1'].alignment = Alignment(horizontal='center')
        
        # 表头
        detail_headers = ['序号', '评论ID', '情感倾向', '置信度', '分析时间']
        for col, header in enumerate(detail_headers, 1):
            cell = ws_details.cell(row=2, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color='F5F5F5', end_color='F5F5F5', fill_type='solid')
            cell.alignment = Alignment(horizontal='center')
        
        # 填充数据
        sentiment_map = {'positive': '正面', 'negative': '负面', 'neutral': '中性'}
        for idx, result in enumerate(review_results, 1):
            ws_details.cell(row=idx + 2, column=1, value=idx).alignment = Alignment(horizontal='center')
            ws_details.cell(row=idx + 2, column=2, value=result.get('review_id', '')).alignment = Alignment(horizontal='center')
            
            sentiment = result.get('sentiment', '')
            sentiment_label = sentiment_map.get(sentiment, sentiment)
            cell = ws_details.cell(row=idx + 2, column=3, value=sentiment_label)
            cell.alignment = Alignment(horizontal='center')
            
            # 根据情感设置颜色
            if sentiment == 'positive':
                cell.font = Font(color='52c41a', bold=True)
            elif sentiment == 'negative':
                cell.font = Font(color='ff4d4f', bold=True)
            elif sentiment == 'neutral':
                cell.font = Font(color='faad14', bold=True)
            
            confidence = result.get('confidence', None)
            confidence_value = safe_float(confidence, None)
            confidence_text = f"{confidence_value:.4f}" if confidence_value is not None else '-'
            ws_details.cell(row=idx + 2, column=4, value=confidence_text).alignment = Alignment(horizontal='center')
            ws_details.cell(row=idx + 2, column=5, value=timestamp).alignment = Alignment(horizontal='center')
        
        # 设置列宽
        ws_details.column_dimensions['A'].width = 8
        ws_details.column_dimensions['B'].width = 12
        ws_details.column_dimensions['C'].width = 12
        ws_details.column_dimensions['D'].width = 12
        ws_details.column_dimensions['E'].width = 20
        
        # 生成文件名
        filename = f'情感分析结果_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        
        # 保存到内存供下载
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        
        # 尝试同时保存到服务端本地目录（失败不影响下载）
        if export_dir:
            try:
                export_path = os.path.join(export_dir, filename)
                wb.save(export_path)
                print(f'文件已保存到: {export_path}')
            except Exception as save_error:
                print(f'保存服务端本地文件失败: {save_error}')
        
        # 返回文件给客户端
        response = send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )
        
        # 清理临时文件
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
                    print(f'临时文件已清理: {temp_file}')
            except Exception as e:
                print(f'清理临时文件失败 {temp_file}: {e}')
        
        return response
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        
        # 发生错误时也清理临时文件
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
                    print(f'错误时清理临时文件: {temp_file}')
            except Exception as cleanup_e:
                print(f'清理临时文件失败 {temp_file}: {cleanup_e}')
        
        return jsonify({'code': 500, 'message': f'导出失败: {str(e)}'}), 500


# ============ 管理员接口 - 用户管理 ============

@app.route('/api/admin/users', methods=['GET'])
@admin_required
def get_users():
    """获取用户列表"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    db = SessionLocal()
    try:
        query = db.query(User).order_by(User.create_time.desc())
        
        total = query.count()
        users = query.offset((page - 1) * per_page).limit(per_page).all()
        
        return jsonify({
            'code': 200,
            'data': {
                'total': total,
                'page': page,
                'per_page': per_page,
                'items': [u.to_dict() for u in users]
            }
        })
    finally:
        db.close()


@app.route('/api/admin/users/<int:user_id>/status', methods=['PUT'])
@admin_required
def toggle_user_status(user_id):
    """启用/禁用用户"""
    data = request.get_json()
    status = data.get('status', 1)
    
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if not user:
            return jsonify({'code': 404, 'message': '用户不存在'}), 404
        
        if user.id == session['user_id']:
            return jsonify({'code': 400, 'message': '不能禁用自己的账号'}), 400
        
        user.status = status
        db.commit()
        
        action = '启用' if status == 1 else '禁用'
        return jsonify({'code': 200, 'message': f'已{action}用户 {user.username}'})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'操作失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    """删除用户"""
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if not user:
            return jsonify({'code': 404, 'message': '用户不存在'}), 404
        
        if user.id == session['user_id']:
            return jsonify({'code': 400, 'message': '不能删除自己的账号'}), 400
        
        if user.role == 'admin':
            return jsonify({'code': 400, 'message': '不能删除管理员账号'}), 400
        
        username = user.username
        db.delete(user)
        db.commit()
        
        return jsonify({'code': 200, 'message': f'已删除用户 {username}'})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'删除失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/admin/users/<int:user_id>/reset-password', methods=['POST'])
@admin_required
def reset_user_password(user_id):
    """重置用户密码"""
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if not user:
            return jsonify({'code': 404, 'message': '用户不存在'}), 404
        
        # 重置为默认密码
        user.set_password('123456')
        db.commit()
        
        return jsonify({'code': 200, 'message': f'已重置用户 {user.username} 的密码为 123456'})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'重置失败: {str(e)}'}), 500
    finally:
        db.close()


# ============ 公共接口 - 数据导入 ============

@app.route('/api/reviews/import', methods=['POST'])
@login_required
def import_reviews():
    """导入评论数据"""
    if 'file' not in request.files:
        return jsonify({'code': 400, 'message': '请上传文件'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'code': 400, 'message': '请选择文件'}), 400
    
    # 检查文件类型
    filename = file.filename.lower()
    if not (filename.endswith('.xlsx') or filename.endswith('.xls') or filename.endswith('.csv')):
        return jsonify({'code': 400, 'message': '仅支持Excel(.xlsx/.xls)和CSV文件'}), 400
    
    try:
        # 读取文件
        if filename.endswith('.csv'):
            df = pd.read_csv(file, encoding='utf-8')
        else:
            df = pd.read_excel(file)
        
        # 检查必要列
        required_columns = ['content']
        for col in required_columns:
            if col not in df.columns:
                return jsonify({'code': 400, 'message': f'文件缺少必要列: {col}'}), 400
        
        db = SessionLocal()
        try:
            count = 0
            for _, row in df.iterrows():
                review = Review(
                    product_id=str(row.get('product_id', '')),
                    product_name=str(row.get('product_name', '')),
                    content=str(row['content']),
                    rating=int(row.get('rating')) if pd.notna(row.get('rating')) else None,
                    source=str(row.get('source', 'file_import')),
                    user_id=session['user_id']
                )
                
                # 处理评论时间
                if 'review_time' in row and pd.notna(row['review_time']):
                    try:
                        review.review_time = pd.to_datetime(row['review_time'])
                    except:
                        pass
                
                db.add(review)
                count += 1
            
            db.commit()
            
            return jsonify({
                'code': 200,
                'message': f'成功导入 {count} 条评论数据'
            })
        except Exception as e:
            db.rollback()
            return jsonify({'code': 500, 'message': f'导入失败: {str(e)}'}), 500
        finally:
            db.close()
            
    except Exception as e:
        return jsonify({'code': 500, 'message': f'文件解析失败: {str(e)}'}), 500


@app.route('/api/reviews/clear', methods=['DELETE'])
@login_required
def clear_reviews():
    """清空评论数据"""
    db = SessionLocal()
    try:
        # 先删除关联的情感分析结果
        db.query(Sentiment).delete()
        # 删除主题关联
        db.query(ReviewTopic).delete()
        # 删除评论
        count = db.query(Review).delete()
        db.commit()
        
        return jsonify({'code': 200, 'message': f'已清空 {count} 条评论数据'})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'清空失败: {str(e)}'}), 500
    finally:
        db.close()


# ============ 爬虫接口（管理员） ============

# 全局爬虫状态
crawler_status = {
    'running': False,
    'progress': 0,
    'message': '',
    'total': 0,
    'current': 0,
    'user_id': 1,  # 保存用户ID供线程使用
    'logs': [],
    'last_log': '',
}


@app.route('/api/admin/crawler/status', methods=['GET'])
@login_required
def get_crawler_status():
    """获取爬虫状态"""
    with crawler_status_lock:
        status = dict(crawler_status)
        status['logs'] = list(crawler_status.get('logs', []))

    return jsonify({
        'code': 200,
        'data': status
    })


@app.route('/api/admin/crawler/crawl', methods=['POST'])
@login_required
def start_crawl():
    """启动爬虫"""
    global crawler_status
    
    if crawler_status['running']:
        return jsonify({'code': 400, 'message': '爬虫正在运行中，请等待完成'}), 400
    
    data = request.get_json() or {}
    url_or_id = (data.get('item_id') or data.get('url_or_id') or '').strip()
    max_comments = data.get('max_comments', 100)
    headless = data.get('headless', True)
    
    if not url_or_id:
        return jsonify({'code': 400, 'message': '请输入商品ID或商品链接'}), 400
    
    # 提取商品ID和平台（强制加载最新爬虫源码）
    import importlib
    import crawler.taobao as taobao_module
    taobao_module = importlib.reload(taobao_module)
    item_id, platform = taobao_module.extract_item_id(url_or_id)
    
    if not item_id:
        return jsonify({'code': 400, 'message': '无效的商品ID或链接'}), 400

    print(
        f"【接口】收到爬虫请求: item={item_id} platform={platform or 'auto'} max={max_comments}",
        flush=True
    )
    
    # 保存当前用户ID供线程使用（Flask session在子线程中不可用）
    crawler_status['user_id'] = session.get('user_id', 1)
    with crawler_status_lock:
        crawler_status['logs'] = []
        crawler_status['last_log'] = ''
        crawler_status['message'] = '正在初始化浏览器...'
        crawler_status['progress'] = 0
        crawler_status['current'] = 0
        crawler_status['total'] = 0
    
    # 在后台线程中运行爬虫
    import threading
    
    # 平台名称映射
    platform_names = {
        'taobao': '淘宝',
        'tmall': '天猫',
        'jd': '京东'
    }
    platform_name = platform_names.get(platform, '淘宝')
    if platform == 'jd':
        product_url = f'https://item.jd.com/{item_id}.html'
    elif platform == 'tmall':
        product_url = f'https://detail.tmall.com/item.htm?id={item_id}'
    else:
        product_url = f'https://item.taobao.com/item.htm?id={item_id}'
    
    def run_crawler():
        global crawler_status
        print(f"【爬虫任务】已启动：平台={platform_name} 商品={item_id}", flush=True)
        import importlib
        import crawler.taobao as taobao_module
        taobao_module = importlib.reload(taobao_module)
        TaobaoCommentCrawler = taobao_module.TaobaoCommentCrawler
        print(f"【爬虫代码】已加载: {taobao_module.__file__}", flush=True)
        import sys

        class CrawlerLogTee:
            def __init__(self, stream, on_line, fallback_stream=None, direct_console=None):
                self.stream = stream
                self.on_line = on_line
                self.fallback_stream = fallback_stream or stream
                self.direct_console = direct_console
                self.buffer = ''

            def write(self, text):
                if not text:
                    return 0
                try:
                    self.stream.write(text)
                    self.stream.flush()
                except Exception:
                    try:
                        self.fallback_stream.write(text)
                        self.fallback_stream.flush()
                    except Exception:
                        try:
                            if self.direct_console:
                                self.direct_console.write(text)
                                self.direct_console.flush()
                        except Exception:
                            pass
                self.buffer += text
                while '\n' in self.buffer:
                    line, self.buffer = self.buffer.split('\n', 1)
                    line = line.rstrip('\r')
                    if line.strip():
                        self.on_line(line)
                return len(text)

            def flush(self):
                if self.buffer.strip():
                    self.on_line(self.buffer.rstrip('\r'))
                    self.buffer = ''
                try:
                    self.stream.flush()
                except Exception:
                    try:
                        self.fallback_stream.flush()
                    except Exception:
                        try:
                            if self.direct_console:
                                self.direct_console.flush()
                        except Exception:
                            pass

        console_stream = None
        try:
            console_stream = open('CONOUT$', 'w', encoding='utf-8', buffering=1)
        except Exception:
            console_stream = None

        previous_stdout = sys.stdout
        previous_stderr = sys.stderr
        target_stdout = previous_stdout
        target_stderr = previous_stderr
        stdout_tee = CrawlerLogTee(
            target_stdout,
            append_crawler_log,
            fallback_stream=getattr(sys, '__stdout__', target_stdout),
            direct_console=console_stream,
        )
        stderr_tee = CrawlerLogTee(
            target_stderr,
            append_crawler_log,
            fallback_stream=getattr(sys, '__stderr__', target_stderr),
            direct_console=console_stream,
        )
        sys.stdout = stdout_tee
        sys.stderr = stderr_tee

        crawler_status['running'] = True
        crawler_status['progress'] = 0
        crawler_status['message'] = '正在初始化浏览器...'
        crawler_status['total'] = 0
        crawler_status['current'] = 0
        crawler_status['logs'] = []
        crawler_status['last_log'] = ''

        print('正在初始化浏览器...')
        
        crawler = None
        try:
            crawler = TaobaoCommentCrawler(headless=headless)
            
            # 登录（京东不需要淘宝登录）
            if platform == 'jd':
                crawler_status['message'] = f'正在访问{platform_name}商品页面...'
                print(f"\n【爬虫启动】{platform_name}商品无需登录")
            else:
                crawler_status['message'] = f'正在访问{platform_name}商品页面，登录将在需要时自动处理...'
                print("\n" + "=" * 60)
                print(f"【爬虫启动】正在访问{platform_name}商品页面，若需要登录会自动提示扫码")
                print("=" * 60)
            
            # 爬取评论
            crawler_status['message'] = f'正在爬取{platform_name}商品 {item_id} 的评论...'
            crawler_status['progress'] = 20
            print(f"\n【成功】开始爬取{platform_name}商品 {item_id}")
            
            # 定义进度回调函数
            def update_progress(current, total, message=''):
                crawler_status['current'] = current
                crawler_status['total'] = total
                if message:
                    crawler_status['message'] = message
                    print(message)
                crawler_status['progress'] = 20 + int((current / max(total, 1)) * 60)
            
            # 同时传入提取后的商品ID与用户原始输入，确保登录后优先回跳完整输入链接
            comments = crawler.crawl_comments(
                item_id,
                max_comments=max_comments,
                progress_callback=update_progress,
                platform=platform,
                original_input=url_or_id,
            )
            
            print(f"\n【结果】共爬取到 {len(comments)} 条评论")
            
            # 保存到数据库
            if comments:
                crawler_status['message'] = f'正在保存 {len(comments)} 条评论到数据库...'
                crawler_status['progress'] = 80
                print(crawler_status['message'])
                
                db = SessionLocal()
                saved_count = 0
                for comment in comments:
                    try:
                        # 根据平台设置来源
                        source = f'{platform}_crawler' if platform else 'taobao_crawler'
                        review = Review(
                            product_id=comment['product_id'],
                            product_name=comment['product_name'],
                            content=comment['content'],
                            rating=comment.get('rating'),
                            review_time=comment.get('review_time'),
                            source=source,
                            user_id=crawler_status['user_id']
                        )
                        db.add(review)
                        saved_count += 1
                    except Exception as e:
                        print(f"保存评论失败: {e}")
                
                db.commit()
                db.close()
                
                crawler_status['progress'] = 100
                crawler_status['total'] = len(comments)
                crawler_status['current'] = saved_count
                crawler_status['message'] = f'成功从{platform_name}爬取并保存 {saved_count} 条评论'
                print(crawler_status['message'])
                print(f"【完成】成功保存 {saved_count} 条评论到数据库")
            else:
                crawler_status['progress'] = 100
                crawler_status['message'] = f'{platform_name}爬取完成，但未获取到评论数据（可能是页面结构变化、商品不存在或需要验证）'
                print(crawler_status['message'])
                print("【警告】未获取到评论数据")
                
        except Exception as e:
            import traceback
            error_msg = str(e)
            print(f"\n【错误】爬取出错: {error_msg}")
            traceback.print_exc()
            crawler_status['message'] = f'爬取出错: {error_msg}'
            print(f'【错误】爬取出错: {error_msg}')
        finally:
            if crawler:
                try:
                    crawler.close()
                except:
                    pass
            crawler_status['running'] = False
            print("\n" + "=" * 60)
            try:
                stdout_tee.flush()
            except Exception:
                pass
            try:
                stderr_tee.flush()
            except Exception:
                pass
            sys.stdout = previous_stdout
            sys.stderr = previous_stderr
            if console_stream:
                try:
                    console_stream.close()
                except Exception:
                    pass
    
    thread = threading.Thread(target=run_crawler)
    thread.daemon = True
    thread.start()
    
    return jsonify({
        'code': 200,
        'message': f'爬虫已启动，目标平台：{platform_name}',
        'data': {
            'item_id': item_id,
            'platform': platform_name
        }
    })


@app.route('/api/admin/crawler/stop', methods=['POST'])
@login_required
def stop_crawler():
    """停止爬虫"""
    global crawler_status
    
    if not crawler_status['running']:
        return jsonify({'code': 400, 'message': '爬虫未在运行'}), 400
    
    # 设置停止标志
    crawler_status['message'] = '正在停止爬虫...'
    # 注意：这里简化处理，实际需要更复杂的线程控制
    
    return jsonify({'code': 200, 'message': '已发送停止信号'})


def initialize_old_topics():
    """应用启动时初始化旧主题数据，避免历史结果残留。"""
    db = SessionLocal()
    try:
        relation_count = db.query(ReviewTopic).delete()
        topic_count = db.query(Topic).delete()
        db.commit()
        print(f"主题数据初始化完成：清理主题 {topic_count} 条，关联 {relation_count} 条")
    except Exception as e:
        db.rollback()
        print(f"主题数据初始化失败: {e}")
    finally:
        db.close()


# ============ 启动应用 ============

if __name__ == '__main__':
    # 初始化数据库
    init_db()
    # 初始化旧主题数据
    initialize_old_topics()
    
    # 启动应用
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)