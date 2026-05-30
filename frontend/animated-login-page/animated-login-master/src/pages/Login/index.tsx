import { useNavigate } from 'react-router-dom';
import { AnimatedCharacters } from '../../components/AnimatedCharacters';
import { Button, Form, Input, message } from 'antd';
import { useState } from 'react';
import {
    EyeInvisibleOutlined,
    EyeOutlined,
    LockOutlined,
    MailOutlined,
} from '@ant-design/icons';
import { login } from '../../services/api';

import styles from './index.module.css';

export default function Login() {
    const navigate = useNavigate();
    const [loading, setLoading] = useState(false);
    const [form] = Form.useForm();
    const [showPassword, setShowPassword] = useState(false);
    const [isTyping, setIsTyping] = useState(false);
    const [passwordValue, setPasswordValue] = useState('');
    const [error, setError] = useState('');

    const handleLogin = async (values: { email: string; password: string }) => {
        setLoading(true);
        setError('');
        try {
            const { access_token, user } = await login({
                email: values.email,
                password: values.password,
            });
            localStorage.setItem('access_token', access_token);
            message.success(`登录成功，欢迎 ${user.username}！`);
            setTimeout(() => {
                window.location.href = '/home';
            }, 500);
        } catch (err) {
            const errorMsg = err instanceof Error ? err.message : '登录失败，请重试';
            setError(errorMsg);
            message.error(errorMsg);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className={styles.container}>
            {/* 左侧：品牌视觉区 */}
            <div className={styles.leftPanel}>
                <div className={styles.leftTop}>
                    <div className={styles.brandMark}>
                        <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
                            <rect
                                width="28"
                                height="28"
                                rx="7"
                                fill="white"
                                fillOpacity="0.15"
                            />
                            <path
                                d="M7 14L12 9L17 14L12 19L7 14Z"
                                fill="white"
                                fillOpacity="0.9"
                            />
                            <path
                                d="M13 14L18 9L21 12V16L18 19L13 14Z"
                                fill="white"
                                fillOpacity="0.5"
                            />
                        </svg>
                    </div>
                    <span className={styles.brandName}>聚行</span>
                </div>

                <div className={styles.charactersArea}>
                    <AnimatedCharacters
                        isTyping={isTyping}
                        showPassword={showPassword}
                        passwordLength={passwordValue.length}
                    />
                </div>

                <div className={styles.leftFooter}>
                    <a href="#">帮助中心</a>
                    <a href="#">隐私政策</a>
                </div>

                <div className={styles.decorBlur1} />
                <div className={styles.decorBlur2} />
                <div className={styles.decorGrid} />
            </div>

            {/* 右侧：登录表单 */}
            <div className={styles.rightPanel}>
                <div className={styles.blob1}></div>
                <div className={styles.blob2}></div>
                <div className={styles.blob3}></div>
                <div className={styles.formWrapper}>
                    <div className={styles.mobileLogo}>
                        <div className={styles.mobileLogoIcon}>
                            <svg width="20" height="20" viewBox="0 0 28 28" fill="none">
                                <path
                                    d="M7 14L12 9L17 14L12 19L7 14Z"
                                    fill="#6C3FF5"
                                    fillOpacity="0.95"
                                />
                                <path
                                    d="M13 14L18 9L21 12V16L18 19L13 14Z"
                                    fill="#6C3FF5"
                                    fillOpacity="0.55"
                                />
                            </svg>
                        </div>
                        <span>聚行</span>
                    </div>

                    <div className={styles.formHeader}>
                        <h1 className={styles.formTitle}>准备好出发了吗？</h1>
                        <p className={styles.formSubtitle}>
                            下一站在等你，先进门再说
                        </p>
                    </div>

                    <Form
                        form={form}
                        name="login"
                        onFinish={handleLogin}
                        autoComplete="off"
                        size="large"
                        className={styles.form}
                    >
                        <div className={styles.fieldLabel}>邮箱</div>
                        <Form.Item
                            name="email"
                            rules={[
                                { required: true, message: '请输入邮箱' },
                                { type: 'email', message: '请输入有效的邮箱地址' },
                            ]}
                        >
                            <Input
                                prefix={
                                    <MailOutlined className={styles.prefixIcon} />
                                }
                                placeholder="输入您的邮箱"
                                type="email"
                                onFocus={() => setIsTyping(true)}
                                onBlur={() => setIsTyping(false)}
                            />
                        </Form.Item>

                        <div className={styles.fieldLabel}>密码</div>
                        <Form.Item
                            name="password"
                            rules={[
                                { required: true, message: '请输入密码' },
                                { min: 6, message: '密码长度不能少于6个字符' },
                            ]}
                        >
                            <Input
                                prefix={
                                    <LockOutlined className={styles.prefixIcon} />
                                }
                                type={showPassword ? 'text' : 'password'}
                                placeholder="输入您的密码"
                                onChange={(e) =>
                                    setPasswordValue(e.target.value)
                                }
                                suffix={
                                    <span
                                        className={styles.eyeToggle}
                                        onClick={() =>
                                            setShowPassword(!showPassword)
                                        }
                                    >
                                        {showPassword ? (
                                            <EyeOutlined />
                                        ) : (
                                            <EyeInvisibleOutlined />
                                        )}
                                    </span>
                                }
                            />
                        </Form.Item>

                        {error && (
                            <div className={styles.errorBox}>{error}</div>
                        )}

                        <Form.Item style={{ marginBottom: 0 }}>
                            <Button
                                type="primary"
                                htmlType="submit"
                                loading={loading}
                                block
                                className={styles.submitBtn}
                            >
                                {loading ? '正在切入航线...' : '出发'}
                            </Button>
                        </Form.Item>
                    </Form>

                    <div className={styles.signupRow}>
                        暂无账号？{' '}
                        <a
                            href="#"
                            className={styles.signupLink}
                            onClick={(e) => {
                                e.preventDefault();
                                navigate('/register');
                            }}
                        >
                            立即注册
                        </a>
                    </div>
                </div>
            </div>
        </div>
    );
}
