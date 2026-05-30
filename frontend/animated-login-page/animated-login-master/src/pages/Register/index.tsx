import { useNavigate } from 'react-router-dom';
import { Button, Form, Input, message } from 'antd';
import { useState } from 'react';
import {
    EyeInvisibleOutlined,
    EyeOutlined,
    LockOutlined,
    UserOutlined,
    MailOutlined,
} from '@ant-design/icons';
import { register } from '../../services/api';
import { AnimatedCharacters } from '../../components/AnimatedCharacters';

import styles from './index.module.css';

export default function Register() {
    const navigate = useNavigate();
    const [loading, setLoading] = useState(false);
    const [form] = Form.useForm();
    const [showPassword, setShowPassword] = useState(false);
    const [isTyping, setIsTyping] = useState(false);
    const [passwordValue, setPasswordValue] = useState('');
    const [error, setError] = useState('');

    const handleRegister = async (values: {
        email: string;
        username: string;
        password: string;
        confirmPassword: string;
    }) => {
        setLoading(true);
        setError('');
        try {
            const { access_token, user } = await register({
                email: values.email,
                username: values.username,
                password: values.password,
            });
            localStorage.setItem('access_token', access_token);
            message.success(`注册成功，欢迎 ${user.username}！`);
            setTimeout(() => {
                window.location.href = '/';
            }, 500);
        } catch (err) {
            const errorMsg = err instanceof Error ? err.message : '注册失败，请重试';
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

            {/* 右侧：注册表单 */}
            <div className={styles.rightPanel}>
                <div className={styles.blob1} />
                <div className={styles.blob2} />
                <div className={styles.blob3} />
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
                        <h1 className={styles.formTitle}>来，先认识一下</h1>
                        <p className={styles.formSubtitle}>
                            所有的有趣，都从这一步开始
                        </p>
                    </div>

                    <Form
                        form={form}
                        name="register"
                        onFinish={handleRegister}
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
                            />
                        </Form.Item>

                        <div className={styles.fieldLabel}>用户名</div>
                        <Form.Item
                            name="username"
                            rules={[
                                { required: true, message: '请输入用户名' },
                                { min: 3, message: '用户名长度不能少于3个字符' },
                                {
                                    pattern: /^[a-zA-Z0-9_-]+$/,
                                    message: '用户名只能包含字母、数字、下划线和连字符',
                                },
                            ]}
                        >
                            <Input
                                prefix={
                                    <UserOutlined className={styles.prefixIcon} />
                                }
                                placeholder="输入您的用户名"
                                onFocus={() => setIsTyping(true)}
                                onBlur={() => setIsTyping(false)}
                            />
                        </Form.Item>

                        <div className={styles.fieldLabel}>密码</div>
                        <Form.Item
                            name="password"
                            rules={[
                                { required: true, message: '请输入密码' },
                                { min: 8, message: '密码长度不能少于8个字符' },
                                {
                                    pattern: /^(?=.*[A-Za-z])(?=.*\d)/,
                                    message: '密码必须包含字母和数字',
                                },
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

                        <div className={styles.fieldLabel}>确认密码</div>
                        <Form.Item
                            name="confirmPassword"
                            rules={[
                                { required: true, message: '请确认密码' },
                                ({ getFieldValue }) => ({
                                    validator(_, value) {
                                        if (
                                            !value ||
                                            getFieldValue('password') === value
                                        ) {
                                            return Promise.resolve();
                                        }
                                        return Promise.reject(
                                            new Error('两次输入的密码不一致')
                                        );
                                    },
                                }),
                            ]}
                        >
                            <Input
                                prefix={
                                    <LockOutlined className={styles.prefixIcon} />
                                }
                                type={showPassword ? 'text' : 'password'}
                                placeholder="再次输入您的密码"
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
                                {loading ? '正在降落...' : '开启旅程'}
                            </Button>
                        </Form.Item>
                    </Form>

                    <div className={styles.signupRow}>
                        已有账号？{' '}
                        <a
                            href="#"
                            className={styles.signupLink}
                            onClick={(e) => {
                                e.preventDefault();
                                navigate('/login');
                            }}
                        >
                            直接登录
                        </a>
                    </div>
                </div>
            </div>
        </div>
    );
}
