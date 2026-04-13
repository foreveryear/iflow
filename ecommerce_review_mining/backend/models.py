"""
ORM模型定义
根据项目需求文档定义数据库表结构
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, Numeric, SmallInteger, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
from werkzeug.security import generate_password_hash, check_password_hash


class User(Base):
    """用户表"""
    __tablename__ = 't_user'

    id = Column(Integer, primary_key=True, autoincrement=True, comment='用户ID')
    username = Column(String(50), nullable=False, unique=True, comment='用户名')
    password = Column(String(255), nullable=False, comment='密码（加密存储）')
    email = Column(String(100), comment='邮箱')
    role = Column(String(20), default='user', comment='角色（admin/user）')
    status = Column(SmallInteger, default=1, comment='状态（1:启用 0:禁用）')
    create_time = Column(DateTime, server_default=func.now(), comment='创建时间')
    update_time = Column(DateTime, onupdate=func.now(), comment='更新时间')

    # 关联关系
    reviews = relationship('Review', back_populates='user', lazy='dynamic')

    def set_password(self, password):
        """设置密码（加密存储）"""
        self.password = generate_password_hash(password)

    def check_password(self, password):
        """验证密码"""
        return check_password_hash(self.password, password)

    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'status': self.status,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None
        }

    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', role='{self.role}')>"


class Review(Base):
    """评论表"""
    __tablename__ = 't_review'

    id = Column(Integer, primary_key=True, autoincrement=True, comment='评论ID')
    product_id = Column(String(50), comment='商品ID')
    product_name = Column(String(255), comment='商品名称')
    content = Column(Text, nullable=False, comment='评论内容')
    rating = Column(Integer, comment='评分（1-5）')
    review_time = Column(DateTime, comment='评论时间')
    source = Column(String(50), comment='数据来源')
    create_time = Column(DateTime, server_default=func.now(), comment='入库时间')
    
    # 用户ID（可选，用于标识导入者）
    user_id = Column(Integer, ForeignKey('t_user.id'), comment='导入用户ID')

    # 关联关系
    user = relationship('User', back_populates='reviews')
    sentiments = relationship('Sentiment', back_populates='review', lazy='dynamic')
    topic_relations = relationship('ReviewTopic', back_populates='review', lazy='dynamic')

    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'product_id': self.product_id,
            'product_name': self.product_name,
            'content': self.content,
            'rating': self.rating,
            'review_time': self.review_time.strftime('%Y-%m-%d %H:%M:%S') if self.review_time else None,
            'source': self.source,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None
        }

    def __repr__(self):
        return f"<Review(id={self.id}, product_id='{self.product_id}')>"


class Sentiment(Base):
    """情感分析结果��"""
    __tablename__ = 't_sentiment'

    id = Column(Integer, primary_key=True, autoincrement=True, comment='记录ID')
    review_id = Column(Integer, ForeignKey('t_review.id'), nullable=False, comment='关联评论ID')
    sentiment = Column(String(20), nullable=False, comment='情感倾向（positive/negative/neutral）')
    confidence = Column(Numeric(5, 4), comment='置信度')
    create_time = Column(DateTime, server_default=func.now(), comment='分析时间')

    # 关联关系
    review = relationship('Review', back_populates='sentiments')

    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'review_id': self.review_id,
            'sentiment': self.sentiment,
            'confidence': float(self.confidence) if self.confidence else None,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None
        }

    def __repr__(self):
        return f"<Sentiment(id={self.id}, sentiment='{self.sentiment}')>"


class Topic(Base):
    """主题表"""
    __tablename__ = 't_topic'

    id = Column(Integer, primary_key=True, autoincrement=True, comment='主题ID')
    topic_name = Column(String(100), comment='主题名称')
    keywords = Column(Text, comment='关键词列表（JSON格式）')
    create_time = Column(DateTime, server_default=func.now(), comment='创建时间')

    # 关联关系
    review_relations = relationship('ReviewTopic', back_populates='topic', lazy='dynamic')

    def to_dict(self):
        """转换为字典"""
        import json
        keywords = self.keywords
        if isinstance(keywords, str):
            try:
                keywords = json.loads(keywords)
            except:
                keywords = []
        return {
            'id': self.id,
            'topic_name': self.topic_name,
            'keywords': keywords,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None
        }

    def __repr__(self):
        return f"<Topic(id={self.id}, topic_name='{self.topic_name}')>"


class ReviewTopic(Base):
    """评论主题关联表"""
    __tablename__ = 't_review_topic'

    id = Column(Integer, primary_key=True, autoincrement=True, comment='记录ID')
    review_id = Column(Integer, ForeignKey('t_review.id'), nullable=False, comment='评论ID')
    topic_id = Column(Integer, ForeignKey('t_topic.id'), nullable=False, comment='主题ID')
    probability = Column(Numeric(5, 4), comment='属于该主题的概率')

    # 关联关系
    review = relationship('Review', back_populates='topic_relations')
    topic = relationship('Topic', back_populates='review_relations')

    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'review_id': self.review_id,
            'topic_id': self.topic_id,
            'probability': float(self.probability) if self.probability else None
        }

    def __repr__(self):
        return f"<ReviewTopic(review_id={self.review_id}, topic_id={self.topic_id})>"


class Dictionary(Base):
    """自定义词典表"""
    __tablename__ = 't_dictionary'

    id = Column(Integer, primary_key=True, autoincrement=True, comment='词典ID')
    word = Column(String(100), nullable=False, unique=True, comment='词条')
    word_type = Column(String(20), default='custom', comment='词类型')
    create_time = Column(DateTime, server_default=func.now(), comment='创建时间')

    def to_dict(self):
        return {
            'id': self.id,
            'word': self.word,
            'word_type': self.word_type,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None
        }


class Stopword(Base):
    """停用词表"""
    __tablename__ = 't_stopword'

    id = Column(Integer, primary_key=True, autoincrement=True, comment='停用词ID')
    word = Column(String(100), nullable=False, unique=True, comment='停用词')
    create_time = Column(DateTime, server_default=func.now(), comment='创建时间')

    def to_dict(self):
        return {
            'id': self.id,
            'word': self.word,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None
        }