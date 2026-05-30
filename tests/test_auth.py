"""
认证 API 端点测试
"""
import pytest
from fastapi import status


class TestAuthEndpoints:
    """认证端点测试"""

    def test_health_check(self, client):
        """测试健康检查端点"""
        response = client.get("/health")
        assert response.status_code == status.HTTP_200_OK
        assert "status" in response.json()
        assert "pocketbase" in response.json()

    def test_root_endpoint(self, client):
        """测试根端点"""
        response = client.get("/")
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["service"] == "Polygo Authentication API"

    def test_register_invalid_email(self, client):
        """测试无效邮箱注册"""
        response = client.post(
            "/auth/register",
            json={
                "email": "invalid-email",
                "username": "testuser",
                "password": "TestPassword123!@#"
            }
        )
        assert response.status_code in [status.HTTP_422_UNPROCESSABLE_ENTITY, status.HTTP_400_BAD_REQUEST]

    def test_register_weak_password(self, client):
        """测试弱密码注册"""
        response = client.post(
            "/auth/register",
            json={
                "email": "test@example.com",
                "username": "testuser",
                "password": "weak"  # 密码太短且不符合要求
            }
        )
        assert response.status_code in [status.HTTP_422_UNPROCESSABLE_ENTITY, status.HTTP_400_BAD_REQUEST]

    def test_login_nonexistent_user(self, client):
        """测试登录不存在的用户"""
        response = client.post(
            "/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "TestPassword123!@#"
            }
        )
        # 即使用户不存在也应该返回相同的错误信息（出于安全考虑）
        assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_401_UNAUTHORIZED]

    def test_get_current_user_without_token(self, client):
        """测试在没有 Token 的情况下获取当前用户"""
        response = client.get("/auth/me")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_current_user_with_invalid_token(self, client):
        """测试使用无效 Token 获取当前用户"""
        response = client.get(
            "/auth/me",
            headers={"Authorization": "Bearer invalid_token"}
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_logout_without_token(self, client):
        """测试在没有 Token 的情况下登出"""
        response = client.post("/auth/logout")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_request_password_reset(self, client):
        """测试请求密码重置"""
        response = client.post(
            "/auth/reset-password-request",
            json={"email": "test@example.com"}
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "message" in data

    def test_request_password_reset_nonexistent_user(self, client):
        """测试为不存在的用户请求密码重置"""
        response = client.post(
            "/auth/reset-password-request",
            json={"email": "nonexistent@example.com"}
        )
        # 出于安全考虑，应返回相同的成功响应
        assert response.status_code == status.HTTP_200_OK


class TestPasswordValidation:
    """密码验证测试"""

    def test_password_validation_no_letter(self, client):
        """测试没有字母的密码"""
        response = client.post(
            "/auth/register",
            json={
                "email": "test1@example.com",
                "username": "testuser1",
                "password": "12345678"
            }
        )
        assert response.status_code in [status.HTTP_422_UNPROCESSABLE_ENTITY, status.HTTP_400_BAD_REQUEST]

    def test_password_validation_no_digit(self, client):
        """测试没有数字的密码"""
        response = client.post(
            "/auth/register",
            json={
                "email": "test2@example.com",
                "username": "testuser2",
                "password": "TestPassword"
            }
        )
        assert response.status_code in [status.HTTP_422_UNPROCESSABLE_ENTITY, status.HTTP_400_BAD_REQUEST]

    def test_password_validation_allows_letters_and_digits(self, client):
        """测试字母加数字密码通过格式校验"""
        response = client.post(
            "/auth/register",
            json={
                "email": "test3@example.com",
                "username": "testuser3",
                "password": "TestPassword123"
            }
        )
        assert response.status_code != status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_password_validation_too_short(self, client):
        """测试太短的密码"""
        response = client.post(
            "/auth/register",
            json={
                "email": "test4@example.com",
                "username": "testuser4",
                "password": "Test1!a"  # 只有 7 个字符
            }
        )
        assert response.status_code in [status.HTTP_422_UNPROCESSABLE_ENTITY, status.HTTP_400_BAD_REQUEST]
