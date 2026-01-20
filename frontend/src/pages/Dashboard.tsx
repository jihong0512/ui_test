import React, { useEffect, useState } from 'react';
import { Card, Row, Col, Statistic, Tag } from 'antd';
import {
  ProjectOutlined,
  PictureOutlined,
  FileTextOutlined,
  PlayCircleOutlined,
  RobotOutlined,
  LaptopOutlined,
  AndroidOutlined,
  AppleOutlined,
  ExperimentOutlined,
  ScheduleOutlined,
} from '@ant-design/icons';
import api from '../services/api';
import './Dashboard.css';

const Dashboard: React.FC = () => {
  const [stats, setStats] = useState({
    projects: 0,
    screenshots: 0,
    testCases: 0,
    testTasks: 0,
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [projects, screenshots, testCasesResponse, testTasks] = await Promise.all([
        api.getProjects(),
        api.getScreenshots(),
        api.getTestCases(undefined, undefined, undefined, undefined, undefined, 1, 1),
        api.getTestTasks(),
      ]);

      const testCasesCount = Array.isArray(testCasesResponse)
        ? testCasesResponse.length
        : typeof testCasesResponse?.total === 'number'
          ? testCasesResponse.total
          : Array.isArray(testCasesResponse?.items)
            ? testCasesResponse.items.length
            : 0;

      setStats({
        projects: projects.length,
        screenshots: screenshots.length,
        testCases: testCasesCount,
        testTasks: testTasks.length,
      });
    } catch (error) {
      console.error('Failed to load dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  // 功能特性数据
  const features = [
    {
      title: 'Web 智能遍历',
      description: 'Playwright + Midscene 深度协同，支持多轮遍历、优先级排序和全页截图',
      icon: <LaptopOutlined />,
      badge: 'Web',
      gradient: 'linear-gradient(135deg, #1fa2ff 0%, #12d8fa 50%, #a6ffcb 100%)',
    },
    {
      title: 'Android 全链路自动化',
      description: 'Appium + Midscene + ADB 设备管理，自动脚本生成、回放和差异截图',
      icon: <AndroidOutlined />,
      badge: 'Android',
      gradient: 'linear-gradient(135deg, #f6d365 0%, #fda085 100%)',
    },
    {
      title: 'iOS WDA 场景复现',
      description: 'midscene-python-ios SDK 集成 WDA，支持真机遍历、脚本导出与截图分析',
      icon: <AppleOutlined />,
      badge: 'iOS',
      gradient: 'linear-gradient(135deg, #c471f5 0%, #fa71cd 100%)',
    },
    {
      title: 'AI 场景理解',
      description: 'Qwen-VL-Plus、DeepSeek、YOLOv8、PaddleOCR 多模态组合，智能识别控件与意图',
      icon: <ExperimentOutlined />,
      badge: 'AI',
      gradient: 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)',
    },
    {
      title: '用例与脚本资产',
      description: '统一管理 Web/Android/iOS 用例，支持 AI 生成、在线编辑、版本快照与对比',
      icon: <FileTextOutlined />,
      badge: 'TestOps',
      gradient: 'linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)',
    },
    {
      title: '任务调度与执行',
      description: 'Celery + Redis 统一调度，实时进度、失败重试、Allure 报告一体化',
      icon: <ScheduleOutlined />,
      badge: 'Scheduler',
      gradient: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
    },
  ];

  // 技术栈数据
  const technologies = [
    {
      name: '前端体验层',
      description: 'React 18 + TypeScript + Ant Design 打造响应式、数据驱动的控制台体验。',
      tag: 'Frontend',
      stack: ['React 18', 'TypeScript', 'Ant Design', 'Axios'],
      image: `${process.env.PUBLIC_URL}/images/tech/frontend.svg`,
      gradient: 'linear-gradient(135deg, rgba(31,162,255,0.95) 0%, rgba(166,255,203,0.95) 100%)',
    },
    {
      name: '后端服务层',
      description: 'FastAPI + SQLAlchemy + Celery/Redis 构建高并发 API、任务与调度体系。',
      tag: 'Backend',
      stack: ['FastAPI', 'SQLAlchemy', 'Celery', 'Redis'],
      image: `${process.env.PUBLIC_URL}/images/tech/backend.svg`,
      gradient: 'linear-gradient(135deg, rgba(246,211,101,0.95) 0%, rgba(253,160,133,0.95) 100%)',
    },
    {
      name: '数据与存储',
      description: 'MySQL + Milvus + MinIO/Chroma 提供结构化与向量化数据双引擎。',
      tag: 'Data',
      stack: ['MySQL', 'Milvus', 'MinIO', 'ChromaDB'],
      image: `${process.env.PUBLIC_URL}/images/tech/data.svg`,
      gradient: 'linear-gradient(135deg, rgba(79,172,254,0.95) 0%, rgba(0,242,254,0.95) 100%)',
    },
    {
      name: 'AI 智能引擎',
      description: 'Qwen-VL-Plus、DeepSeek、YOLOv8、PaddleOCR 组成视觉 + 语言多模态链路。',
      tag: 'AI Engine',
      stack: ['Qwen-VL-Plus', 'DeepSeek', 'YOLOv8', 'PaddleOCR'],
      image: `${process.env.PUBLIC_URL}/images/tech/ai.svg`,
      gradient: 'linear-gradient(135deg, rgba(196,113,245,0.95) 0%, rgba(250,113,205,0.95) 100%)',
    },
  ];

  return (
    <div className="dashboard-container">
      {/* 统计卡片 */}
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="项目总数"
              value={stats.projects}
              prefix={<ProjectOutlined />}
              valueStyle={{ color: '#3f8600' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="截图总数"
              value={stats.screenshots}
              prefix={<PictureOutlined />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="测试用例"
              value={stats.testCases}
              prefix={<FileTextOutlined />}
              valueStyle={{ color: '#cf1322' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="测试任务"
              value={stats.testTasks}
              prefix={<PlayCircleOutlined />}
              valueStyle={{ color: '#722ed1' }}
            />
          </Card>
        </Col>
      </Row>

      {/* 功能特性卡片 */}
      <Card title="项目功能特性" style={{ marginTop: 24 }}>
        <Row gutter={[16, 16]}>
          {features.map((feature, index) => (
            <Col xs={24} md={12} lg={8} key={index}>
              <Card
                className="feature-card"
                hoverable
                style={{
                  height: '100%',
                  background: feature.gradient,
                  border: 'none',
                  color: '#fff',
                }}
              >
                <div className="feature-badge">
                  <Tag color="rgba(255, 255, 255, 0.25)" style={{ border: 'none', color: '#fff' }}>
                    {feature.badge}
                  </Tag>
                </div>
                <div className="feature-icon" style={{ fontSize: 48, marginBottom: 16 }}>
                  {feature.icon}
                </div>
                <h3 style={{ color: '#fff', marginBottom: 8, fontSize: 18 }}>
                  {feature.title}
                </h3>
                <p style={{ color: 'rgba(255, 255, 255, 0.9)', fontSize: 14, margin: 0 }}>
                  {feature.description}
                </p>
              </Card>
            </Col>
          ))}
        </Row>
      </Card>

      {/* 关键技术卡片 */}
      <Card title="核心技术栈" style={{ marginTop: 24 }}>
        <Row gutter={[16, 16]}>
          {technologies.map((tech, index) => (
            <Col xs={24} sm={12} lg={8} key={index}>
              <Card
                className="tech-card"
                hoverable
                style={{
                  height: '100%',
                  background: tech.gradient,
                  border: 'none',
                  color: '#fff',
                }}
                cover={
                  <div className="tech-cover">
                    <img src={tech.image} alt={`${tech.name} illustration`} />
                  </div>
                }
              >
                <div className="tech-tag">
                  <Tag color="rgba(0, 0, 0, 0.45)" style={{ border: 'none', color: '#fff' }}>
                    {tech.tag}
                  </Tag>
                </div>
                <div className="tech-icon" style={{ fontSize: 56, marginBottom: 16 }}>
                  <RobotOutlined />
                </div>
                <h2 style={{ color: '#fff', marginBottom: 8, fontSize: 24, fontWeight: 'bold' }}>
                  {tech.name}
                </h2>
                <p style={{ color: 'rgba(255, 255, 255, 0.9)', fontSize: 16, margin: 0 }}>
                  {tech.description}
                </p>
                <div className="tech-stack">
                  {tech.stack.map((item) => (
                    <span key={item}>{item}</span>
                  ))}
                </div>
              </Card>
            </Col>
          ))}
        </Row>
      </Card>
    </div>
  );
};

export default Dashboard;

