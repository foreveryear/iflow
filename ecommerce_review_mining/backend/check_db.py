"""检查数据库状态"""
from database import engine, SessionLocal
from sqlalchemy import text
from models import User

try:
    # 测试数据库连接
    conn = engine.connect()
    print("数据库连接成功!")
    
    # 检查 admin 用户
    db = SessionLocal()
    admin = db.query(User).filter_by(username='admin').first()
    
    if admin:
        print(f"admin 用户存在")
        print(f"  - ID: {admin.id}")
        print(f"  - 用户名: {admin.username}")
        print(f"  - 角色: {admin.role}")
        print(f"  - 状态: {admin.status}")
        print(f"  - 密码哈希: {admin.password[:50]}...")
    else:
        print("admin 用户不存在!")
    
    db.close()
    conn.close()
    
except Exception as e:
    print(f"数据库连接失败: {e}")
