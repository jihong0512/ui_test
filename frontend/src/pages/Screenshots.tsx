import React, { useEffect, useState } from 'react';
import { Table, Button, Image, Tag, Modal, Form, Input, Select, message, Upload } from 'antd';
import { PlusOutlined, UploadOutlined, DeleteOutlined, EditOutlined, RocketOutlined, FilterOutlined } from '@ant-design/icons';
import type { UploadFile } from 'antd';
import api from '../services/api';

const Screenshots: React.FC = () => {
  const [screenshots, setScreenshots] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [uploadModalVisible, setUploadModalVisible] = useState(false);
  const [crawlType, setCrawlType] = useState<'web' | 'android'>('web');
  const [form] = Form.useForm();
  const [uploadForm] = Form.useForm();
  const [projects, setProjects] = useState<any[]>([]);
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [uploading, setUploading] = useState(false);
  const [editModalVisible, setEditModalVisible] = useState(false);
  const [editingRecord, setEditingRecord] = useState<any | null>(null);
  const [editForm] = Form.useForm();
  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([]);
  const [scriptGenerationModalVisible, setScriptGenerationModalVisible] = useState(false);
  const [scriptGenerationForm] = Form.useForm();
  const [scriptGenerationSubmitting, setScriptGenerationSubmitting] = useState(false);
  const [filterProjectId, setFilterProjectId] = useState<number | undefined>(undefined);
  const [filterPlatform, setFilterPlatform] = useState<string | undefined>(undefined);

  useEffect(() => {
    loadProjects();
  }, []);

  useEffect(() => {
    loadScreenshots();
  }, [filterProjectId, filterPlatform]);

  const loadProjects = async () => {
    try {
      const data = await api.getProjects();
      setProjects(data);
    } catch (error) {
      message.error('加载项目列表失败');
    }
  };

  const loadScreenshots = async () => {
    setLoading(true);
    try {
      const data = await api.getScreenshots(filterProjectId, filterPlatform);
      setScreenshots(data);
      
      // 加载截图列表后，触发批量分析（每次20张）
      // 静默触发，不显示错误提示，避免干扰用户体验
      try {
        await api.triggerBatchAnalysis(filterProjectId, filterPlatform, 20);
        console.log('Triggered batch analysis for screenshots');
      } catch (error) {
        // 静默失败，不影响截图列表的显示
        console.error('Failed to trigger batch analysis:', error);
      }
    } catch (error) {
      message.error('加载截图失败');
    } finally {
      setLoading(false);
    }
  };


  const handleCrawl = async () => {
    try {
      const values = await form.validateFields();
      if (crawlType === 'web') {
        await api.crawlWeb(values);
      } else {
        await api.crawlAndroid(values);
      }
      message.success('爬取任务已启动');
      setModalVisible(false);
      setTimeout(loadScreenshots, 5000);
    } catch (error) {
      message.error('启动爬取任务失败');
    }
  };

  const handleUpload = async () => {
    try {
      const values = await uploadForm.validateFields();
      if (fileList.length === 0) {
        message.error('请至少选择一个文件');
        return;
      }

      // 检查文件数量限制
      if (fileList.length > 50) {
        message.error('每次最多只能上传50张图片');
        return;
      }

      // 检查总大小限制（100M = 100 * 1024 * 1024 字节）
      const maxSize = 100 * 1024 * 1024; // 100MB
      const totalSize = fileList.reduce((sum, file) => {
        const fileSize = file.originFileObj?.size || 0;
        return sum + fileSize;
      }, 0);

      if (totalSize > maxSize) {
        message.error(`总文件大小不能超过100MB，当前总大小为 ${(totalSize / 1024 / 1024).toFixed(2)}MB`);
        return;
      }

      setUploading(true);
      const files = fileList.map((file) => file.originFileObj as File);
      await api.uploadScreenshots(values.project_id, values.platform, files);
      message.success('上传成功');
      setUploadModalVisible(false);
      uploadForm.resetFields();
      setFileList([]);
      
      // 重新加载截图列表（会触发批量分析）
      await loadScreenshots();
    } catch (error: any) {
      message.error(error.response?.data?.detail || '上传失败');
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: number) => {
    Modal.confirm({
      title: '确认删除该截图？',
      okText: '删除',
      okButtonProps: { danger: true },
      cancelText: '取消',
      onOk: async () => {
        try {
          await api.deleteScreenshot(id);
          message.success('删除成功');
          loadScreenshots();
        } catch {
          message.error('删除失败');
        }
      },
    });
  };

  const handleBatchDelete = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请至少选择一个截图');
      return;
    }

    Modal.confirm({
      title: `确认删除选中的 ${selectedRowKeys.length} 个截图？`,
      content: '此操作不可恢复',
      okText: '删除',
      okButtonProps: { danger: true },
      cancelText: '取消',
      onOk: async () => {
        try {
          const result = await api.batchDeleteScreenshots(selectedRowKeys as number[]);
          message.success(`成功删除 ${result.deleted_count} 个截图`);
          setSelectedRowKeys([]);
          loadScreenshots();
        } catch (error: any) {
          message.error(error.response?.data?.detail || '批量删除失败');
        }
      },
    });
  };

  const handleCreateScriptGenerationTask = () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请至少选择一个截图');
      return;
    }

    // 获取第一个截图的项目ID和平台
    const firstScreenshot = screenshots.find(s => s.id === selectedRowKeys[0]);
    if (!firstScreenshot) {
      message.error('无法获取截图信息');
      return;
    }

    scriptGenerationForm.resetFields();
    scriptGenerationForm.setFieldsValue({
      project_id: firstScreenshot.project_id,
      platform: firstScreenshot.platform,
      screenshot_ids: selectedRowKeys as number[],
    });
    setScriptGenerationModalVisible(true);
  };

  const handleSubmitScriptGenerationTask = async () => {
    try {
      if (scriptGenerationSubmitting) {
        return;
      }
      const values = await scriptGenerationForm.validateFields();
      setScriptGenerationSubmitting(true);
      // 确保 screenshot_ids 是数组格式
      let screenshotIds: number[] = [];
      if (values.screenshot_ids) {
        if (Array.isArray(values.screenshot_ids)) {
          screenshotIds = values.screenshot_ids;
        } else if (typeof values.screenshot_ids === 'string') {
          // 如果是字符串，尝试解析
          screenshotIds = values.screenshot_ids.split(',').map((id: string) => parseInt(id.trim())).filter((id: number) => !isNaN(id));
        }
      }
      // 如果没有从表单获取到，使用 selectedRowKeys
      if (screenshotIds.length === 0 && selectedRowKeys.length > 0) {
        screenshotIds = selectedRowKeys.map(key => Number(key)).filter(id => !isNaN(id));
      }
      
      await api.createScriptGenerationTask({
        task_name: values.name,
        project_id: values.project_id,
        platform: values.platform,
        screenshot_ids: screenshotIds.length > 0 ? screenshotIds : undefined,
        generation_config: {
          vision_model: values.vision_model || 'gpt-4-vision-preview',
          use_midscene: values.use_midscene !== false,
          use_cache: values.use_cache !== false
        }
      });
      
      message.success('脚本生成任务已创建，请在测试用例页面查看任务进度');
      setScriptGenerationModalVisible(false);
      setSelectedRowKeys([]);
      scriptGenerationForm.resetFields();
    } catch (error: any) {
      if (error?.errorFields) {
        message.warning('请完善必填信息');
      } else {
        message.error(error.response?.data?.detail || '创建任务失败');
      }
    } finally {
      setScriptGenerationSubmitting(false);
    }
  };

  const openEdit = (record: any) => {
    setEditingRecord(record);
    setEditModalVisible(true);
    editForm.setFieldsValue({
      page_title: record.page_title,
      page_url: record.page_url,
    });
  };

  const handleEditOk = async () => {
    try {
      const values = await editForm.validateFields();
      await api.updateScreenshot(editingRecord.id, {
        page_title: values.page_title,
        page_url: values.page_url,
      });
      message.success('更新成功');
      setEditModalVisible(false);
      setEditingRecord(null);
      editForm.resetFields();
      loadScreenshots();
    } catch {
      message.error('更新失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 80 },
    {
      title: '预览',
      dataIndex: 'presigned_url',
      key: 'preview',
      width: 120,
      render: (_: string, record: any) => {
        const url = record.presigned_url || '';
        if (!url) {
          return (
            <div style={{ 
              width: 80, 
              height: 80, 
              display: 'flex', 
              alignItems: 'center', 
              justifyContent: 'center',
              backgroundColor: '#f5f5f5',
              border: '1px dashed #d9d9d9',
              borderRadius: 4,
              color: '#999',
              fontSize: 12
            }}>
              无预览
            </div>
          );
        }
        // 如果 URL 是相对路径，转换为完整 URL
        const imageUrl = url.startsWith('http') 
          ? url 
          : `${process.env.REACT_APP_API_URL || 'http://localhost:8007'}${url}`;
        return (
          <Image 
            src={imageUrl} 
            width={80} 
            height={80}
            style={{ objectFit: 'cover' }}
            fallback="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='80' height='80'%3E%3Crect fill='%23f5f5f5' width='80' height='80'/%3E%3Ctext fill='%23999' font-family='sans-serif' font-size='12' x='50%25' y='50%25' text-anchor='middle' dy='.3em'%3E加载失败%3C/text%3E%3C/svg%3E"
            preview={{
              mask: '查看大图',
            }}
          />
        );
      },
    },
    { title: '页面标题', dataIndex: 'page_title', key: 'page_title', ellipsis: true },
    { title: '页面URL', dataIndex: 'page_url', key: 'page_url', ellipsis: true },
    {
      title: '项目',
      dataIndex: 'project_name',
      key: 'project_name',
      width: 150,
      render: (projectName: string, record: any) => (
        <Tag color="purple">{projectName || `项目 ${record.project_id}`}</Tag>
      ),
    },
    {
      title: '平台',
      dataIndex: 'platform',
      key: 'platform',
      width: 100,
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
      width: 180,
      render: (_: any, record: any) => (
        <>
          <Button type="link" icon={<EditOutlined />} onClick={() => openEdit(record)}>
            修改
          </Button>
          <Button type="link" danger icon={<DeleteOutlined />} onClick={() => handleDelete(record.id)}>
            删除
          </Button>
        </>
      ),
    },
  ];

  const rowSelection = {
    selectedRowKeys,
    onChange: (selectedKeys: React.Key[]) => {
      setSelectedRowKeys(selectedKeys);
    },
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        {/* 自动遍历功能已屏蔽 */}
        {/* <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalVisible(true)}>
          开始爬取
        </Button> */}
        <Button type="default" icon={<UploadOutlined />} onClick={() => setUploadModalVisible(true)}>
          上传截图
        </Button>
        <Button
          type="primary"
          icon={<RocketOutlined />}
          onClick={handleCreateScriptGenerationTask}
          disabled={selectedRowKeys.length === 0}
          style={{ backgroundColor: '#1890ff' }}
        >
          生成脚本任务 {selectedRowKeys.length > 0 && `(${selectedRowKeys.length})`}
        </Button>
        <Button
          type="default"
          danger
          icon={<DeleteOutlined />}
          onClick={handleBatchDelete}
          disabled={selectedRowKeys.length === 0}
        >
          批量删除 {selectedRowKeys.length > 0 && `(${selectedRowKeys.length})`}
        </Button>
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'center' }}>
          <FilterOutlined style={{ color: '#999' }} />
          <Select
            placeholder="筛选项目"
            allowClear
            style={{ width: 150 }}
            value={filterProjectId}
            onChange={(value) => {
              setFilterProjectId(value);
            }}
          >
            {projects.map((project) => (
              <Select.Option key={project.id} value={project.id}>
                {project.name}
              </Select.Option>
            ))}
          </Select>
          <Select
            placeholder="筛选平台"
            allowClear
            style={{ width: 120 }}
            value={filterPlatform}
            onChange={(value) => {
              setFilterPlatform(value);
            }}
          >
            <Select.Option value="web">Web</Select.Option>
            <Select.Option value="android">Android</Select.Option>
            <Select.Option value="ios">iOS</Select.Option>
          </Select>
        </div>
      </div>
      <Table
        columns={columns}
        dataSource={screenshots}
        rowKey="id"
        loading={loading}
        rowSelection={rowSelection}
      />
      {/* 自动遍历功能已屏蔽 */}
      {/* <Modal
        title="配置爬取任务"
        open={modalVisible}
        onOk={handleCrawl}
        onCancel={() => setModalVisible(false)}
      >
        <Form form={form} layout="vertical">
          <Form.Item label="爬取类型">
            <Select value={crawlType} onChange={setCrawlType}>
              <Select.Option value="web">Web</Select.Option>
              <Select.Option value="android">Android</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="project_id" label="项目ID" rules={[{ required: true }]}>
            <Input type="number" />
          </Form.Item>
          {crawlType === 'web' ? (
            <>
              <Form.Item name="url" label="URL" rules={[{ required: true }]}>
                <Input placeholder="https://example.com" />
              </Form.Item>
              <Form.Item name="username" label="用户名">
                <Input />
              </Form.Item>
              <Form.Item name="password" label="密码">
                <Input.Password />
              </Form.Item>
            </>
          ) : (
            <>
              <Form.Item name="package" label="包名" rules={[{ required: true }]}>
                <Input placeholder="com.example.app" />
              </Form.Item>
              <Form.Item name="activity" label="Activity" rules={[{ required: true }]}>
                <Input placeholder=".MainActivity" />
              </Form.Item>
              <Form.Item name="username" label="用户名">
                <Input />
              </Form.Item>
              <Form.Item name="password" label="密码">
                <Input.Password />
              </Form.Item>
            </>
          )}
        </Form>
      </Modal> */}
      <Modal
        title="编辑截图信息"
        open={editModalVisible}
        onOk={handleEditOk}
        onCancel={() => {
          setEditModalVisible(false);
          setEditingRecord(null);
          editForm.resetFields();
        }}
        okText="保存"
        cancelText="取消"
      >
        <Form form={editForm} layout="vertical">
          <Form.Item name="page_title" label="页面标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="page_url" label="页面URL" rules={[{ type: 'url', message: '请输入合法的URL' }]}>
            <Input placeholder="https://example.com/page" />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title="上传截图"
        open={uploadModalVisible}
        onOk={handleUpload}
        onCancel={() => {
          setUploadModalVisible(false);
          uploadForm.resetFields();
          setFileList([]);
        }}
        confirmLoading={uploading}
        okText="上传"
        cancelText="取消"
      >
        <Form form={uploadForm} layout="vertical">
          <Form.Item
            name="project_id"
            label="项目"
            rules={[{ required: true, message: '请选择项目' }]}
          >
            <Select placeholder="请选择项目" showSearch optionFilterProp="children">
              {projects.map((project) => (
                <Select.Option key={project.id} value={project.id}>
                  {project.name} ({project.platform})
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item
            name="platform"
            label="截图类型"
            rules={[{ required: true, message: '请选择截图类型' }]}
          >
            <Select placeholder="请选择截图类型">
              <Select.Option value="web">Web</Select.Option>
              <Select.Option value="android">Android</Select.Option>
              <Select.Option value="ios">iOS</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item
            label="选择图片"
            required
            rules={[{ required: true, message: '请至少上传一张图片' }]}
          >
            <Upload
              listType="picture-card"
              fileList={fileList}
              onChange={({ fileList: newFileList }) => {
                // 限制最多50张图片
                const limitedFileList = newFileList.slice(0, 50);
                if (newFileList.length > 50) {
                  message.warning('最多只能上传50张图片，已自动截取前50张');
                }
                
                // 检查总大小限制
                const maxSize = 100 * 1024 * 1024; // 100MB
                const totalSize = limitedFileList.reduce((sum, file) => {
                  const fileSize = file.originFileObj?.size || 0;
                  return sum + fileSize;
                }, 0);

                if (totalSize > maxSize) {
                  message.error(`总文件大小不能超过100MB，当前总大小为 ${(totalSize / 1024 / 1024).toFixed(2)}MB`);
                  // 移除导致超限的文件
                  let currentSize = 0;
                  const validFileList: UploadFile[] = [];
                  for (const file of limitedFileList) {
                    const fileSize = file.originFileObj?.size || 0;
                    if (currentSize + fileSize <= maxSize) {
                      validFileList.push(file);
                      currentSize += fileSize;
                    } else {
                      break;
                    }
                  }
                  setFileList(validFileList);
                } else {
                  setFileList(limitedFileList);
                }
              }}
              beforeUpload={() => false}
              accept="image/*"
              multiple
            >
              {fileList.length >= 50 ? null : (
                <div>
                  <PlusOutlined />
                  <div style={{ marginTop: 8 }}>上传</div>
                </div>
              )}
            </Upload>
            <div style={{ marginTop: 8, color: '#999', fontSize: 12 }}>
              支持上传多个图片，最多50张，总大小不超过100MB，支持格式：PNG、JPG、JPEG、GIF、BMP
            </div>
          </Form.Item>
        </Form>
      </Modal>

      {/* 生成脚本任务配置弹窗 */}
      <Modal
        title="创建脚本生成任务"
        open={scriptGenerationModalVisible}
        onOk={handleSubmitScriptGenerationTask}
        onCancel={() => {
          setScriptGenerationModalVisible(false);
        }}
        afterClose={() => {
          scriptGenerationForm.resetFields();
          setScriptGenerationSubmitting(false);
        }}
        width={600}
        okText="确定"
        cancelText="取消"
        confirmLoading={scriptGenerationSubmitting}
      >
        <Form form={scriptGenerationForm} layout="vertical">
          <Form.Item
            name="name"
            label="任务名称"
            rules={[{ required: true, message: '请输入任务名称' }]}
          >
            <Input placeholder="例如：基于选中截图生成自动化脚本" />
          </Form.Item>
          <Form.Item
            name="project_id"
            label="项目"
            rules={[{ required: true, message: '请选择项目' }]}
          >
            <Select placeholder="选择项目" disabled>
              {projects.map((project) => (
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
            <Select disabled>
              <Select.Option value="web">Web</Select.Option>
              <Select.Option value="android">Android</Select.Option>
              <Select.Option value="ios">iOS</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item
            name="screenshot_ids"
            label="选中的截图"
            initialValue={selectedRowKeys}
            hidden
          >
            <Input type="hidden" />
          </Form.Item>
          <div>
            <div style={{ marginBottom: 8, color: 'rgba(0, 0, 0, 0.85)' }}>选中的截图</div>
            <Input.TextArea 
              rows={3} 
              disabled 
              value={selectedRowKeys.join(', ')}
              placeholder="已选中的截图ID"
            />
          </div>
          <div style={{ color: '#999', fontSize: 12, marginTop: -16, marginBottom: 16 }}>
            已选择 {selectedRowKeys.length} 张截图，任务创建后可在测试用例页面查看进度
          </div>
        </Form>
      </Modal>
    </div>
  );
};

export default Screenshots;

