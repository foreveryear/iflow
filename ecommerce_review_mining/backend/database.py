"""
数据库配置模块
使用SQLAlchemy ORM连接MySQL数据库
"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, scoped_session
import os

# 数据库配置
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': os.getenv('DB_PORT', '3306'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', '123456'),  # 数据库密码
    'database': os.getenv('DB_NAME', 'ecommerce_review_db')
}

# 数据库连接URL
DATABASE_URL = f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset=utf8mb4"

# 创建引擎
engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    pool_recycle=3600,
    pool_pre_ping=True,
    echo=False
)

# 创建会话工厂
SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))

# 创建基类
Base = declarative_base()


def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """初始化数据库，创建所有表和默认管理员账号"""
    from models import User, Review, Sentiment, Topic, ReviewTopic, Dictionary, Stopword
    from werkzeug.security import generate_password_hash
    
    # 创建所有表
    Base.metadata.create_all(bind=engine)
    print("数据库表创建成功！")
    
    # 创建默认管理员账号
    db = SessionLocal()
    try:
        admin = db.query(User).filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@example.com',
                role='admin',
                status=1
            )
            admin.set_password('admin123')
            db.add(admin)
            db.commit()
            print("默认管理员账号创建成功！用户名: admin, 密码: admin123")
        else:
            print("管理员账号已存在")
    except Exception as e:
        db.rollback()
        print(f"创建管理员账号失败: {e}")
    finally:
        db.close()


if __name__ == '__main__':
    init_db()
