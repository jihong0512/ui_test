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
  Empty,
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
  const MAX_CONSECUTIVE_ERRORS = 3;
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
      const filteredData = data.filter((task: any) => task.platform === activeTab);
      setScriptGenerationTasks(filteredData);
      
      setConsecutiveErrors(0);
      
      const hasNewCompletedTask = data.some((task: any) => 
        task.status === 'completed' && 
        task.result?.generated_test_cases?.length > 0
      );
      if (hasNewCompletedTask) {
        loadTestCases(activeTab);
      }
      
      const hasActiveTasks = filteredData.some((task: any) => 
        task.status === 'running' || task.status === 'paused' || task.status === 'pending'
      );
      
      if (!hasActiveTasks && pollingIntervalIdRef.current) {
        clearInterval(pollingIntervalIdRef.current);
        pollingIntervalIdRef.current = null;
      }
      
      if (hasActiveTasks && !pollingIntervalIdRef.current) {
        const intervalId = setInterval(() => {
          loadScriptGenerationTasks(true);
        }, 5000);
        pollingIntervalIdRef.current = intervalId;
      }
    } catch (error) {
      setConsecutiveErrors((prev) => {
        const newErrorCount = prev + 1;
        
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

  useEffect(() => {
    loadScriptGenerationTasks();
    
    return () => {
      if (pollingIntervalIdRef.current) {
        clearInterval(pollingIntervalIdRef.current);
        pollingIntervalIdRef.current = null;
      }
    };
  }, [loadScriptGenerationTasks]);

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
    let selectedCases: any[] = [];
    if (testCaseId) {
      const testCase = testCases.find((tc) => tc.id === testCaseId);
      if (testCase) {
        selectedCases = [testCase];
        setSelectedRowKeys([testCaseId]);
      }
    } else {
      if (selectedRowKeys.length === 0) {
        message.warning('请至少选择一个测试用例');
        return;
      }
      selectedCases = testCases.filter((tc) => selectedRowKeys.includes(tc.id));
    }

    setOrderedTestCases(selectedCases);
    setCreateTaskModalVisible(true);
    taskForm.resetFields();
    
    loadTaskProjects();
    
    const platforms = Array.from(new Set(selectedCases.map((tc: any) => tc.platform)));
    if (platforms.length === 1) {
      taskForm.setFieldsValue({ platform: platforms[0] });
      loadAvailableDevices(platforms[0]);
    }
    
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

      const testCaseIds = orderedTestCases.map((tc) => tc.id);

      const taskData: any = {
        name: values.name,
        platform: values.platform,
        test_case_ids: testCaseIds,
        execution_type: values.execution_type || 'immediate',
      };

      if (values.project_id !== undefined && values.project_id !== null && values.project_id !== '') {
        taskData.project_id = Number(values.project_id);
      } else {
        taskData.project_id = selectedProject || testCases[0]?.project_id || null;
      }

      if (values.device_id) {
        taskData.device_id = values.device_id;
      }
      if (values.device_type) {
        taskData.device_type = values.device_type;
      }

      if (orderedTestCases.length > 0) {
        taskData.test_case_order = orderedTestCases.map((tc, index) => ({ id: tc.id, order: index }));
      }

      await api.createTestTask(taskData);
      message.success('测试任务创建成功');
      setCreateTaskModalVisible(false);
      setSelectedRowKeys([]);
      taskForm.resetFields();
      setTimeout(() => {
        loadScriptGenerationTasks();
      }, 100);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '创建测试任务失败');
    }
  };

  const handleTaskPlatformChange = (platform: string) => {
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
      setTimeout(() => {
        loadTestCases(activeTab);
      }, 100);
    } catch (error) {
      message.error('操作失败');
    }
  };

  // 按脚本状态分组测试用例
  const groupTestCasesByStatus = (cases: any[]) => {
    const groups = {
      pending: [] as any[],
      generating: [] as any[],
      executable: [] as any[],
    };

    cases.forEach((testCase) => {
      const hasScript = testCase.script_content && testCase.script_content.trim().length > 0;
      const taskName = testCase.script_generation_task_name;
      
      // 查找相关的脚本生成任务
      const relatedTask = scriptGenerationTasks.find((task: any) => 
        task.task_name === taskName && 
        (task.status === 'running' || task.status === 'pending' || task.status === 'paused')
      );

      if (!hasScript && !relatedTask) {
        groups.pending.push(testCase);
      } else if (relatedTask) {
        groups.generating.push({ ...testCase, generationTask: relatedTask });
      } else if (hasScript) {
        groups.executable.push(testCase);
      }
    });

    return groups;
  };

  const toggleSelection = (id: number) => {
    if (selectedRowKeys.includes(id)) {
      setSelectedRowKeys(selectedRowKeys.filter(key => key !== id));
    } else {
      setSelectedRowKeys([...selectedRowKeys, id]);
    }
  };

  const renderTestCaseCard = (testCase: any, hasGenerationTask?: boolean) => {
    const isSelected = selectedRowKeys.includes(testCase.id);
    const generationTask = hasGenerationTask ? (testCase as any).generationTask : null;

    return (
      <div key={testCase.id} className="pipeline-card" style={{ position: 'relative' }}>
        <Checkbox
          checked={isSelected}
          onChange={() => toggleSelection(testCase.id)}
          style={{
            position: 'absolute',
            top: 12,
            right: 12,
            zIndex: 10,
          }}
        />
        <div className="pipeline-card-title">{testCase.name}</div>
        <div className="pipeline-card-meta">
          <span>ID: {testCase.id}</span>
          <Tag color={testCase.test_type === 'ai_generated' ? 'purple' : 'blue'}>
            {testCase.test_type || 'N/A'}
          </Tag>
        </div>
        {testCase.description && (
          <div style={{ marginTop: 8, fontSize: 12, color: '#64748b', marginBottom: 8 }}>
            {testCase.description.length > 50 
              ? `${testCase.description.substring(0, 50)}...` 
              : testCase.description}
          </div>
        )}
        {generationTask && (
          <>
            <div className="progress-bar-wrapper" style={{ marginTop: 12 }}>
              <div 
                className="progress-bar-fill" 
                style={{ width: `${generationTask.progress_percentage || 0}%` }}
              ></div>
            </div>
            <div className="progress-text" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 8 }}>
              <div>
                <span>生成进度: {generationTask.progress_percentage || 0}%</span>
                <Tag color={generationTask.status === 'running' ? 'processing' : 'default'} style={{ marginLeft: 8 }}>
                  {generationTask.status}
                </Tag>
              </div>
              <Space size="small" style={{ marginLeft: 8 }}>
                {generationTask.status === 'running' && (
                  <Button
                    size="small"
                    onClick={() => handlePauseTask(generationTask.id)}
                    style={{ fontSize: '11px', padding: '2px 8px' }}
                  >
                    暂停
                  </Button>
                )}
                {generationTask.status === 'paused' && (
                  <Button
                    size="small"
                    type="primary"
                    onClick={() => handleResumeTask(generationTask.id)}
                    style={{ fontSize: '11px', padding: '2px 8px' }}
                  >
                    继续
                  </Button>
                )}
                {(generationTask.status === 'failed' || generationTask.status === 'cancelled') && (
                  <Button
                    size="small"
                    onClick={() => handleRetryTask(generationTask.id)}
                    style={{ fontSize: '11px', padding: '2px 8px' }}
                  >
                    重试
                  </Button>
                )}
                {(generationTask.status === 'running' || generationTask.status === 'paused' || generationTask.status === 'pending') && (
                  <Button
                    size="small"
                    danger
                    onClick={() => handleCancelTask(generationTask.id)}
                    style={{ fontSize: '11px', padding: '2px 8px' }}
                  >
                    取消
                  </Button>
                )}
                <Button
                  size="small"
                  type="link"
                  onClick={() => handleViewTaskResult(generationTask)}
                  style={{ fontSize: '11px', padding: '2px 4px' }}
                >
                  查看结果
                </Button>
              </Space>
            </div>
          </>
        )}
        {testCase.script_generation_task_name && !generationTask && (
          <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
            任务: {testCase.script_generation_task_name}
          </div>
        )}
        <div className="pipeline-card-actions">
          <Button
            size="small"
            icon={<EyeOutlined />}
            onClick={() => handleView(testCase)}
            className="pipeline-card-btn"
          >
            查看
          </Button>
          <Button
            size="small"
            icon={<EditOutlined />}
            onClick={() => handleEditScript(testCase)}
            className="pipeline-card-btn"
          >
            编辑脚本
          </Button>
          {testCase.script_content && (
            <>
              <Button
                size="small"
                icon={<BugOutlined />}
                onClick={() => handleValidateScript(testCase)}
                className="pipeline-card-btn"
              >
                语法检查
              </Button>
              <Button
                size="small"
                icon={<PlayCircleOutlined />}
                onClick={() => handleDebugScript(testCase, 'collect')}
                className="pipeline-card-btn"
              >
                调试
              </Button>
            </>
          )}
          <Button
            size="small"
            icon={<PlayCircleOutlined />}
            onClick={() => handleCreateTask(testCase.id)}
            className="pipeline-card-btn pipeline-card-btn-primary"
          >
            创建任务
          </Button>
          <Popconfirm
            title="确定要删除吗？"
            onConfirm={() => handleDelete(testCase.id)}
            okText="确定"
            cancelText="取消"
          >
            <Button
              size="small"
              danger
              icon={<DeleteOutlined />}
              className="pipeline-card-btn"
            >
              删除
            </Button>
          </Popconfirm>
        </div>
        <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
          创建时间: {new Date(testCase.created_at).toLocaleString('zh-CN')}
        </div>
      </div>
    );
  };

  const renderPipelineBoard = () => {
    if (loading) {
      return (
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <Spin size="large" />
        </div>
      );
    }

    if (testCases.length === 0) {
      return (
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <Empty description="暂无测试用例" />
        </div>
      );
    }

    const groupedCases = groupTestCasesByStatus(testCases);

    return (
      <div className="pipeline-board">
        <div className="pipeline-column">
          <div className="pipeline-column-header pending">
            <div className="pipeline-column-title">
              <span>📝 待生成脚本</span>
            </div>
            <div className="pipeline-column-count">{groupedCases.pending.length}</div>
          </div>
          {groupedCases.pending.length === 0 ? (
            <div style={{ textAlign: 'center', color: '#94a3b8', padding: '40px 0' }}>
              暂无待生成脚本的用例
            </div>
          ) : (
            groupedCases.pending.map((tc) => renderTestCaseCard(tc))
          )}
        </div>

        <div className="pipeline-column">
          <div className="pipeline-column-header analyzing">
            <div className="pipeline-column-title">
              <span>⚙️ 生成中</span>
            </div>
            <div className="pipeline-column-count">{groupedCases.generating.length}</div>
          </div>
          {groupedCases.generating.length === 0 ? (
            <div style={{ textAlign: 'center', color: '#94a3b8', padding: '40px 0' }}>
              暂无生成中的用例
            </div>
          ) : (
            groupedCases.generating.map((tc) => renderTestCaseCard(tc, true))
          )}
        </div>

        <div className="pipeline-column">
          <div className="pipeline-column-header analyzed">
            <div className="pipeline-column-title">
              <span>✅ 可执行</span>
            </div>
            <div className="pipeline-column-count">{groupedCases.executable.length}</div>
          </div>
          {groupedCases.executable.length === 0 ? (
            <div style={{ textAlign: 'center', color: '#94a3b8', padding: '40px 0' }}>
              暂无可执行的用例
            </div>
          ) : (
            groupedCases.executable.map((tc) => renderTestCaseCard(tc))
          )}
        </div>
      </div>
    );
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
    <div className="page-container">
      <div className="page-section">
        <h2 className="page-title">测试用例管理</h2>
        
        <div className="page-section">
          <Tabs
            activeKey={activeTab}
            onChange={setActiveTab}
            items={[
              {
                key: 'web',
                label: 'Web',
                children: renderPipelineBoard(),
              },
              {
                key: 'android',
                label: 'Android',
                children: renderPipelineBoard(),
              },
              {
                key: 'ios',
                label: 'iOS',
                children: renderPipelineBoard(),
              },
            ]}
          />
        </div>
      </div>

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

      <DebugDialog
        visible={debugDialogVisible}
        onCancel={() => setDebugDialogVisible(false)}
        testCaseIds={selectedRowKeys as number[]}
      />
    </div>
  );
};

export default TestCases;

