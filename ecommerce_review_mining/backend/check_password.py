"""检查密码验证"""
from database import SessionLocal
from models import User
from werkzeug.security import check_password_hash, generate_password_hash

db = SessionLocal()
admin = db.query(User).filter_by(username='admin').first()

if admin:
    print("检查密码验证...")
    print(f"数据库中的密码哈希: {admin.password}")
    
    # 测试密码
    test_password = 'admin123'
    result = admin.check_password(test_password)
    print(f"\n验证 'admin123': {result}")
    
    # 生成新的哈希进行对比
    new_hash = generate_password_hash('admin123')
    print(f"\n新生成的哈希: {new_hash}")
    
    # 直接使用 check_password_hash
    direct_result = check_password_hash(admin.password, test_password)
    print(f"\n直接验证结果: {direct_result}")
    
    # 列出所有用户
    print("\n所有用户:")
    users = db.query(User).all()
    for u in users:
        print(f"  - {u.username} (角色: {u.role}, 状态: {u.status})")
else:
    print("admin 用户不存在!")

db.close()
