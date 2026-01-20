import React, { useEffect, useState, useRef, useCallback } from 'react';
import {
  Table,
  Button,
  Space,
  Tag,
  Modal,
  Form,
  Input,
  Select,
  message,
  Tabs,
  Popconfirm,
  Drawer,
  Card,
  Descriptions,
  Badge,
  Progress,
  Checkbox,
  List,
  Spin,
} from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, EyeOutlined, PlayCircleOutlined, BugOutlined } from '@ant-design/icons';
import api from '../services/api';
import DebugDialog from '../components/DebugDialog';

const DEFAULT_TEST_CASE_PAGE_SIZE = 100;

const extractTestCaseItems = (response: any): any[] => {
  if (!response) {
    return [];
  }
  if (Array.isArray(response)) {
    return response;
  }
  if (Array.isArray(response.items)) {
    return response.items;
  }
  return [];
};

const { TextArea } = Input;

const TestCases: React.FC = () => {
  const [testCases, setTestCases] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [viewModalVisible, setViewModalVisible] = useState(false);
  const [currentTestCase, setCurrentTestCase] = useState<any>(null);
  const [form] = Form.useForm();
  const [activeTab, setActiveTab] = useState('web');
  const [projects, setProjects] = useState<any[]>([]);
  const [selectedProject, setSelectedProject] = useState<number | undefined>(undefined);
  const [selectedTestType, setSelectedTestType] = useState<string | undefined>(undefined);
  const [filterTaskName, setFilterTaskName] = useState<string>('');
  const [filterScreenshotName, setFilterScreenshotName] = useState<string>('');
  const [editDrawerVisible, setEditDrawerVisible] = useState(false);
  const [editingTestCase, setEditingTestCase] = useState<any>(null);
  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([]);
  const [createTaskModalVisible, setCreateTaskModalVisible] = useState(false);
  const [taskForm] = Form.useForm();
  const [orderedTestCases, setOrderedTestCases] = useState<any[]>([]);
  const [validationModalVisible, setValidationModalVisible] = useState(false);
  const [validationResult, setValidationResult] = useState<any>(null);
  const [validationLoading, setValidationLoading] = useState(false);
  const [debugModalVisible, setDebugModalVisible] = useState(false);
  const [debugResult, setDebugResult] = useState<any>(null);
  const [debugLoading, setDebugLoading] = useState(false);
  const [debugDialogVisible, setDebugDialogVisible] = useState(false);
  const [scriptGenerationTasks, setScriptGenerationTasks] = useState<any[]>([]);
  const [tasksLoading, setTasksLoading] = useState(false);
  const [debugScenarioModalVisible, setDebugScenarioModalVisible] = useState(false);
  const [debugScenarioLoading, setDebugScenarioLoading] = useState(false);
  const [availableScenarios, setAvailableScenarios] = useState<any[]>([]);
  const [selectedScenarioIds, setSelectedScenarioIds] = useState<number[]>([]);
  const [debugScriptContent, setDebugScriptContent] = useState<string>('');
  const pollingIntervalIdRef = useRef<NodeJS.Timeout | null>(null);
  const [consecutiveErrors, setConsecutiveErrors] = useState(0);
  const MAX_CONSECUTIVE_ERRORS = 3; // 连续失败3次后停止轮询
  const [availableDevices, setAvailableDevices] = useState<any[]>([]);
  const [loadingDevices, setLoadingDevices] = useState(false);
  const [taskProjects, setTaskProjects] = useState<any[]>([]);
  const [taskProjectsLoading, setTaskProjectsLoading] = useState(false);

  useEffect(() => {
    loadProjects();
  }, []);

  useEffect(() => {
    loadTestCases(activeTab);
  }, [activeTab, selectedProject, selectedTestType, filterTaskName, filterScreenshotName]);

  const loadProjects = async () => {
    try {
      const data = await api.getProjects();
      setProjects(data);
    } catch (error) {
      message.error('加载项目列表失败');
    }
  };

  const loadTestCases = async (platform: string, page: number = 1) => {
    setLoading(true);
    try {
      const response = await api.getTestCases(
        selectedProject, 
        platform, 
        undefined,
        filterTaskName || undefined,
        filterScreenshotName || undefined,
        page,
        DEFAULT_TEST_CASE_PAGE_SIZE
      );
      const items = extractTestCaseItems(response);
      // 按测试类型筛选
      let filteredData = items;
      if (selectedTestType) {
        filteredData = items.filter((tc: any) => tc.test_type === selectedTestType);
      }
      setTestCases(filteredData);
    } catch (error) {
      message.error('加载测试用例失败');
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = () => {
    setCurrentTestCase(null);
    form.resetFields();
    form.setFieldsValue({ platform: activeTab });
    setModalVisible(true);
  };

  const handleEdit = (record: any) => {
    setCurrentTestCase(record);
    form.setFieldsValue(record);
    setModalVisible(true);
  };

  const handleView = async (record: any) => {
    try {
      const data = await api.getTestCase(record.id);
      setCurrentTestCase(data);
      setViewModalVisible(true);
    } catch (error) {
      message.error('加载测试用例详情失败');
    }
  };

  const handleEditScript = async (record: any) => {
    try {
      const data = await api.getTestCase(record.id);
      setEditingTestCase(data);
      setEditDrawerVisible(true);
    } catch (error) {
      message.error('加载测试用例失败');
    }
  };

  const handleSaveScript = async () => {
    if (!editingTestCase) return;

    try {
      await api.updateTestCase(editingTestCase.id, {
        script_content: editingTestCase.script_content,
      });
      message.success('保存成功');
      setEditDrawerVisible(false);
      loadTestCases(activeTab);
    } catch (error) {
      message.error('保存失败');
    }
  };

  const handleValidateScript = async (record?: any) => {
    const target = record || editingTestCase;
    if (!target?.script_content) {
      message.warning('当前测试用例没有脚本内容');
      return;
    }
    setValidationLoading(true);
    try {
      const result = await api.validateScript(target.script_content, target.platform || activeTab);
      setValidationResult(result);
      setValidationModalVisible(true);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '脚本校验失败');
    } finally {
      setValidationLoading(false);
    }
  };

  const handleDebugScript = async (record?: any, runMode: 'collect' | 'execute' = 'collect') => {
    const target = record || editingTestCase;
    if (!target?.script_content) {
      message.warning('当前测试用例没有脚本内容');
      return;
    }
    
    // 如果有多个测试用例，显示场景选择弹窗
    if (selectedRowKeys.length > 1) {
      await handleOpenDebugScenarioModal();
      return;
    }
    
    setDebugLoading(true);
    try {
      const result = await api.debugScript({
        script_content: target.script_content,
        platform: target.platform || activeTab,
        collect_only: runMode !== 'execute',
      });
      setDebugResult(result);
      setDebugModalVisible(true);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '脚本调试失败');
    } finally {
      setDebugLoading(false);
    }
  };

  const handleOpenDebugDialog = () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请先选择要调试的测试用例');
      return;
    }
    setDebugDialogVisible(true);
  };
  
  const handleOpenDebugScenarioModal = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请至少选择一个测试用例');
      return;
    }
    
    setDebugScenarioLoading(true);
    try {
      const result = await api.selectScenariosForDebug(selectedRowKeys as number[]);
      setAvailableScenarios(result.scenarios || []);
      setDebugScenarioModalVisible(true);
      
      // 默认选择第一个场景
      if (result.scenarios && result.scenarios.length > 0) {
        const firstScenario = result.scenarios[0];
        setSelectedScenarioIds([firstScenario.test_case_id]);
        setDebugScriptContent(firstScenario.script_preview || '');
      }
    } catch (error: any) {
      message.error(error.response?.data?.detail || '加载场景失败');
    } finally {
      setDebugScenarioLoading(false);
    }
  };

  const handleStartDebugWithScenarios = async () => {
    if (selectedScenarioIds.length === 0) {
      message.warning('请至少选择一个场景');
      return;
    }
    
    const selectedScenario = availableScenarios.find(
      s => s.test_case_id === selectedScenarioIds[0]
    );
    
    if (!selectedScenario) {
      message.error('未找到选中的场景');
      return;
    }
    
    setDebugLoading(true);
    try {
      const result = await api.startDebug({
        test_case_id: selectedScenario.test_case_id,
        scenario_name: selectedScenario.scenario_name,
        modified_script: debugScriptContent,
        collect_only: true,
      });
      
      message.success('调试任务已启动');
      setDebugScenarioModalVisible(false);
      
      // 可以在这里轮询调试结果
      setTimeout(async () => {
        try {
          const debugRecord = await api.getDebugRecord(result.id);
          setDebugResult(debugRecord);
          setDebugModalVisible(true);
        } catch (error) {
          message.error('获取调试结果失败');
        }
      }, 2000);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '启动调试失败');
    } finally {
      setDebugLoading(false);
    }
  };

  // 加载脚本生成任务列表（使用场景化脚本生成API）
  const loadScriptGenerationTasks = useCallback(async (silent: boolean = false) => {
    setTasksLoading(true);
    try {
      const response = await api.listScenarioScriptTasks(
        selectedProject,
        undefined
      );
      const data = Array.isArray(response)
        ? response
        : Array.isArray(response?.items)
          ? response.items
          : [];
      // 按平台筛选
      const filteredData = data.filter((task: any) => task.platform === activeTab);
      setScriptGenerationTasks(filteredData);
      
      // 重置连续错误计数
      setConsecutiveErrors(0);
      
      // 检查是否有任务刚完成，如果有则刷新测试用例列表
      const hasNewCompletedTask = data.some((task: any) => 
        task.status === 'completed' && 
        task.result?.generated_test_cases?.length > 0
      );
      if (hasNewCompletedTask) {
        loadTestCases(activeTab);
      }
      
      // 检查是否有运行中的任务，决定是否需要轮询
      const hasActiveTasks = filteredData.some((task: any) => 
        task.status === 'running' || task.status === 'paused' || task.status === 'pending'
      );
      
      // 如果没有运行中的任务，停止轮询
      if (!hasActiveTasks && pollingIntervalIdRef.current) {
        clearInterval(pollingIntervalIdRef.current);
        pollingIntervalIdRef.current = null;
      }
      
      // 如果有运行中的任务且没有在轮询，启动轮询
      if (hasActiveTasks && !pollingIntervalIdRef.current) {
        const intervalId = setInterval(() => {
          loadScriptGenerationTasks(true); // 静默轮询，不显示错误
        }, 5000); // 每5秒轮询一次
        pollingIntervalIdRef.current = intervalId;
      }
    } catch (error) {
      setConsecutiveErrors((prev) => {
        const newErrorCount = prev + 1;
        
        // 连续失败超过阈值，停止轮询
        if (newErrorCount >= MAX_CONSECUTIVE_ERRORS && pollingIntervalIdRef.current) {
          clearInterval(pollingIntervalIdRef.current);
          pollingIntervalIdRef.current = null;
          if (!silent) {
            message.warning('任务加载连续失败，已停止自动刷新。请手动刷新或检查网络连接。');
          }
        }
        
        return newErrorCount;
      });
      
      if (!silent) {
        message.error('加载任务列表失败');
      }
    } finally {
      setTasksLoading(false);
    }
  }, [selectedProject, activeTab]);

  // 加载任务列表，并在有运行中任务时启动智能轮询
  useEffect(() => {
    loadScriptGenerationTasks();
    
    // 清理函数：组件卸载时清除轮询
    return () => {
      if (pollingIntervalIdRef.current) {
        clearInterval(pollingIntervalIdRef.current);
        pollingIntervalIdRef.current = null;
      }
    };
  }, [loadScriptGenerationTasks]);

  // 任务控制函数（使用场景化脚本生成API）
  const handlePauseTask = async (taskId: number) => {
    try {
      await api.pauseScenarioScriptTask(taskId);
      message.success('任务已暂停');
      loadScriptGenerationTasks();
    } catch (error: any) {
      message.error(error.response?.data?.detail || '暂停任务失败');
    }
  };

  const handleResumeTask = async (taskId: number) => {
    try {
      await api.resumeScenarioScriptTask(taskId);
      message.success('任务已继续');
      loadScriptGenerationTasks();
    } catch (error: any) {
      message.error(error.response?.data?.detail || '继续任务失败');
    }
  };

  const handleRetryTask = async (taskId: number) => {
    try {
      await api.restartScenarioScriptTask(taskId);
      message.success('任务已重试');
      loadScriptGenerationTasks();
    } catch (error: any) {
      message.error(error.response?.data?.detail || '重试任务失败');
    }
  };

  const handleCancelTask = async (taskId: number) => {
    Modal.confirm({
      title: '确认取消任务？',
      content: '取消后无法恢复',
      onOk: async () => {
        try {
          await api.cancelScenarioScriptTask(taskId);
          message.success('任务已取消');
          loadScriptGenerationTasks();
        } catch (error: any) {
          message.error(error.response?.data?.detail || '取消任务失败');
        }
      },
    });
  };

  const handleViewTaskResult = async (task: any) => {
    try {
      const taskDetail = await api.getScenarioScriptTask(task.id);
      setCurrentTestCase({
        ...taskDetail,
        name: `任务结果 - ${taskDetail.task_name}`,
        description: `任务ID: ${taskDetail.id}, 状态: ${taskDetail.status}, 进度: ${taskDetail.progress_percentage}%`,
      });
      setViewModalVisible(true);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '获取任务结果失败');
    }
  };

  const loadTaskProjects = async (platform?: string) => {
    setTaskProjectsLoading(true);
    try {
      const data = await api.getProjects(platform);
      setTaskProjects(data || []);
    } catch (error) {
      console.error('Failed to load projects:', error);
      setTaskProjects([]);
    } finally {
      setTaskProjectsLoading(false);
    }
  };

  const handleCreateTask = async (testCaseId?: number) => {
    // 如果传入了testCaseId，说明是单行创建任务
    let selectedCases: any[] = [];
    if (testCaseId) {
      const testCase = testCases.find((tc) => tc.id === testCaseId);
      if (testCase) {
        selectedCases = [testCase];
        setSelectedRowKeys([testCaseId]);
      }
    } else {
      // 批量创建任务
      if (selectedRowKeys.length === 0) {
        message.warning('请至少选择一个测试用例');
        return;
      }
      selectedCases = testCases.filter((tc) => selectedRowKeys.includes(tc.id));
    }

    setOrderedTestCases(selectedCases);
    setCreateTaskModalVisible(true);
    taskForm.resetFields();
    
    // 加载项目列表
    loadTaskProjects();
    
    // 根据选中的用例确定平台（如果所有用例都是同一平台）
    const platforms = Array.from(new Set(selectedCases.map((tc: any) => tc.platform)));
    if (platforms.length === 1) {
      taskForm.setFieldsValue({ platform: platforms[0] });
      // 加载该平台的设备列表
      loadAvailableDevices(platforms[0]);
    }
    
    // 如果选中的用例有项目ID，自动设置项目
    const projectIds = Array.from(
      new Set(selectedCases.map((tc: any) => tc.project_id).filter(Boolean))
    );
    if (projectIds.length === 1) {
      taskForm.setFieldsValue({ project_id: projectIds[0] });
    }
  };

  const loadAvailableDevices = async (platform: string) => {
    if (!platform) return;
    
    setLoadingDevices(true);
    try {
      const response = await api.listAvailableDevices(platform);
      setAvailableDevices(response.devices || []);
    } catch (error: any) {
      console.error('Failed to load devices:', error);
      message.warning('加载设备列表失败，将使用默认设备');
      setAvailableDevices([]);
    } finally {
      setLoadingDevices(false);
    }
  };

  const handleSubmitTask = async () => {
    try {
      const values = await taskForm.validateFields();

      // 格式化测试用例ID
      const testCaseIds = orderedTestCases.map((tc) => tc.id);

      // 创建测试任务
      const taskData: any = {
        name: values.name,
        platform: values.platform,
        test_case_ids: testCaseIds,
        execution_type: values.execution_type || 'immediate',
      };

      // 处理项目ID
      if (values.project_id !== undefined && values.project_id !== null && values.project_id !== '') {
        taskData.project_id = Number(values.project_id);
      } else {
        taskData.project_id = selectedProject || testCases[0]?.project_id || null;
      }

      // 如果有设备相关字段，添加它们
      if (values.device_id) {
        taskData.device_id = values.device_id;
      }
      if (values.device_type) {
        taskData.device_type = values.device_type;
      }

      // 如果有测试用例顺序，添加它
      if (orderedTestCases.length > 0) {
        taskData.test_case_order = orderedTestCases.map((tc, index) => ({ id: tc.id, order: index }));
      }

      await api.createTestTask(taskData);
      message.success('测试任务创建成功');
      setCreateTaskModalVisible(false);
      setSelectedRowKeys([]);
      taskForm.resetFields();
      // 刷新脚本生成任务列表
      setTimeout(() => {
        loadScriptGenerationTasks();
      }, 100);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '创建测试任务失败');
    }
  };

  const handleTaskPlatformChange = (platform: string) => {
    // 当平台改变时，清空设备选择并重新加载设备列表
    taskForm.setFieldsValue({ device_id: undefined, device_type: undefined });
    loadAvailableDevices(platform);
  };

  const handleMoveTestCase = (index: number, direction: 'up' | 'down') => {
    const newOrder = [...orderedTestCases];
    if (direction === 'up' && index > 0) {
      [newOrder[index], newOrder[index - 1]] = [newOrder[index - 1], newOrder[index]];
    } else if (direction === 'down' && index < newOrder.length - 1) {
      [newOrder[index], newOrder[index + 1]] = [newOrder[index + 1], newOrder[index]];
    }
    setOrderedTestCases(newOrder);
  };

  const handleSaveTestCaseOrder = async () => {
    if (orderedTestCases.length === 0) {
      message.warning('没有需要保存顺序的测试用例');
      return;
    }
    try {
      const orderedIds = orderedTestCases.map(tc => tc.id);
      await api.updateTestCaseOrder(orderedIds);
      message.success('测试用例顺序已保存');
      loadTestCases(activeTab);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '保存顺序失败');
    }
  };

  const handleRemoveTestCase = (index: number) => {
    const newOrder = orderedTestCases.filter((_, i) => i !== index);
    setOrderedTestCases(newOrder);
  };

  const handleDelete = async (id: number) => {
    try {
      await api.deleteTestCase(id);
      message.success('删除成功');
      loadTestCases(activeTab);
    } catch (error) {
      message.error('删除失败');
    }
  };

  const handleDeleteTask = async (id: number) => {
    try {
      await api.deleteScenarioScriptTask(id);
      message.success('删除成功');
      loadScriptGenerationTasks();
    } catch (error: any) {
      message.error(error.response?.data?.detail || '删除失败');
    }
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      if (currentTestCase) {
        await api.updateTestCase(currentTestCase.id, values);
        message.success('更新成功');
      } else {
        await api.createTestCase(values);
        message.success('创建成功');
      }
      setModalVisible(false);
      // 确保在弹窗关闭后再刷新列表，避免状态冲突
      setTimeout(() => {
        loadTestCases(activeTab);
      }, 100);
    } catch (error) {
      message.error('操作失败');
    }
  };

  const columns = [
    {
      title: 'ID',
      dataIndex: 'id',
      key: 'id',
      width: 80,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: '类型',
      dataIndex: 'test_type',
      key: 'test_type',
    },
    {
      title: '生成脚本任务',
      dataIndex: 'script_generation_task_name',
      key: 'script_generation_task_name',
      width: 200,
      ellipsis: true,
      render: (taskName: string) => taskName ? <Tag color="blue">{taskName}</Tag> : <span style={{ color: '#999' }}>无</span>,
    },
    {
      title: (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span>创建任务</span>
          <Button
            type="primary"
            size="small"
            icon={<PlusOutlined />}
            onClick={() => handleCreateTask()}
            disabled={selectedRowKeys.length === 0}
            style={{ fontSize: '12px', height: '24px', padding: '0 8px' }}
          >
            批量创建
          </Button>
        </div>
      ),
      key: 'create_task',
      width: 180,
      render: (_: any, record: any) => (
        <Button
          type="link"
          size="small"
          onClick={() => handleCreateTask(record.id)}
          style={{ padding: 0 }}
        >
          创建任务
        </Button>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => {
        const colorMap: any = {
          draft: 'default',
          active: 'success',
          archived: 'warning',
        };
        return <Tag color={colorMap[status]}>{status}</Tag>;
      },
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
          <Button
            type="link"
            icon={<EyeOutlined />}
            onClick={() => handleView(record)}
          >
            查看
          </Button>
          <Button
            type="link"
            icon={<EditOutlined />}
            onClick={() => handleEditScript(record)}
          >
            编辑脚本
          </Button>
          <Button
            type="link"
            icon={<BugOutlined />}
            onClick={() => handleValidateScript(record)}
          >
            语法检查
          </Button>
          <Button
            type="link"
            icon={<PlayCircleOutlined />}
            onClick={() => handleDebugScript(record, 'collect')}
          >
            调试
          </Button>
          <Popconfirm
            title="确定要删除吗？"
            onConfirm={() => handleDelete(record.id)}
          >
            <Button type="link" danger icon={<DeleteOutlined />}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      {/* 脚本生成任务列表 */}
      <Card 
        title="脚本生成任务" 
        style={{ marginBottom: 16 }}
        extra={
          <Button onClick={() => loadScriptGenerationTasks()} loading={tasksLoading}>
            刷新
          </Button>
        }
      >
        <Table
          dataSource={scriptGenerationTasks}
          rowKey="id"
          loading={tasksLoading}
          pagination={{ pageSize: 5 }}
          size="small"
          columns={[
            {
              title: 'ID',
              dataIndex: 'id',
              key: 'id',
              width: 80,
            },
            {
              title: '任务名称',
              dataIndex: 'task_name',
              key: 'task_name',
            },
            {
              title: '进度百分比',
              dataIndex: 'progress_percentage',
              key: 'progress_percentage',
              render: (percent: number) => (
                <Progress percent={percent || 0} size="small" />
              ),
            },
            {
              title: '状态',
              dataIndex: 'status',
              key: 'status',
              render: (status: string) => {
                const colorMap: any = {
                  pending: 'default',
                  running: 'processing',
                  paused: 'warning',
                  completed: 'success',
                  failed: 'error',
                  cancelled: 'default',
                };
                return <Badge status={colorMap[status]} text={status} />;
              },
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
                  {record.status === 'running' && (
                    <Button
                      size="small"
                      onClick={() => handlePauseTask(record.id)}
                    >
                      暂停
                    </Button>
                  )}
                  {record.status === 'paused' && (
                    <Button
                      size="small"
                      type="primary"
                      onClick={() => handleResumeTask(record.id)}
                    >
                      继续
                    </Button>
                  )}
                  {(record.status === 'failed' || record.status === 'cancelled') && (
                    <Button
                      size="small"
                      onClick={() => handleRetryTask(record.id)}
                    >
                      重试
                    </Button>
                  )}
                  {(record.status === 'running' || record.status === 'paused' || record.status === 'pending') && (
                    <Button
                      size="small"
                      danger
                      onClick={() => handleCancelTask(record.id)}
                    >
                      取消
                    </Button>
                  )}
                  <Button
                    size="small"
                    type="link"
                    onClick={() => handleViewTaskResult(record)}
                  >
                    查看结果
                  </Button>
                  {(record.status === 'completed' || record.status === 'failed' || record.status === 'cancelled') && (
                    <Button
                      size="small"
                      type="link"
                      danger
                      onClick={() => handleDeleteTask(record.id)}
                    >
                      删除
                    </Button>
                  )}
                </Space>
              ),
            },
          ]}
        />
      </Card>

      {/* 筛选器 */}
      <Card style={{ marginBottom: 16 }}>
        <Space wrap>
          <span>项目筛选：</span>
          <Select
            placeholder="全部项目"
            allowClear
            style={{ width: 200 }}
            value={selectedProject}
            onChange={(value) => setSelectedProject(value)}
          >
            {projects.map((project) => (
              <Select.Option key={project.id} value={project.id}>
                {project.name}
              </Select.Option>
            ))}
          </Select>
          <span>测试类型：</span>
          <Select
            placeholder="全部类型"
            allowClear
            style={{ width: 150 }}
            value={selectedTestType}
            onChange={(value) => setSelectedTestType(value)}
          >
            <Select.Option value="ai_generated">AI生成</Select.Option>
            <Select.Option value="functional">功能测试</Select.Option>
            <Select.Option value="integration">集成测试</Select.Option>
          </Select>
          <span>任务名称：</span>
          <Input
            placeholder="筛选任务名称"
            style={{ width: 200 }}
            value={filterTaskName}
            onChange={(e) => setFilterTaskName(e.target.value)}
            allowClear
          />
          <span>截图名称：</span>
          <Input
            placeholder="筛选截图名称"
            style={{ width: 200 }}
            value={filterScreenshotName}
            onChange={(e) => setFilterScreenshotName(e.target.value)}
            allowClear
          />
          <Button onClick={() => loadTestCases(activeTab)}>刷新</Button>
        </Space>
      </Card>

      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={[
          {
            key: 'web',
            label: 'Web',
            children: (
              <Table
                columns={columns}
                dataSource={testCases}
                rowKey="id"
                loading={loading}
                rowSelection={{
                  selectedRowKeys,
                  onChange: setSelectedRowKeys,
                }}
              />
            ),
          },
          {
            key: 'android',
            label: 'Android',
            children: (
              <Table
                columns={columns}
                dataSource={testCases}
                rowKey="id"
                loading={loading}
                rowSelection={{
                  selectedRowKeys,
                  onChange: setSelectedRowKeys,
                }}
              />
            ),
          },
          {
            key: 'ios',
            label: 'iOS',
            children: (
              <Table
                columns={columns}
                dataSource={testCases}
                rowKey="id"
                loading={loading}
                rowSelection={{
                  selectedRowKeys,
                  onChange: setSelectedRowKeys,
                }}
              />
            ),
          },
        ]}
      />

      <Modal
        title={currentTestCase ? '编辑测试用例' : '新建测试用例'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={800}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="project_id" label="项目ID" rules={[{ required: true }]}>
            <Input type="number" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <TextArea rows={3} />
          </Form.Item>
          <Form.Item name="platform" label="平台" rules={[{ required: true }]}>
            <Select>
              <Select.Option value="web">Web</Select.Option>
              <Select.Option value="android">Android</Select.Option>
              <Select.Option value="ios">iOS</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="test_type" label="测试类型">
            <Input />
          </Form.Item>
          <Form.Item name="script_content" label="测试脚本">
            <TextArea rows={10} placeholder="Python测试脚本" />
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select>
              <Select.Option value="draft">草稿</Select.Option>
              <Select.Option value="active">激活</Select.Option>
              <Select.Option value="archived">归档</Select.Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="测试用例详情"
        open={viewModalVisible}
        onCancel={() => setViewModalVisible(false)}
        footer={null}
        width={1000}
      >
        {currentTestCase && (
          <div>
            <Descriptions bordered column={1}>
              <Descriptions.Item label="名称">{currentTestCase.name}</Descriptions.Item>
              <Descriptions.Item label="描述">{currentTestCase.description}</Descriptions.Item>
              <Descriptions.Item label="平台">
                <Tag color={currentTestCase.platform === 'web' ? 'blue' : currentTestCase.platform === 'android' ? 'green' : 'orange'}>
                  {currentTestCase.platform?.toUpperCase()}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="类型">{currentTestCase.test_type}</Descriptions.Item>
              <Descriptions.Item label="状态">
                <Badge
                  status={currentTestCase.status === 'active' ? 'success' : currentTestCase.status === 'draft' ? 'default' : 'warning'}
                  text={currentTestCase.status}
                />
              </Descriptions.Item>
            </Descriptions>
            <Card title="测试脚本" style={{ marginTop: 16 }}>
              <pre style={{ background: '#f5f5f5', padding: 16, borderRadius: 4, maxHeight: 400, overflow: 'auto' }}>
                {currentTestCase.script_content || '暂无脚本'}
              </pre>
            </Card>
          </div>
        )}
      </Modal>

      <Drawer
        title="编辑测试脚本"
        placement="right"
        width="60%"
        open={editDrawerVisible}
        onClose={() => setEditDrawerVisible(false)}
        extra={
          <Space>
            <Button onClick={() => setEditDrawerVisible(false)}>取消</Button>
            <Button type="primary" onClick={handleSaveScript}>
              保存
            </Button>
          </Space>
        }
      >
        {editingTestCase && (
          <div>
            <Card size="small" style={{ marginBottom: 16 }}>
              <Descriptions size="small" column={2}>
                <Descriptions.Item label="名称">{editingTestCase.name}</Descriptions.Item>
                <Descriptions.Item label="平台">{editingTestCase.platform}</Descriptions.Item>
                <Descriptions.Item label="类型">{editingTestCase.test_type}</Descriptions.Item>
                <Descriptions.Item label="状态">{editingTestCase.status}</Descriptions.Item>
              </Descriptions>
            </Card>
            <div style={{ marginBottom: 8 }}>
              <strong>测试脚本:</strong>
            </div>
            <TextArea
              value={editingTestCase.script_content}
              onChange={(e) => setEditingTestCase({ ...editingTestCase, script_content: e.target.value })}
              rows={25}
              style={{ fontFamily: 'monospace', fontSize: 13 }}
              placeholder="请输入Python测试脚本..."
            />
            <div style={{ marginTop: 16 }}>
              <Space>
                <Button
                  type="primary"
                  icon={<PlayCircleOutlined />}
                  loading={debugLoading}
                  onClick={() => handleDebugScript(editingTestCase, 'execute')}
                >
                  运行测试
                </Button>
                <Button
                  icon={<BugOutlined />}
                  loading={validationLoading}
                  onClick={() => handleValidateScript(editingTestCase)}
                >
                  语法检查
                </Button>
              </Space>
            </div>
          </div>
        )}
      </Drawer>

      <Modal
        title="创建测试任务"
        open={createTaskModalVisible}
        onOk={handleSubmitTask}
        onCancel={() => {
          setCreateTaskModalVisible(false);
          taskForm.resetFields();
        }}
        width={800}
        okText="创建任务"
        cancelText="取消"
      >
        <Form form={taskForm} layout="vertical">
          <Form.Item
            name="name"
            label="任务名称"
            rules={[{ required: true, message: '请输入任务名称' }]}
          >
            <Input placeholder="例如：登录功能测试" />
          </Form.Item>
          <Form.Item name="project_id" label="项目名称">
            <Select
              placeholder="请选择项目（可选）"
              allowClear
              showSearch
              optionFilterProp="children"
              loading={taskProjectsLoading}
              filterOption={(input, option) =>
                (option?.children as unknown as string)?.toLowerCase().includes(input.toLowerCase())
              }
            >
              {taskProjects.map((project) => (
                <Select.Option key={project.id} value={project.id}>
                  {project.name}
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item
            name="platform"
            label="平台"
            rules={[{ required: true, message: '请选择平台' }]}
          >
            <Select 
              placeholder="选择平台"
              onChange={handleTaskPlatformChange}
            >
              <Select.Option value="web">Web</Select.Option>
              <Select.Option value="android">Android</Select.Option>
              <Select.Option value="ios">iOS</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item
            name="device_id"
            label="执行设备（可选）"
          >
            <Select 
              placeholder={loadingDevices ? "加载设备中..." : "选择执行设备（可选）"}
              loading={loadingDevices}
              allowClear
              notFoundContent={loadingDevices ? "加载中..." : "暂无可用设备"}
            >
              {availableDevices.map((device: any) => (
                <Select.Option key={device.device_id || device.id} value={device.device_id || device.id}>
                  {device.name || device.device_id || device.id} {device.status ? `(${device.status})` : ''}
                </Select.Option>
              ))}
              {availableDevices.length === 0 && !loadingDevices && (
                <Select.Option value="default">默认设备</Select.Option>
              )}
            </Select>
          </Form.Item>
          <Form.Item
            name="device_type"
            label="设备类型（可选）"
          >
            <Select placeholder="选择设备类型（可选）" allowClear>
              <Select.Option value="web">Web浏览器</Select.Option>
              <Select.Option value="android">Android设备</Select.Option>
              <Select.Option value="ios">iOS设备</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="execution_type" label="执行类型" initialValue="immediate">
            <Select>
              <Select.Option value="immediate">立即执行</Select.Option>
              <Select.Option value="scheduled">定时执行</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item label="选中的测试用例">
            <div style={{ 
              padding: '12px', 
              background: '#f5f5f5', 
              borderRadius: '4px',
              maxHeight: '150px',
              overflowY: 'auto'
            }}>
              {orderedTestCases.length > 0 ? (
                <div>
                  <Tag color="blue" style={{ marginBottom: '8px' }}>
                    已选择 {orderedTestCases.length} 个测试用例
                  </Tag>
                  <List
                    size="small"
                    dataSource={orderedTestCases}
                    renderItem={(tc, index) => (
                      <List.Item style={{ padding: '4px 0' }}>
                        <span style={{ marginRight: '8px' }}>{index + 1}.</span>
                        <span>{tc.name || `测试用例 #${tc.id}`}</span>
                      </List.Item>
                    )}
                  />
                </div>
              ) : (
                <span style={{ color: '#999' }}>未选择测试用例</span>
              )}
            </div>
          </Form.Item>
        </Form>

        <Card 
          title="测试用例编排" 
          size="small" 
          style={{ marginTop: 16 }}
          extra={
            <Button 
              type="primary" 
              size="small"
              onClick={handleSaveTestCaseOrder}
            >
              保存顺序
            </Button>
          }
        >
          <div style={{ marginBottom: 8 }}>
            <Tag color="blue">已选择 {orderedTestCases.length} 个测试用例</Tag>
          </div>
          {orderedTestCases.map((tc, index) => (
            <Card
              key={tc.id}
              size="small"
              style={{ marginBottom: 8 }}
              extra={
                <Space>
                  <Button
                    size="small"
                    disabled={index === 0}
                    onClick={() => handleMoveTestCase(index, 'up')}
                  >
                    ↑
                  </Button>
                  <Button
                    size="small"
                    disabled={index === orderedTestCases.length - 1}
                    onClick={() => handleMoveTestCase(index, 'down')}
                  >
                    ↓
                  </Button>
                  <Button
                    size="small"
                    danger
                    onClick={() => handleRemoveTestCase(index)}
                  >
                    删除
                  </Button>
                </Space>
              }
            >
              <div>
                <strong>#{index + 1}</strong> {tc.name}
                <Tag style={{ marginLeft: 8 }}>{tc.platform}</Tag>
                <Tag>{tc.test_type}</Tag>
              </div>
            </Card>
          ))}
        </Card>
      </Modal>

      <Modal
        title="脚本语法检查结果"
        open={validationModalVisible}
        onCancel={() => setValidationModalVisible(false)}
        footer={null}
        width={720}
      >
        {validationResult ? (
          <div>
            <Descriptions size="small" column={2} bordered>
              <Descriptions.Item label="总体结果">
                <Badge status={validationResult.success ? 'success' : 'error'} text={validationResult.success ? '通过' : '存在问题'} />
              </Descriptions.Item>
              <Descriptions.Item label="评分">
                {validationResult.report?.score ? validationResult.report.score.toFixed(2) : '0.00'}
              </Descriptions.Item>
            </Descriptions>
            {validationResult.report?.errors?.length > 0 && (
              <Card size="small" title={`错误 (${validationResult.report.errors.length})`} style={{ marginTop: 16 }}>
                <ul style={{ paddingLeft: 18 }}>
                  {validationResult.report.errors.map((err: string, idx: number) => (
                    <li key={`err-${idx}`}>{err}</li>
                  ))}
                </ul>
              </Card>
            )}
            {validationResult.report?.warnings?.length > 0 && (
              <Card size="small" title={`警告 (${validationResult.report.warnings.length})`} style={{ marginTop: 16 }}>
                <ul style={{ paddingLeft: 18 }}>
                  {validationResult.report.warnings.map((warn: string, idx: number) => (
                    <li key={`warn-${idx}`}>{warn}</li>
                  ))}
                </ul>
              </Card>
            )}
            {validationResult.report?.suggestions?.length > 0 && (
              <Card size="small" title={`建议 (${validationResult.report.suggestions.length})`} style={{ marginTop: 16 }}>
                <ul style={{ paddingLeft: 18 }}>
                  {validationResult.report.suggestions.map((tip: string, idx: number) => (
                    <li key={`tip-${idx}`}>{tip}</li>
                  ))}
                </ul>
              </Card>
            )}
          </div>
        ) : (
          <p>暂无结果</p>
        )}
      </Modal>

      <Modal
        title="脚本调试输出"
        open={debugModalVisible}
        onCancel={() => setDebugModalVisible(false)}
        footer={null}
        width={900}
      >
        {debugResult ? (
          <div>
            <Descriptions size="small" column={2} bordered>
              <Descriptions.Item label="执行结果">
                <Badge status={debugResult.success ? 'success' : 'error'} text={debugResult.success ? '成功' : '失败'} />
              </Descriptions.Item>
              <Descriptions.Item label="模式">
                {debugResult.collect_only ? '仅收集' : '执行'}
              </Descriptions.Item>
              <Descriptions.Item label="退出码">
                {debugResult.exit_code ?? '-'}
              </Descriptions.Item>
              <Descriptions.Item label="命令">
                {debugResult.command || '-'}
              </Descriptions.Item>
            </Descriptions>
            <Card size="small" title="标准输出" style={{ marginTop: 16 }}>
              <pre style={{ whiteSpace: 'pre-wrap', maxHeight: 240, overflow: 'auto' }}>
                {debugResult.stdout || '无'}
              </pre>
            </Card>
            <Card size="small" title="错误输出" style={{ marginTop: 16 }}>
              <pre style={{ whiteSpace: 'pre-wrap', maxHeight: 240, overflow: 'auto' }}>
                {debugResult.stderr || '无'}
              </pre>
            </Card>
            {debugResult.error && (
              <Card size="small" title="错误信息" style={{ marginTop: 16 }}>
                {debugResult.error}
              </Card>
            )}
          </div>
        ) : (
          <p>暂无调试数据</p>
        )}
      </Modal>

      {/* 调试场景选择弹窗 */}
      <DebugDialog
        visible={debugDialogVisible}
        onCancel={() => setDebugDialogVisible(false)}
        testCaseIds={selectedRowKeys as number[]}
      />
    </div>
  );
};

export default TestCases;
