import React, { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Table, Button, Space, Tag, Modal, Form, Input, Select, message, Tabs, Progress, Image, Drawer, Popconfirm, Tooltip } from 'antd';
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

  const pollingIntervalIdRef = useRef<NodeJS.Timeout | null>(null);
  const consecutiveErrorsRef = useRef(0);
  const MAX_CONSECUTIVE_ERRORS = 3; // 连续失败3次后停止轮询

  useEffect(() => {
    let isMounted = true;
    
    const loadWithRetry = async (silent: boolean = false) => {
      if (!isMounted) return;
      
      setLoading(true);
      try {
        const data = await api.getTestTasks(undefined, activeTab);
        setTestTasks(data || []);
        
        // 重置错误计数
        consecutiveErrorsRef.current = 0;
        
        // 检查是否有运行中的任务
        const hasActiveTasks = (data || []).some((task: any) => 
          task.status === 'running' || task.status === 'paused' || task.status === 'pending'
        );
        
        // 如果没有运行中的任务，停止轮询
        if (!hasActiveTasks && pollingIntervalIdRef.current) {
          clearInterval(pollingIntervalIdRef.current);
          pollingIntervalIdRef.current = null;
        }
        
        // 如果有运行中的任务且没有在轮询，启动轮询
        if (hasActiveTasks && !pollingIntervalIdRef.current) {
          pollingIntervalIdRef.current = setInterval(() => {
            loadWithRetry(true); // 静默轮询
          }, 5000);
        }
      } catch (error: any) {
        console.error('Failed to load test tasks:', error);
        
        const newErrorCount = consecutiveErrorsRef.current + 1;
        consecutiveErrorsRef.current = newErrorCount;
        
        if (!silent) {
          message.error(error.response?.data?.detail || '加载任务列表失败');
        }
        
        // 连续失败超过阈值，停止轮询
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
    
    // 立即加载一次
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
      consecutiveErrorsRef.current = 0; // 重置错误计数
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
      // 确保在弹窗关闭后再刷新列表，避免状态冲突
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
    } catch (error) {
      message.error('启动任务失败');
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
          // 如果任务不存在（404），也视为删除成功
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
      // 获取报告URL并打开新窗口
      const reportUrl = `${process.env.REACT_APP_API_URL || 'http://localhost:8007'}/api/v1/test-reports/task/${record.id}/view`;
      window.open(reportUrl, '_blank');
    } catch (error) {
      message.error('查看报告失败');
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

  // 检查任务是否可能卡住（用于显示警告）
  const isTaskPossiblyStuck = (task: any) => {
    if (task.status !== 'running') return false;
    
    if (task.started_at) {
      const startedAt = new Date(task.started_at);
      const now = new Date();
      const runningTime = (now.getTime() - startedAt.getTime()) / 1000 / 3600; // 小时
      
      // 如果运行超过1小时且进度为0，或运行超过2小时
      if ((runningTime > 1 && task.progress === 0) || runningTime > 2) {
        return true;
      }
    }
    
    if (task.updated_at) {
      const updatedAt = new Date(task.updated_at);
      const now = new Date();
      const lastUpdate = (now.getTime() - updatedAt.getTime()) / 1000 / 60; // 分钟
      
      // 如果超过30分钟没有更新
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
    // 加载所有项目（不按平台过滤，让用户可以选择）
    loadProjects();
  };

  const handlePlatformChange = (platform: string) => {
    // 当平台改变时，可以按平台过滤项目（可选）
    // 这里我们仍然加载所有项目，让用户可以选择
    form.setFieldsValue({ project_id: undefined });
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 80 },
    { 
      title: '名称', 
      dataIndex: 'name', 
      key: 'name',
      render: (name: string, record: any) => (
        <div>
          <div>{name}</div>
          {record.task_type === 'crawl' && (
            <div style={{ fontSize: '12px', color: '#999' }}>
              {record.screenshot_count || 0} / {record.total_screenshots || 0} 截图
            </div>
          )}
        </div>
      ),
    },
    {
      title: '类型',
      dataIndex: 'task_type',
      key: 'task_type',
      width: 100,
      render: (type: string) => (
        <Tag color={type === 'crawl' ? 'blue' : 'green'}>
          {type === 'crawl' ? '爬取任务' : '测试任务'}
        </Tag>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: string, record: any) => {
        const colorMap: any = {
          pending: 'default',
          running: 'processing',
          paused: 'warning',
          completed: 'success',
          failed: 'error',
          cancelled: 'default',
        };
        const isStuck = isTaskPossiblyStuck(record);
        return (
          <Space>
            <Tag color={colorMap[status]}>{status}</Tag>
            {isStuck && (
              <Tooltip title="任务可能卡住，建议检查健康状态">
                <Tag color="red" icon={<WarningOutlined />}>可能卡住</Tag>
              </Tooltip>
            )}
          </Space>
        );
      },
    },
    {
      title: '进度',
      dataIndex: 'progress',
      key: 'progress',
      render: (progress: number) => <Progress percent={progress} size="small" />,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date: string) => new Date(date).toLocaleString('zh-CN'),
    },
    {
      title: '操作',
      key: 'action',
      width: 300,
      render: (_: any, record: any) => (
        <Space>
          {record.status === 'pending' && (
            <Button
              type="link"
              icon={<PlayCircleOutlined />}
              onClick={() => handleStart(record.id)}
            >
              启动
            </Button>
          )}
          {record.status === 'running' && (
            <>
              <Button
                type="link"
                icon={<PauseCircleOutlined />}
                onClick={() => handlePause(record.id)}
              >
                暂停
              </Button>
              <Button
                type="link"
                danger
                icon={<CloseCircleOutlined />}
                onClick={() => handleCancel(record.id)}
              >
                中止
              </Button>
              <Button
                type="link"
                icon={<MedicineBoxOutlined />}
                onClick={() => handleCheckHealth(record.id)}
              >
                健康检查
              </Button>
              {isTaskPossiblyStuck(record) && (
                <Popconfirm
                  title="恢复卡住的任务"
                  description="选择恢复方式："
                  onConfirm={() => handleRecover(record.id, 'cancel')}
                  okText="取消任务"
                  cancelText="取消操作"
                >
                  <Button
                    type="link"
                    danger
                    icon={<WarningOutlined />}
                  >
                    恢复
                  </Button>
                </Popconfirm>
              )}
            </>
          )}
          {record.status === 'paused' && (
            <>
              <Button
                type="link"
                icon={<RedoOutlined />}
                onClick={() => handleResume(record.id)}
              >
                继续
              </Button>
              <Button
                type="link"
                danger
                icon={<CloseCircleOutlined />}
                onClick={() => handleCancel(record.id)}
              >
                中止
              </Button>
            </>
          )}
          {['failed', 'cancelled'].includes(record.status) && (
            <Button
              type="link"
              icon={<ReloadOutlined />}
              onClick={() => handleRetry(record.id)}
            >
              重试
            </Button>
          )}
          {record.task_type === 'crawl' && (record.status === 'completed' || record.screenshot_count > 0) && (
            <Button
              type="link"
              icon={<EyeOutlined />}
              onClick={() => handleViewScreenshots(record.id)}
            >
              查看截图
            </Button>
          )}
          {record.task_type === 'test' && record.status === 'completed' && (
            <Button
              type="link"
              icon={<EyeOutlined />}
              onClick={() => handleViewReport(record)}
            >
              查看报告
            </Button>
          )}
          <Button
            type="link"
            danger
            icon={<DeleteOutlined />}
            onClick={() => handleDelete(record.id)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={[
          {
            key: 'web',
            label: 'Web',
            children: <Table columns={columns} dataSource={testTasks} rowKey="id" loading={loading} />,
          },
          {
            key: 'android',
            label: 'Android',
            children: <Table columns={columns} dataSource={testTasks} rowKey="id" loading={loading} />,
          },
          {
            key: 'ios',
            label: 'iOS',
            children: <Table columns={columns} dataSource={testTasks} rowKey="id" loading={loading} />,
          },
        ]}
      />
      <Modal
        title="创建测试任务"
        open={modalVisible}
        onOk={handleCreate}
        onCancel={() => setModalVisible(false)}
        confirmLoading={createSubmitting}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="任务名称" rules={[{ required: true }]}>
            <Input />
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
          <Form.Item name="platform" label="平台" rules={[{ required: true }]}>
            <Select onChange={handlePlatformChange}>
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
          <div>加载中...</div>
        ) : (
          <div>
            {currentTaskScreenshots.length === 0 ? (
              <div>暂无截图</div>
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
    </div>
  );
};

export default TestTasks;

