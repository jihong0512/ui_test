import React, { useEffect, useState } from 'react';
import { Row, Col, Spin } from 'antd';
import {
  ProjectOutlined,
  PictureOutlined,
  FileTextOutlined,
  PlayCircleOutlined,
  LaptopOutlined,
  AndroidOutlined,
  AppleOutlined,
  ExperimentOutlined,
  ScheduleOutlined,
  CodeOutlined,
  CloudServerOutlined,
  DatabaseOutlined,
  RobotOutlined,
} from '@ant-design/icons';
import api from '../services/api';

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

  const features = [
    {
      title: 'Web 智能遍历',
      description: 'Playwright + Midscene 深度协同，支持多轮遍历、优先级排序和全页截图',
      icon: <LaptopOutlined />,
      badge: 'Web',
      type: 'web',
    },
    {
      title: 'Android 全链路自动化',
      description: 'Appium + Midscene + ADB 设备管理，自动脚本生成、回放和差异截图',
      icon: <AndroidOutlined />,
      badge: 'Android',
      type: 'android',
    },
    {
      title: 'iOS WDA 场景复现',
      description: 'midscene-python-ios SDK 集成 WDA，支持真机遍历、脚本导出与截图分析',
      icon: <AppleOutlined />,
      badge: 'iOS',
      type: 'ios',
    },
    {
      title: 'AI 场景理解',
      description: 'Qwen-VL-Plus、DeepSeek、YOLOv8、PaddleOCR 多模态组合，智能识别控件与意图',
      icon: <ExperimentOutlined />,
      badge: 'AI',
      type: 'ai',
    },
    {
      title: '用例与脚本资产',
      description: '统一管理 Web/Android/iOS 用例，支持 AI 生成、在线编辑、版本快照与对比',
      icon: <FileTextOutlined />,
      badge: 'TestOps',
      type: 'testops',
    },
    {
      title: '任务调度与执行',
      description: 'Celery + Redis 统一调度，实时进度、失败重试、Allure 报告一体化',
      icon: <ScheduleOutlined />,
      badge: 'Scheduler',
      type: 'scheduler',
    },
  ];

  const technologies = [
    {
      name: '前端体验层',
      description: 'React 18 + TypeScript + Ant Design 打造响应式、数据驱动的控制台体验。',
      icon: <CodeOutlined />,
      stack: ['React 18', 'TypeScript', 'Ant Design', 'Axios'],
    },
    {
      name: '后端服务层',
      description: 'FastAPI + SQLAlchemy + Celery/Redis 构建高并发 API、任务与调度体系。',
      icon: <CloudServerOutlined />,
      stack: ['FastAPI', 'SQLAlchemy', 'Celery', 'Redis'],
    },
    {
      name: '数据与存储',
      description: 'MySQL + Milvus + MinIO/Chroma 提供结构化与向量化数据双引擎。',
      icon: <DatabaseOutlined />,
      stack: ['MySQL', 'Milvus', 'MinIO', 'ChromaDB'],
    },
    {
      name: 'AI 智能引擎',
      description: 'Qwen-VL-Plus、DeepSeek、YOLOv8、PaddleOCR 组成视觉 + 语言多模态链路。',
      icon: <RobotOutlined />,
      stack: ['Qwen-VL-Plus', 'DeepSeek', 'YOLOv8', 'PaddleOCR'],
    },
  ];

  if (loading) {
    return (
      <div className="page-container" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Spin size="large" />
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="page-section">
        <h1 className="page-title">数据概览</h1>
        <div className="stats-grid">
          <div className="stat-card">
            <div className="stat-icon">
              <ProjectOutlined />
            </div>
            <div className="stat-value">{stats.projects}</div>
            <div className="stat-label">项目总数</div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <PictureOutlined />
            </div>
            <div className="stat-value">{stats.screenshots}</div>
            <div className="stat-label">截图总数</div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <FileTextOutlined />
            </div>
            <div className="stat-value">{stats.testCases}</div>
            <div className="stat-label">测试用例</div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <PlayCircleOutlined />
            </div>
            <div className="stat-value">{stats.testTasks}</div>
            <div className="stat-label">测试任务</div>
          </div>
        </div>
      </div>

      <div className="page-section">
        <h2 className="page-title" style={{ fontSize: 24 }}>核心功能</h2>
        <div className="feature-cards-grid">
          {features.map((feature, index) => (
            <div className="feature-card" key={index}>
              <div className="feature-card-badge">{feature.badge}</div>
              <div className={`feature-card-icon ${feature.type}`}>
                {feature.icon}
              </div>
              <h3 className="feature-card-title">{feature.title}</h3>
              <p className="feature-card-desc">{feature.description}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="page-section">
        <h2 className="page-title" style={{ fontSize: 24 }}>技术架构</h2>
        <div className="tech-cards-grid">
          {technologies.map((tech, index) => (
            <div className="tech-card" key={index}>
              <div className="tech-card-icon">{tech.icon}</div>
              <h3 className="tech-card-name">{tech.name}</h3>
              <p className="tech-card-desc">{tech.description}</p>
              <div className="tech-card-stack">
                {tech.stack.map((item) => (
                  <span key={item}>{item}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
