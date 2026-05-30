"""
测试 API 端点的 Python 脚本
"""
import httpx
import json

def test_register(email: str, username: str, password: str):
    """测试注册端点"""
    response = httpx.post(
        'http://localhost:8000/auth/register',
        json={
            'email': email,
            'username': username,
            'password': password
        }
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应内容:\n{json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    
    return response.status_code == 201


def test_login(email: str, password: str):
    """测试登录端点"""
    response = httpx.post(
        'http://localhost:8000/auth/login',
        json={
            'email': email,
            'password': password
        }
    )
    
    print(f"状态码: {response.status_code}")
    result = response.json()
    print(f"响应内容:\n{json.dumps(result, indent=2, ensure_ascii=False)}")
    
    if response.status_code == 200:
        return result.get('access_token')
    return None


def test_get_me(token: str):
    """测试获取当前用户"""
    response = httpx.get(
        'http://localhost:8000/auth/me',
        headers={'Authorization': f'Bearer {token}'}
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应内容:\n{json.dumps(response.json(), indent=2, ensure_ascii=False)}")


if __name__ == "__main__":
    import time
    timestamp = int(time.time())
    
    print("=" * 60)
    print("测试注册")
    print("=" * 60)
    email = f"user{timestamp}@example.com"
    username = f"user{timestamp}"
    password = "abc12345"
    
    success = test_register(
        email=email,
        username=username,
        password=password
    )
    
    if success:
        print("\n" + "=" * 60)
        print("✓ 注册成功！")
        print("=" * 60)
        
        print("\n" + "=" * 60)
        print("测试登录")
        print("=" * 60)
        token = test_login(
            email=email,
            password=password
        )
        
        if token:
            print("\n" + "=" * 60)
            print("✓ 登录成功！")
            print("=" * 60)
            
            print("\n" + "=" * 60)
            print("测试获取当前用户")
            print("=" * 60)
            test_get_me(token)
