"""检查相同商品名称但不同ID的情况"""
from database import SessionLocal
from models import Review
from sqlalchemy import func
from collections import defaultdict

db = SessionLocal()

# 获取所有商品名称和ID的组合
results = db.query(Review.product_name, Review.product_id, func.count(Review.id)).group_by(Review.product_name, Review.product_id).all()

# 按商品名称分组
name_map = defaultdict(list)
for name, pid, count in results:
    name_map[name].append((pid, count))

print("商品名称和ID对应关系:")
print("-" * 60)

# 找出有多个ID的商品
multi_id_products = []
for name, ids in name_map.items():
    if len(ids) > 1:
        multi_id_products.append((name, ids))
    print(f"{name}: {ids}")

print("\n" + "=" * 60)
if multi_id_products:
    print("【问题】以下商品名称相同但ID不同:")
    for name, ids in multi_id_products:
        print(f"\n  商品: {name}")
        for pid, count in ids:
            print(f"    - ID: {pid}, 评论数: {count}")
else:
    print("当前数据中没有'相同商品名称但不同ID'的情况")

db.close()
