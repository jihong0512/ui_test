import React, { useEffect, useState } from 'react';
import { Table, Button, Space, Tag, Modal, Form, Input, Select, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import api from '../services/api';

const Projects: React.FC = () => {
  const [projects, setProjects] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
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
    } catch (error) {
      message.error('加载项目失败');
    } finally {
      setLoading(false);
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
      // 立即从列表中移除，避免显示已删除的项目
      setProjects(projects.filter(p => p.id !== id));
      // 然后重新加载确保数据同步
      setTimeout(() => {
        loadProjects();
      }, 100);
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || error.message || '删除失败';
      message.error(errorMessage);
      // 如果删除失败，也重新加载列表以确保数据同步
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
        // 更新成功后立即刷新列表
        loadProjects();
      } else {
        const newProject = await api.createProject(values);
        message.success('创建成功');
        setModalVisible(false);
        // 创建成功后，立即将新项目添加到列表顶部，然后刷新确保数据同步
        if (newProject) {
          setProjects([newProject, ...projects]);
        }
        // 延迟刷新确保后端缓存已失效
        setTimeout(() => {
          loadProjects();
        }, 200);
      }
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || error.message || '操作失败';
      message.error(errorMessage);
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 80 },
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '描述', dataIndex: 'description', key: 'description', ellipsis: true },
    {
      title: '平台',
      dataIndex: 'platform',
      key: 'platform',
      render: (platform: string) => (
        <Tag color={platform === 'web' ? 'blue' : platform === 'android' ? 'green' : 'orange'}>
          {platform.toUpperCase()}
        </Tag>
      ),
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
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" icon={<EditOutlined />} onClick={() => handleEdit(record)}>
            编辑
          </Button>
          <Popconfirm title="确定要删除吗？" onConfirm={() => handleDelete(record.id)}>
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
      <div style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>
          新建项目
        </Button>
      </div>
      <Table columns={columns} dataSource={projects} rowKey="id" loading={loading} />
      <Modal
        title={currentProject ? '编辑项目' : '新建项目'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item name="platform" label="平台" rules={[{ required: true }]}>
            <Select>
              <Select.Option value="web">Web</Select.Option>
              <Select.Option value="android">Android</Select.Option>
              <Select.Option value="ios">iOS</Select.Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Projects;

