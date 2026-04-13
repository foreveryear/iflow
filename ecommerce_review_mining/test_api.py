"""
API功能测试脚本
测试所有核心功能
"""
import requests
import os

BASE_URL = "http://localhost:5000"

def test_all():
    # 创建session保持登录状态
    session = requests.Session()
    
    print("=" * 60)
    print("1. 测试管理员登录")
    print("=" * 60)
    resp = session.post(f"{BASE_URL}/api/user/login", json={
        "username": "admin",
        "password": "admin123"
    })
    print(f"状态码: {resp.status_code}")
    print(f"响应: {resp.json()}")
    assert resp.json()['code'] == 200, "登录失败"
    print("✓ 管理员登录成功\n")
    
    print("=" * 60)
    print("2. 测试获取用户信息")
    print("=" * 60)
    resp = session.get(f"{BASE_URL}/api/user/info")
    print(f"响应: {resp.json()}")
    assert resp.json()['code'] == 200, "获取用户信息失败"
    print("✓ 获取用户信息成功\n")
    
    print("=" * 60)
    print("3. 测试导入评论数据")
    print("=" * 60)
    test_file = os.path.join(os.path.dirname(__file__), 'test_data.csv')
    if os.path.exists(test_file):
        with open(test_file, 'rb') as f:
            files = {'file': ('test_data.csv', f, 'text/csv')}
            resp = session.post(f"{BASE_URL}/api/reviews/import", files=files)
        print(f"响应: {resp.json()}")
        assert resp.json()['code'] == 200, "导入失败"
        print("✓ 导入评论数据成功\n")
    else:
        print("测试文件不存在，跳过导入测试\n")
    
    print("=" * 60)
    print("4. 测试获取评论列表")
    print("=" * 60)
    resp = session.get(f"{BASE_URL}/api/reviews", params={"page": 1, "per_page": 10})
    data = resp.json()
    print(f"响应: {data}")
    assert data['code'] == 200, "获取评论列表失败"
    print(f"✓ 获取评论列表成功，共 {data['data']['total']} 条评论\n")
    
    # 获取评论ID用于后续测试
    review_ids = [r['id'] for r in data['data']['items']]
    print(f"评论ID列表: {review_ids}\n")
    
    if review_ids:
        print("=" * 60)
        print("5. 测试情感分析")
        print("=" * 60)
        resp = session.post(f"{BASE_URL}/api/sentiment/analyze", json={
            "review_ids": review_ids[:3]  # 分析前3条
        })
        print(f"响应: {resp.json()}")
        assert resp.json()['code'] == 200, "情感分析失败"
        print("✓ 情感分析成功\n")
        
        print("=" * 60)
        print("6. 测试获取情感统计")
        print("=" * 60)
        resp = session.get(f"{BASE_URL}/api/sentiment/stats")
        print(f"响应: {resp.json()}")
        assert resp.json()['code'] == 200, "获取情感统计失败"
        print("✓ 获取情感统计成功\n")
        
        print("=" * 60)
        print("7. 测试主题挖掘")
        print("=" * 60)
        resp = session.post(f"{BASE_URL}/api/topic/extract", json={
            "num_topics": 3
        })
        print(f"响应: {resp.json()}")
        assert resp.json()['code'] == 200, "主题挖掘失败"
        print("✓ 主题挖掘成功\n")
        
        print("=" * 60)
        print("8. 测试获取主题列表")
        print("=" * 60)
        resp = session.get(f"{BASE_URL}/api/topic/list")
        print(f"响应: {resp.json()}")
        assert resp.json()['code'] == 200, "获取主题列表失败"
        print("✓ 获取主题列表成功\n")
    
    print("=" * 60)
    print("9. 测试用户管理（管理员功能）")
    print("=" * 60)
    resp = session.get(f"{BASE_URL}/api/admin/users")
    print(f"响应: {resp.json()}")
    assert resp.json()['code'] == 200, "获取用户列表失败"
    print("✓ 获取用户列表成功\n")
    
    print("=" * 60)
    print("10. 测试词典管理")
    print("=" * 60)
    resp = session.get(f"{BASE_URL}/api/admin/dictionary")
    print(f"响应: {resp.json()}")
    assert resp.json()['code'] == 200, "获取词典失败"
    print("✓ 获取词典成功\n")
    
    print("=" * 60)
    print("11. 测试停用词管理")
    print("=" * 60)
    resp = session.get(f"{BASE_URL}/api/admin/stopwords")
    print(f"响应: {resp.json()}")
    assert resp.json()['code'] == 200, "获取停用词失败"
    print("✓ 获取停用词成功\n")
    
    print("=" * 60)
    print("12. 测试登出")
    print("=" * 60)
    resp = session.post(f"{BASE_URL}/api/user/logout")
    print(f"响应: {resp.json()}")
    assert resp.json()['code'] == 200, "登出失败"
    print("✓ 登出成功\n")
    
    print("=" * 60)
    print("所有测试通过！")
    print("=" * 60)

if __name__ == "__main__":
    test_all()
