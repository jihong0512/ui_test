import React, { useEffect, useState } from 'react';
import { Button, Modal, Form, Input, Select, message, Popconfirm, Spin, Empty } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import api from '../services/api';

interface ProjectStats {
  screenshotCount: number;
  testCaseCount: number;
  testTaskCount: number;
}

const Projects: React.FC = () => {
  const [projects, setProjects] = useState<any[]>([]);
  const [projectStats, setProjectStats] = useState<Record<number, ProjectStats>>({});
  const [loading, setLoading] = useState(false);
  const [statsLoading, setStatsLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [currentProject, setCurrentProject] = useState<any>(null);
  const [form] = Form.useForm();

  useEffect(() => {
    loadProjects();
  }, []);

  const loadProjects = async () => {
    setLoading(true);
    try {
      const data = await api.getProjects();
      setProjects(data);
      // 加载项目后，获取每个项目的统计数据
      if (data && data.length > 0) {
        loadProjectStats(data);
      }
    } catch (error) {
      message.error('加载项目失败');
    } finally {
      setLoading(false);
    }
  };

  const loadProjectStats = async (projectsList: any[]) => {
    setStatsLoading(true);
    try {
      // 并行获取所有项目的统计数据
      const statsPromises = projectsList.map(async (project) => {
        try {
          const [screenshots, testCases, testTasks] = await Promise.all([
            api.getScreenshots(project.id).catch(() => []),
            api.getTestCases(project.id).catch(() => []),
            api.getTestTasks(project.id).catch(() => []),
          ]);

          // 处理数组或对象响应
          const screenshotList = Array.isArray(screenshots) ? screenshots : (screenshots?.items || []);
          const testCaseList = Array.isArray(testCases) ? testCases : (testCases?.items || []);
          const testTaskList = Array.isArray(testTasks) ? testTasks : (testTasks?.items || []);

          return {
            projectId: project.id,
            stats: {
              screenshotCount: screenshotList.length,
              testCaseCount: testCaseList.length,
              testTaskCount: testTaskList.length,
            },
          };
        } catch (error) {
          return {
            projectId: project.id,
            stats: {
              screenshotCount: 0,
              testCaseCount: 0,
              testTaskCount: 0,
            },
          };
        }
      });

      const statsResults = await Promise.all(statsPromises);
      const statsMap: Record<number, ProjectStats> = {};
      statsResults.forEach(({ projectId, stats }) => {
        statsMap[projectId] = stats;
      });
      setProjectStats(statsMap);
    } catch (error) {
      console.error('加载统计数据失败:', error);
    } finally {
      setStatsLoading(false);
    }
  };

  const handleCreate = () => {
    setCurrentProject(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEdit = (record: any) => {
    setCurrentProject(record);
    form.setFieldsValue(record);
    setModalVisible(true);
  };

  const handleDelete = async (id: number) => {
    try {
      await api.deleteProject(id);
      message.success('删除成功');
      setProjects(projects.filter(p => p.id !== id));
      // 删除统计数据
      const newStats = { ...projectStats };
      delete newStats[id];
      setProjectStats(newStats);
      setTimeout(() => {
        loadProjects();
      }, 100);
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || error.message || '删除失败';
      message.error(errorMessage);
      loadProjects();
    }
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      if (currentProject) {
        await api.updateProject(currentProject.id, values);
        message.success('更新成功');
        setModalVisible(false);
        loadProjects();
      } else {
        const newProject = await api.createProject(values);
        message.success('创建成功');
        setModalVisible(false);
        if (newProject) {
          setProjects([newProject, ...projects]);
          // 为新项目加载统计数据
          loadProjectStats([newProject]);
        }
        setTimeout(() => {
          loadProjects();
        }, 200);
      }
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || error.message || '操作失败';
      message.error(errorMessage);
    }
  };

  const getPlatformBadgeClass = (platform: string) => {
    if (platform === 'web') return 'card-badge badge-web';
    if (platform === 'android') return 'card-badge badge-android';
    if (platform === 'ios') return 'card-badge badge-ios';
    return 'card-badge';
  };

  return (
    <div className="page-container">
      <div className="page-section">
        <div className="page-header">
          <h1 className="page-title">项目管理</h1>
          <Button 
            type="primary" 
            icon={<PlusOutlined />} 
            onClick={handleCreate}
            className="btn-primary-gradient"
          >
            新建项目
          </Button>
        </div>

        {loading ? (
          <div style={{ textAlign: 'center', padding: '60px 0' }}>
            <Spin size="large" />
          </div>
        ) : projects.length === 0 ? (
          <Empty description="暂无项目" />
        ) : (
          <div className="cards-grid">
            {projects.map((project) => (
              <div key={project.id} className="card">
                <div className="card-header">
                  <h3 className="card-title">{project.name}</h3>
                  <span className={getPlatformBadgeClass(project.platform)}>
                    {project.platform?.toUpperCase() || 'N/A'}
                  </span>
                </div>
                <p className="card-description">
                  {project.description || '暂无描述'}
                </p>
                <div className="card-meta">
                  <div className="card-stat">
                    <div className="card-stat-value">
                      {statsLoading ? (
                        <Spin size="small" />
                      ) : (
                        projectStats[project.id]?.screenshotCount ?? '-'
                      )}
                    </div>
                    <div className="card-stat-label">截图</div>
                  </div>
                  <div className="card-stat">
                    <div className="card-stat-value">
                      {statsLoading ? (
                        <Spin size="small" />
                      ) : (
                        projectStats[project.id]?.testCaseCount ?? '-'
                      )}
                    </div>
                    <div className="card-stat-label">用例</div>
                  </div>
                  <div className="card-stat">
                    <div className="card-stat-value">
                      {statsLoading ? (
                        <Spin size="small" />
                      ) : (
                        projectStats[project.id]?.testTaskCount ?? '-'
                      )}
                    </div>
                    <div className="card-stat-label">任务</div>
                  </div>
                </div>
                <div className="card-actions">
                  <Button
                    type="primary"
                    icon={<EditOutlined />}
                    onClick={() => handleEdit(project)}
                    className="card-btn card-btn-primary"
                  >
                    编辑
                  </Button>
                  <Popconfirm
                    title="确定要删除吗？"
                    onConfirm={() => handleDelete(project.id)}
                    okText="确定"
                    cancelText="取消"
                  >
                    <Button
                      danger
                      icon={<DeleteOutlined />}
                      className="card-btn"
                    >
                      删除
                    </Button>
                  </Popconfirm>
                </div>
              </div>
            ))}
          </div>
        )}

        <Modal
          title={currentProject ? '编辑项目' : '新建项目'}
          open={modalVisible}
          onOk={handleSubmit}
          onCancel={() => setModalVisible(false)}
          okText="确定"
          cancelText="取消"
        >
          <Form form={form} layout="vertical">
            <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入项目名称' }]}>
              <Input placeholder="请输入项目名称" />
            </Form.Item>
            <Form.Item name="description" label="描述">
              <Input.TextArea rows={3} placeholder="请输入项目描述" />
            </Form.Item>
            <Form.Item name="platform" label="平台" rules={[{ required: true, message: '请选择平台' }]}>
              <Select placeholder="请选择平台">
                <Select.Option value="web">Web</Select.Option>
                <Select.Option value="android">Android</Select.Option>
                <Select.Option value="ios">iOS</Select.Option>
              </Select>
            </Form.Item>
          </Form>
        </Modal>
      </div>
    </div>
  );
};

export default Projects;
