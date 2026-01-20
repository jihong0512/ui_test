import React, { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Modal, Form, Input, Select, message, Tabs, Progress, Image, Drawer, Popconfirm, Tooltip, Spin, Empty, Tag, Space, Descriptions, Alert } from 'antd';
import { PlusOutlined, PlayCircleOutlined, PauseCircleOutlined, CloseCircleOutlined, ReloadOutlined, EyeOutlined, DeleteOutlined, RedoOutlined, WarningOutlined, MedicineBoxOutlined } from '@ant-design/icons';
import api from '../services/api';

const TestTasks: React.FC = () => {
  const navigate = useNavigate();
  const [testTasks, setTestTasks] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();
  const [activeTab, setActiveTab] = useState('web');
  const [screenshotDrawerVisible, setScreenshotDrawerVisible] = useState(false);
  const [currentTaskScreenshots, setCurrentTaskScreenshots] = useState<any[]>([]);
  const [screenshotLoading, setScreenshotLoading] = useState(false);
  const [createSubmitting, setCreateSubmitting] = useState(false);
  const [projects, setProjects] = useState<any[]>([]);
  const [projectsLoading, setProjectsLoading] = useState(false);
  const [taskDetailVisible, setTaskDetailVisible] = useState(false);
  const [currentTaskDetail, setCurrentTaskDetail] = useState<any>(null);
  const [taskDetailLoading, setTaskDetailLoading] = useState(false);
  const [testCasesDetail, setTestCasesDetail] = useState<any[]>([]);
  const [testCasesLoading, setTestCasesLoading] = useState(false);

  const pollingIntervalIdRef = useRef<NodeJS.Timeout | null>(null);
  const consecutiveErrorsRef = useRef(0);
  const MAX_CONSECUTIVE_ERRORS = 3;

  useEffect(() => {
    let isMounted = true;
    
    const loadWithRetry = async (silent: boolean = false) => {
      if (!isMounted) return;
      
      setLoading(true);
      try {
        const data = await api.getTestTasks(undefined, activeTab);
        setTestTasks(data || []);
        
        consecutiveErrorsRef.current = 0;
        
        const hasActiveTasks = (data || []).some((task: any) => 
          task.status === 'running' || task.status === 'paused' || task.status === 'pending'
        );
        
        if (!hasActiveTasks && pollingIntervalIdRef.current) {
          clearInterval(pollingIntervalIdRef.current);
          pollingIntervalIdRef.current = null;
        }
        
        if (hasActiveTasks && !pollingIntervalIdRef.current) {
          pollingIntervalIdRef.current = setInterval(() => {
            loadWithRetry(true);
          }, 5000);
        }
      } catch (error: any) {
        console.error('Failed to load test tasks:', error);
        
        const newErrorCount = consecutiveErrorsRef.current + 1;
        consecutiveErrorsRef.current = newErrorCount;
        
        if (!silent) {
          message.error(error.response?.data?.detail || '加载任务列表失败');
        }
        
        if (newErrorCount >= MAX_CONSECUTIVE_ERRORS && pollingIntervalIdRef.current) {
          clearInterval(pollingIntervalIdRef.current);
          pollingIntervalIdRef.current = null;
          if (!silent) {
            message.warning('任务加载连续失败，已停止自动刷新。请手动刷新或检查网络连接。');
          }
        }
        
        setTestTasks([]);
      } finally {
        setLoading(false);
      }
    };
    
    loadWithRetry();
    
    return () => {
      isMounted = false;
      if (pollingIntervalIdRef.current) {
        clearInterval(pollingIntervalIdRef.current);
        pollingIntervalIdRef.current = null;
      }
    };
  }, [activeTab]);

  const loadTestTasks = async (platform: string) => {
    setLoading(true);
    try {
      const data = await api.getTestTasks(undefined, platform);
      setTestTasks(data || []);
      consecutiveErrorsRef.current = 0;
    } catch (error: any) {
      console.error('Failed to load test tasks:', error);
      message.error(error.response?.data?.detail || '加载任务列表失败');
      setTestTasks([]);
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async () => {
    try {
      const values = await form.validateFields();
      setCreateSubmitting(true);

      const formattedTestCaseIds = values.test_case_ids
        ? (Array.isArray(values.test_case_ids)
            ? values.test_case_ids.map((id: any) => Number(id)).filter((id: number) => !Number.isNaN(id))
            : String(values.test_case_ids || '')
                .split(',')
                .map((id) => Number(id.trim()))
                .filter((id) => !Number.isNaN(id)))
        : null;

      const payload: any = {
        ...values,
        test_case_ids: formattedTestCaseIds && formattedTestCaseIds.length > 0 ? formattedTestCaseIds : null,
      };

      if (values.project_id !== undefined && values.project_id !== null && values.project_id !== '') {
        payload.project_id = Number(values.project_id);
      } else {
        payload.project_id = null;
      }

      await api.createTestTask(payload);
      message.success('任务创建成功');
      setModalVisible(false);
      form.resetFields();
      setTimeout(() => {
        loadTestTasks(activeTab);
      }, 100);
    } catch (error) {
      message.error('创建任务失败');
    } finally {
      setCreateSubmitting(false);
    }
  };

  const handleStart = async (id: number) => {
    try {
      await api.startTestTask(id);
      message.success('任务已启动');
      loadTestTasks(activeTab);
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || error.message || '启动任务失败';
      message.error(errorMessage);
      console.error('启动任务失败:', error);
    }
  };

  const handlePause = async (id: number) => {
    try {
      await api.pauseTestTask(id);
      message.success('任务已暂停');
      loadTestTasks(activeTab);
    } catch (error) {
      message.error('暂停任务失败');
    }
  };

  const handleCancel = async (id: number) => {
    try {
      await api.cancelTestTask(id);
      message.success('任务已取消');
      loadTestTasks(activeTab);
    } catch (error) {
      message.error('取消任务失败');
    }
  };

  const handleRetry = async (id: number) => {
    try {
      await api.retryTestTask(id);
      message.success('任务已重试');
      loadTestTasks(activeTab);
    } catch (error) {
      message.error('重试任务失败');
    }
  };

  const handleResume = async (id: number) => {
    try {
      await api.resumeTestTask(id);
      message.success('任务已恢复');
      loadTestTasks(activeTab);
    } catch (error) {
      message.error('恢复任务失败');
    }
  };

  const handleDelete = async (id: number) => {
    Modal.confirm({
      title: '确认删除',
      content: '确定要删除这个任务吗？',
      onOk: async () => {
        try {
          await api.deleteTestTask(id);
          message.success('任务已删除');
          loadTestTasks(activeTab);
        } catch (error: any) {
          if (error.response?.status === 404) {
            message.success('任务已删除');
            loadTestTasks(activeTab);
          } else {
            message.error(error.response?.data?.detail || '删除任务失败');
          }
        }
      },
    });
  };

  const handleViewScreenshots = async (taskId: number) => {
    setScreenshotLoading(true);
    setScreenshotDrawerVisible(true);
    try {
      const screenshots = await api.getTaskScreenshots(taskId);
      setCurrentTaskScreenshots(screenshots);
    } catch (error) {
      message.error('获取截图列表失败');
      setScreenshotDrawerVisible(false);
    } finally {
      setScreenshotLoading(false);
    }
  };

  const handleViewReport = async (record: any) => {
    try {
      const reportUrl = `${process.env.REACT_APP_API_URL || 'http://localhost:8007'}/api/v1/test-reports/task/${record.id}/view`;
      window.open(reportUrl, '_blank');
    } catch (error) {
      message.error('查看报告失败');
    }
  };

  const handleViewTaskDetail = async (taskId: number) => {
    setTaskDetailLoading(true);
    setTaskDetailVisible(true);
    try {
      const detail = await api.getTestTask(taskId);
      setCurrentTaskDetail(detail);
      
      // 如果有测试用例ID，加载测试用例详情
      if (detail.test_case_ids && detail.test_case_ids.length > 0) {
        setTestCasesLoading(true);
        try {
          const testCasePromises = detail.test_case_ids.map((id: number) => 
            api.getTestCase(id).catch(() => null)
          );
          const testCases = await Promise.all(testCasePromises);
          setTestCasesDetail(testCases.filter(tc => tc !== null));
        } catch (error) {
          console.error('加载测试用例详情失败:', error);
        } finally {
          setTestCasesLoading(false);
        }
      } else {
        setTestCasesDetail([]);
      }
    } catch (error: any) {
      message.error(error.response?.data?.detail || '获取任务详情失败');
      setTaskDetailVisible(false);
    } finally {
      setTaskDetailLoading(false);
    }
  };

  const handleCheckHealth = async (id: number) => {
    try {
      const healthStatus = await api.checkTaskHealth(id);
      if (healthStatus.is_stuck) {
        Modal.confirm({
          title: '任务可能卡住',
          content: (
            <div>
              <p><strong>原因：</strong>{healthStatus.stuck_reason}</p>
              <p><strong>运行时间：</strong>{healthStatus.running_time_seconds ? `${(healthStatus.running_time_seconds / 3600).toFixed(1)} 小时` : '未知'}</p>
              <p><strong>进度：</strong>{healthStatus.progress}%</p>
              <p>是否要恢复此任务？</p>
            </div>
          ),
          okText: '恢复',
          cancelText: '取消',
          onOk: () => handleRecover(id, 'cancel'),
        });
      } else {
        message.success('任务运行正常');
      }
    } catch (error: any) {
      message.error(error.response?.data?.detail || '检查任务健康状态失败');
    }
  };

  const handleRecover = async (id: number, action: 'cancel' | 'retry' = 'cancel') => {
    try {
      const result = await api.recoverStuckTask(id, action);
      message.success(result.message || '任务已恢复');
      loadTestTasks(activeTab);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '恢复任务失败');
    }
  };

  const isTaskPossiblyStuck = (task: any) => {
    if (task.status !== 'running') return false;
    
    if (task.started_at) {
      const startedAt = new Date(task.started_at);
      const now = new Date();
      const runningTime = (now.getTime() - startedAt.getTime()) / 1000 / 3600;
      
      if ((runningTime > 1 && task.progress === 0) || runningTime > 2) {
        return true;
      }
    }
    
    if (task.updated_at) {
      const updatedAt = new Date(task.updated_at);
      const now = new Date();
      const lastUpdate = (now.getTime() - updatedAt.getTime()) / 1000 / 60;
      
      if (lastUpdate > 30) {
        return true;
      }
    }
    
    return false;
  };

  const loadProjects = async (platform?: string) => {
    setProjectsLoading(true);
    try {
      const data = await api.getProjects(platform);
      setProjects(data || []);
    } catch (error) {
      console.error('Failed to load projects:', error);
      setProjects([]);
    } finally {
      setProjectsLoading(false);
    }
  };

  const handleModalOpen = () => {
    setModalVisible(true);
    form.resetFields();
    loadProjects();
  };

  const handlePlatformChange = (platform: string) => {
    form.setFieldsValue({ project_id: undefined });
  };

  // 按状态分组任务
  const groupTasksByStatus = (tasks: any[]) => {
    const groups = {
      pending: [] as any[],
      running: [] as any[],
      success: [] as any[],
      failed: [] as any[],
    };

    tasks.forEach((task) => {
      if (task.status === 'pending') {
        groups.pending.push(task);
      } else if (task.status === 'running' || task.status === 'paused') {
        groups.running.push(task);
      } else if (task.status === 'completed') {
        groups.success.push(task);
      } else if (task.status === 'failed' || task.status === 'cancelled') {
        groups.failed.push(task);
      }
    });

    return groups;
  };

  const renderTaskCard = (task: any) => {
    const isStuck = isTaskPossiblyStuck(task);
    
    return (
      <div key={task.id} className="pipeline-card">
        <div className="pipeline-card-title">{task.name}</div>
        <div className="pipeline-card-meta">
          <span>ID: {task.id}</span>
          <Tag color={task.task_type === 'crawl' ? 'blue' : 'green'}>
            {task.task_type === 'crawl' ? '爬取任务' : '测试任务'}
          </Tag>
        </div>
        {task.task_type === 'crawl' && (
          <div className="pipeline-card-meta" style={{ marginTop: 4 }}>
            <span>截图: {task.screenshot_count || 0} / {task.total_screenshots || 0}</span>
          </div>
        )}
        {task.status === 'running' && (
          <>
            <div className="progress-bar-wrapper" style={{ marginTop: 12 }}>
              <div className="progress-bar-fill" style={{ width: `${task.progress || 0}%` }}></div>
            </div>
            <div className="progress-text">
              <span>进度: {task.progress || 0}%</span>
            </div>
          </>
        )}
        {isStuck && (
          <div style={{ marginTop: 8 }}>
            <Tooltip title="任务可能卡住，建议检查健康状态">
              <Tag color="red" icon={<WarningOutlined />}>可能卡住</Tag>
            </Tooltip>
          </div>
        )}
        {task.status === 'failed' && task.error_message && (
          <div style={{ marginTop: 12, padding: 8, background: '#fee', border: '1px solid #fcc', borderRadius: 4 }}>
            <div style={{ fontSize: 12, fontWeight: 'bold', color: '#c33', marginBottom: 4 }}>失败原因：</div>
            <div style={{ fontSize: 11, color: '#666', wordBreak: 'break-word', maxHeight: 60, overflow: 'auto' }}>
              {task.error_message}
            </div>
          </div>
        )}
        {task.status === 'failed' && task.error_detail && (
          <div style={{ marginTop: 8 }}>
            <Button
              size="small"
              type="link"
              onClick={() => {
                Modal.info({
                  title: '错误详情',
                  width: 800,
                  content: (
                    <div style={{ maxHeight: 400, overflow: 'auto' }}>
                      <pre style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: 12 }}>
                        {task.error_detail}
                      </pre>
                    </div>
                  ),
                });
              }}
              style={{ fontSize: 11, padding: 0 }}
            >
              查看详细错误信息
            </Button>
          </div>
        )}
        <div className="pipeline-card-actions">
          {task.status === 'pending' && (
            <Button
              size="small"
              icon={<PlayCircleOutlined />}
              onClick={() => handleStart(task.id)}
              className="pipeline-card-btn pipeline-card-btn-primary"
            >
              启动
            </Button>
          )}
          {task.status === 'running' && (
            <>
              <Button
                size="small"
                icon={<PauseCircleOutlined />}
                onClick={() => handlePause(task.id)}
                className="pipeline-card-btn"
              >
                暂停
              </Button>
              <Button
                size="small"
                danger
                icon={<CloseCircleOutlined />}
                onClick={() => handleCancel(task.id)}
                className="pipeline-card-btn"
              >
                中止
              </Button>
              <Button
                size="small"
                icon={<MedicineBoxOutlined />}
                onClick={() => handleCheckHealth(task.id)}
                className="pipeline-card-btn"
              >
                健康检查
              </Button>
              {isStuck && (
                <Popconfirm
                  title="恢复卡住的任务"
                  description="选择恢复方式："
                  onConfirm={() => handleRecover(task.id, 'cancel')}
                  okText="取消任务"
                  cancelText="取消操作"
                >
                  <Button
                    size="small"
                    danger
                    icon={<WarningOutlined />}
                    className="pipeline-card-btn"
                  >
                    恢复
                  </Button>
                </Popconfirm>
              )}
            </>
          )}
          {task.status === 'paused' && (
            <>
              <Button
                size="small"
                icon={<RedoOutlined />}
                onClick={() => handleResume(task.id)}
                className="pipeline-card-btn pipeline-card-btn-primary"
              >
                继续
              </Button>
              <Button
                size="small"
                danger
                icon={<CloseCircleOutlined />}
                onClick={() => handleCancel(task.id)}
                className="pipeline-card-btn"
              >
                中止
              </Button>
            </>
          )}
          {['failed', 'cancelled'].includes(task.status) && (
            <Button
              size="small"
              icon={<ReloadOutlined />}
              onClick={() => handleRetry(task.id)}
              className="pipeline-card-btn pipeline-card-btn-primary"
            >
              重试
            </Button>
          )}
          {task.task_type === 'crawl' && (task.status === 'completed' || task.screenshot_count > 0) && (
            <Button
              size="small"
              icon={<EyeOutlined />}
              onClick={() => handleViewScreenshots(task.id)}
              className="pipeline-card-btn"
            >
              查看截图
            </Button>
          )}
          {task.task_type === 'test' && task.status === 'completed' && (
            <Button
              size="small"
              icon={<EyeOutlined />}
              onClick={() => handleViewReport(task)}
              className="pipeline-card-btn"
            >
              查看报告
            </Button>
          )}
          <Button
            size="small"
            icon={<EyeOutlined />}
            onClick={() => handleViewTaskDetail(task.id)}
            className="pipeline-card-btn"
          >
            查看详情
          </Button>
          <Button
            size="small"
            danger
            icon={<DeleteOutlined />}
            onClick={() => handleDelete(task.id)}
            className="pipeline-card-btn"
          >
            删除
          </Button>
        </div>
        <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
          创建时间: {new Date(task.created_at).toLocaleString('zh-CN')}
        </div>
      </div>
    );
  };

  const renderPipelineBoard = () => {
    const groupedTasks = groupTasksByStatus(testTasks);

    return (
      <div className="pipeline-board">
        <div className="pipeline-column">
          <div className="pipeline-column-header running">
            <div className="pipeline-column-title">
              <span>▶️ 运行中</span>
            </div>
            <div className="pipeline-column-count">{groupedTasks.running.length}</div>
          </div>
          {groupedTasks.running.length === 0 ? (
            <div style={{ textAlign: 'center', color: '#94a3b8', padding: '40px 0' }}>
              暂无运行任务
            </div>
          ) : (
            groupedTasks.running.map(renderTaskCard)
          )}
        </div>

        <div className="pipeline-column">
          <div className="pipeline-column-header success">
            <div className="pipeline-column-title">
              <span>✅ 成功</span>
            </div>
            <div className="pipeline-column-count">{groupedTasks.success.length}</div>
          </div>
          {groupedTasks.success.length === 0 ? (
            <div style={{ textAlign: 'center', color: '#94a3b8', padding: '40px 0' }}>
              暂无成功任务
            </div>
          ) : (
            groupedTasks.success.map(renderTaskCard)
          )}
        </div>

        <div className="pipeline-column">
          <div className="pipeline-column-header failed">
            <div className="pipeline-column-title">
              <span>❌ 失败</span>
            </div>
            <div className="pipeline-column-count">{groupedTasks.failed.length}</div>
          </div>
          {groupedTasks.failed.length === 0 ? (
            <div style={{ textAlign: 'center', color: '#94a3b8', padding: '40px 0' }}>
              暂无失败任务
            </div>
          ) : (
            groupedTasks.failed.map(renderTaskCard)
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="page-container">
      <div className="page-section">
        <div className="page-header">
          <h2 className="page-title">测试任务管理</h2>
          <Button 
            type="primary" 
            icon={<PlusOutlined />} 
            onClick={handleModalOpen}
            className="btn-primary-gradient"
          >
            创建任务
          </Button>
        </div>
        <Tabs
          activeKey={activeTab}
          onChange={setActiveTab}
          items={[
            {
              key: 'web',
              label: 'Web',
              children: loading ? (
                <div style={{ textAlign: 'center', padding: '60px 0' }}>
                  <Spin size="large" />
                </div>
              ) : testTasks.length === 0 ? (
                <Empty description="暂无任务" />
              ) : (
                renderPipelineBoard()
              ),
            },
            {
              key: 'android',
              label: 'Android',
              children: loading ? (
                <div style={{ textAlign: 'center', padding: '60px 0' }}>
                  <Spin size="large" />
                </div>
              ) : testTasks.length === 0 ? (
                <Empty description="暂无任务" />
              ) : (
                renderPipelineBoard()
              ),
            },
            {
              key: 'ios',
              label: 'iOS',
              children: loading ? (
                <div style={{ textAlign: 'center', padding: '60px 0' }}>
                  <Spin size="large" />
                </div>
              ) : testTasks.length === 0 ? (
                <Empty description="暂无任务" />
              ) : (
                renderPipelineBoard()
              ),
            },
          ]}
        />
      </div>

      <Modal
        title="创建测试任务"
        open={modalVisible}
        onOk={handleCreate}
        onCancel={() => setModalVisible(false)}
        confirmLoading={createSubmitting}
        okText="确定"
        cancelText="取消"
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="任务名称" rules={[{ required: true, message: '请输入任务名称' }]}>
            <Input placeholder="请输入任务名称" />
          </Form.Item>
          <Form.Item name="project_id" label="项目名称">
            <Select
              placeholder="请选择项目（可选）"
              allowClear
              showSearch
              optionFilterProp="children"
              loading={projectsLoading}
              filterOption={(input, option) =>
                (option?.children as unknown as string)?.toLowerCase().includes(input.toLowerCase())
              }
            >
              {projects.map((project) => (
                <Select.Option key={project.id} value={project.id}>
                  {project.name}
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="platform" label="平台" rules={[{ required: true, message: '请选择平台' }]}>
            <Select onChange={handlePlatformChange} placeholder="请选择平台">
              <Select.Option value="web">Web</Select.Option>
              <Select.Option value="android">Android</Select.Option>
              <Select.Option value="ios">iOS</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="test_case_ids" label="测试用例ID（逗号分隔）">
            <Input placeholder="1,2,3" />
          </Form.Item>
          <Form.Item name="execution_type" label="执行类型" initialValue="immediate">
            <Select>
              <Select.Option value="immediate">立即执行</Select.Option>
              <Select.Option value="scheduled">定时执行</Select.Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title="任务截图结果"
        placement="right"
        width={800}
        open={screenshotDrawerVisible}
        onClose={() => setScreenshotDrawerVisible(false)}
      >
        {screenshotLoading ? (
          <div style={{ textAlign: 'center', padding: '60px 0' }}>
            <Spin size="large" />
          </div>
        ) : (
          <div>
            {currentTaskScreenshots.length === 0 ? (
              <Empty description="暂无截图" />
            ) : (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '16px' }}>
                {currentTaskScreenshots.map((screenshot: any) => (
                  <div key={screenshot.id} style={{ border: '1px solid #ddd', padding: '8px', borderRadius: '4px' }}>
                    <Image
                      src={screenshot.presigned_url || screenshot.minio_path}
                      alt={screenshot.page_title || 'Screenshot'}
                      style={{ width: '100%', height: 'auto' }}
                    />
                    <div style={{ marginTop: '8px', fontSize: '12px' }}>
                      <div><strong>标题:</strong> {screenshot.page_title || 'N/A'}</div>
                      {screenshot.page_url && (
                        <div><strong>URL:</strong> {screenshot.page_url}</div>
                      )}
                      <div><strong>时间:</strong> {new Date(screenshot.created_at).toLocaleString('zh-CN')}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </Drawer>

      <Drawer
        title="任务详情"
        placement="right"
        width={900}
        open={taskDetailVisible}
        onClose={() => {
          setTaskDetailVisible(false);
          setCurrentTaskDetail(null);
        }}
      >
        {taskDetailLoading ? (
          <div style={{ textAlign: 'center', padding: '60px 0' }}>
            <Spin size="large" />
          </div>
        ) : currentTaskDetail ? (
          <div>
            <Descriptions title="基本信息" bordered column={2} style={{ marginBottom: 24 }}>
              <Descriptions.Item label="任务ID">{currentTaskDetail.id}</Descriptions.Item>
              <Descriptions.Item label="任务名称">{currentTaskDetail.name}</Descriptions.Item>
              <Descriptions.Item label="任务类型">
                <Tag color={currentTaskDetail.task_type === 'crawl' ? 'blue' : 'green'}>
                  {currentTaskDetail.task_type === 'crawl' ? '爬取任务' : '测试任务'}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={
                  currentTaskDetail.status === 'completed' ? 'success' :
                  currentTaskDetail.status === 'running' ? 'processing' :
                  currentTaskDetail.status === 'failed' ? 'error' :
                  currentTaskDetail.status === 'paused' ? 'warning' : 'default'
                }>
                  {currentTaskDetail.status}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="平台">{currentTaskDetail.platform || 'N/A'}</Descriptions.Item>
              <Descriptions.Item label="进度">{currentTaskDetail.progress || 0}%</Descriptions.Item>
              <Descriptions.Item label="创建时间">
                {currentTaskDetail.created_at ? new Date(currentTaskDetail.created_at).toLocaleString('zh-CN') : 'N/A'}
              </Descriptions.Item>
              <Descriptions.Item label="开始时间">
                {currentTaskDetail.started_at ? new Date(currentTaskDetail.started_at).toLocaleString('zh-CN') : 'N/A'}
              </Descriptions.Item>
              <Descriptions.Item label="完成时间">
                {currentTaskDetail.completed_at ? new Date(currentTaskDetail.completed_at).toLocaleString('zh-CN') : 'N/A'}
              </Descriptions.Item>
              <Descriptions.Item label="更新时间">
                {currentTaskDetail.updated_at ? new Date(currentTaskDetail.updated_at).toLocaleString('zh-CN') : 'N/A'}
              </Descriptions.Item>
            </Descriptions>

            {currentTaskDetail.device_info && (
              <Descriptions title="设备/环境信息" bordered column={1} style={{ marginBottom: 24 }}>
                <Descriptions.Item label="设备信息">
                  <pre style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: 12, margin: 0 }}>
                    {typeof currentTaskDetail.device_info === 'string' 
                      ? currentTaskDetail.device_info 
                      : JSON.stringify(currentTaskDetail.device_info, null, 2)}
                  </pre>
                </Descriptions.Item>
              </Descriptions>
            )}

            {currentTaskDetail.browser_config && (
              <Descriptions title="浏览器配置" bordered column={1} style={{ marginBottom: 24 }}>
                <Descriptions.Item label="配置信息">
                  <pre style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: 12, margin: 0 }}>
                    {typeof currentTaskDetail.browser_config === 'string' 
                      ? currentTaskDetail.browser_config 
                      : JSON.stringify(currentTaskDetail.browser_config, null, 2)}
                  </pre>
                </Descriptions.Item>
              </Descriptions>
            )}

            {currentTaskDetail.status === 'failed' && (
              <div style={{ marginBottom: 24 }}>
                <Alert
                  message="执行失败"
                  description={
                    <div>
                      {currentTaskDetail.error_message && (
                        <div style={{ marginBottom: 12 }}>
                          <div style={{ fontWeight: 'bold', marginBottom: 4 }}>失败原因：</div>
                          <div style={{ color: '#c33' }}>{currentTaskDetail.error_message}</div>
                        </div>
                      )}
                      {currentTaskDetail.error_detail && (
                        <div>
                          <div style={{ fontWeight: 'bold', marginBottom: 4 }}>详细错误：</div>
                          <pre style={{ 
                            whiteSpace: 'pre-wrap', 
                            wordBreak: 'break-word', 
                            fontSize: 11, 
                            background: '#f5f5f5', 
                            padding: 12, 
                            borderRadius: 4,
                            maxHeight: 300,
                            overflow: 'auto'
                          }}>
                            {currentTaskDetail.error_detail}
                          </pre>
                        </div>
                      )}
                      <div style={{ marginTop: 12, padding: 8, background: '#fff7e6', border: '1px solid #ffd591', borderRadius: 4 }}>
                        <div style={{ fontWeight: 'bold', marginBottom: 4 }}>可能的环境问题：</div>
                        <ul style={{ margin: 0, paddingLeft: 20 }}>
                          {currentTaskDetail.error_message && (
                            <>
                              {(currentTaskDetail.error_message.includes('allure') || 
                                currentTaskDetail.error_message.toLowerCase().includes('allure')) && (
                                <>
                                  <li style={{ color: '#c33', fontWeight: 'bold' }}>
                                    <strong>Allure 报告工具未安装或未配置</strong>
                                  </li>
                                  <li style={{ marginLeft: 20, marginTop: 4 }}>
                                    安装 Allure：<code style={{ background: '#f0f0f0', padding: '2px 4px', borderRadius: 2 }}>pip install allure-pytest</code> 或 <code style={{ background: '#f0f0f0', padding: '2px 4px', borderRadius: 2 }}>npm install -g allure-commandline</code>
                                  </li>
                                  <li style={{ marginLeft: 20, marginTop: 4 }}>
                                    检查 Allure 是否在系统 PATH 中：<code style={{ background: '#f0f0f0', padding: '2px 4px', borderRadius: 2 }}>allure --version</code>
                                  </li>
                                  <li style={{ marginLeft: 20, marginTop: 4 }}>
                                    如果使用 Docker，确保容器中安装了 Allure
                                  </li>
                                </>
                              )}
                              {(currentTaskDetail.error_message.includes('timeout') || 
                                currentTaskDetail.error_message.includes('超时')) && (
                                <li>网络超时或设备响应慢，检查网络连接和设备状态</li>
                              )}
                              {(currentTaskDetail.error_message.includes('connection') || 
                                currentTaskDetail.error_message.includes('连接')) && (
                                <li>设备连接失败，检查设备是否在线或ADB/WebDriver连接</li>
                              )}
                              {(currentTaskDetail.error_message.includes('element') || 
                                currentTaskDetail.error_message.includes('元素')) && (
                                <li>元素定位失败，可能是页面结构变化或加载时间不足</li>
                              )}
                              {(currentTaskDetail.error_message.includes('browser') || 
                                currentTaskDetail.error_message.includes('浏览器')) && (
                                <li>浏览器启动失败，检查浏览器驱动或浏览器版本</li>
                              )}
                              {(currentTaskDetail.error_message.includes('device') || 
                                currentTaskDetail.error_message.includes('设备')) && (
                                <li>设备不可用，检查设备连接和权限</li>
                              )}
                              {(currentTaskDetail.error_message.includes('environment') || 
                                currentTaskDetail.error_message.includes('环境')) && (
                                <li>环境检查失败，检查测试环境依赖是否完整安装</li>
                              )}
                            </>
                          )}
                          <li>检查测试环境配置是否正确（浏览器版本、设备型号等）</li>
                          <li>检查网络连接是否正常</li>
                          <li>检查测试脚本中的元素定位是否准确</li>
                        </ul>
                      </div>
                    </div>
                  }
                  type="error"
                  showIcon
                />
              </div>
            )}

            {currentTaskDetail.test_case_ids && (
              <div style={{ marginBottom: 24 }}>
                <Descriptions title="关联测试用例" bordered column={1} style={{ marginBottom: 16 }}>
                  <Descriptions.Item label="用例ID">
                    {Array.isArray(currentTaskDetail.test_case_ids) 
                      ? currentTaskDetail.test_case_ids.join(', ') 
                      : currentTaskDetail.test_case_ids}
                  </Descriptions.Item>
                  <Descriptions.Item label="用例数量">
                    {Array.isArray(currentTaskDetail.test_case_ids) 
                      ? currentTaskDetail.test_case_ids.length 
                      : 1} 个测试用例
                  </Descriptions.Item>
                </Descriptions>
                
                <Alert
                  message="测试任务说明"
                  description={
                    <div>
                      <p style={{ marginBottom: 8 }}>
                        <strong>测试任务包含的内容：</strong>
                      </p>
                      <ul style={{ marginBottom: 8, paddingLeft: 20 }}>
                        <li>测试任务会执行关联的测试用例的<strong>测试脚本</strong></li>
                        <li>测试脚本是Python代码，由AI生成或手动编写</li>
                        <li>执行结果包括：成功/失败状态、执行日志、截图、测试报告</li>
                        <li>任务执行时会按照测试用例的顺序依次执行脚本</li>
                      </ul>
                      <p style={{ margin: 0, color: '#666', fontSize: 12 }}>
                        <strong>注意：</strong>测试任务不是生成脚本的结果，而是<strong>执行测试脚本</strong>的结果。
                      </p>
                    </div>
                  }
                  type="info"
                  showIcon
                  style={{ marginBottom: 16 }}
                />

                {testCasesLoading ? (
                  <div style={{ textAlign: 'center', padding: '20px 0' }}>
                    <Spin size="small" /> 加载测试用例详情中...
                  </div>
                ) : testCasesDetail.length > 0 ? (
                  <div>
                    {testCasesDetail.map((testCase: any, index: number) => (
                      <div key={testCase.id} style={{ marginBottom: 16, border: '1px solid #e8e8e8', borderRadius: 4, padding: 12 }}>
                        <div style={{ marginBottom: 8 }}>
                          <Tag color="blue" style={{ marginRight: 8 }}>用例 {index + 1}</Tag>
                          <strong>{testCase.name || `测试用例 #${testCase.id}`}</strong>
                        </div>
                        {testCase.description && (
                          <div style={{ marginBottom: 8, fontSize: 12, color: '#666' }}>
                            {testCase.description}
                          </div>
                        )}
                        {testCase.script_content ? (
                          <div>
                            <div style={{ marginBottom: 4, fontSize: 12, fontWeight: 'bold' }}>测试脚本：</div>
                            <pre style={{ 
                              background: '#f5f5f5', 
                              padding: 12, 
                              borderRadius: 4, 
                              maxHeight: 200, 
                              overflow: 'auto',
                              fontSize: 11,
                              whiteSpace: 'pre-wrap',
                              wordBreak: 'break-word'
                            }}>
                              {testCase.script_content}
                            </pre>
                          </div>
                        ) : (
                          <div style={{ color: '#999', fontSize: 12 }}>该测试用例暂无脚本内容</div>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div style={{ textAlign: 'center', padding: '20px 0', color: '#999' }}>
                    无法加载测试用例详情
                  </div>
                )}
              </div>
            )}

            {currentTaskDetail.execution_config && (
              <Descriptions title="执行配置" bordered column={1}>
                <Descriptions.Item label="配置信息">
                  <pre style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: 12, margin: 0 }}>
                    {typeof currentTaskDetail.execution_config === 'string' 
                      ? currentTaskDetail.execution_config 
                      : JSON.stringify(currentTaskDetail.execution_config, null, 2)}
                  </pre>
                </Descriptions.Item>
              </Descriptions>
            )}
          </div>
        ) : (
          <Empty description="暂无任务详情" />
        )}
      </Drawer>
    </div>
  );
};

export default TestTasks;
