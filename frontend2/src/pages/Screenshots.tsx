import React, { useEffect, useState } from 'react';
import { Button, Image, Modal, Form, Input, Select, message, Upload, Checkbox, Empty, Spin } from 'antd';
import { PlusOutlined, UploadOutlined, DeleteOutlined, EditOutlined, RocketOutlined, FilterOutlined, EyeOutlined } from '@ant-design/icons';
import type { UploadFile } from 'antd';
import api from '../services/api';

const Screenshots: React.FC = () => {
  const [screenshots, setScreenshots] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [uploadModalVisible, setUploadModalVisible] = useState(false);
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
  const [previewVisible, setPreviewVisible] = useState(false);
  const [previewImage, setPreviewImage] = useState<string>('');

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
      
      try {
        await api.triggerBatchAnalysis(filterProjectId, filterPlatform, 20);
        console.log('Triggered batch analysis for screenshots');
      } catch (error) {
        console.error('Failed to trigger batch analysis:', error);
      }
    } catch (error) {
      message.error('加载截图失败');
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async () => {
    try {
      const values = await uploadForm.validateFields();
      if (fileList.length === 0) {
        message.error('请至少选择一个文件');
        return;
      }

      if (fileList.length > 50) {
        message.error('每次最多只能上传50张图片');
        return;
      }

      const maxSize = 100 * 1024 * 1024;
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
      let screenshotIds: number[] = [];
      if (values.screenshot_ids) {
        if (Array.isArray(values.screenshot_ids)) {
          screenshotIds = values.screenshot_ids;
        } else if (typeof values.screenshot_ids === 'string') {
          screenshotIds = values.screenshot_ids.split(',').map((id: string) => parseInt(id.trim())).filter((id: number) => !isNaN(id));
        }
      }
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

  const handlePreview = (record: any) => {
    const url = record.presigned_url || '';
    if (!url) {
      message.warning('该截图暂无预览');
      return;
    }
    const imageUrl = url.startsWith('http') 
      ? url 
      : `${process.env.REACT_APP_API_URL || 'http://localhost:8007'}${url}`;
    setPreviewImage(imageUrl);
    setPreviewVisible(true);
  };

  const getPlatformBadgeClass = (platform: string) => {
    if (platform === 'web') return 'card-badge badge-web';
    if (platform === 'android') return 'card-badge badge-android';
    if (platform === 'ios') return 'card-badge badge-ios';
    return 'card-badge';
  };

  const toggleSelection = (id: number) => {
    if (selectedRowKeys.includes(id)) {
      setSelectedRowKeys(selectedRowKeys.filter(key => key !== id));
    } else {
      setSelectedRowKeys([...selectedRowKeys, id]);
    }
  };

  return (
    <div className="page-container">
      <div className="page-section">
        <div className="page-header">
          <h1 className="page-title">截图管理</h1>
          <div style={{ display: 'flex', gap: 8 }}>
            <Button 
              type="primary" 
              icon={<UploadOutlined />} 
              onClick={() => setUploadModalVisible(true)}
              className="btn-primary-gradient"
            >
              上传截图
            </Button>
            <Button
              type="primary"
              icon={<RocketOutlined />}
              onClick={handleCreateScriptGenerationTask}
              disabled={selectedRowKeys.length === 0}
              className="btn-primary-gradient"
            >
              生成脚本任务 {selectedRowKeys.length > 0 && `(${selectedRowKeys.length})`}
            </Button>
            <Button
              danger
              icon={<DeleteOutlined />}
              onClick={handleBatchDelete}
              disabled={selectedRowKeys.length === 0}
            >
              批量删除 {selectedRowKeys.length > 0 && `(${selectedRowKeys.length})`}
            </Button>
          </div>
        </div>

        <div className="filter-bar">
          <FilterOutlined style={{ color: '#999' }} />
          <Select
            placeholder="筛选项目"
            allowClear
            style={{ width: 150 }}
            value={filterProjectId}
            onChange={(value) => setFilterProjectId(value)}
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
            onChange={(value) => setFilterPlatform(value)}
          >
            <Select.Option value="web">Web</Select.Option>
            <Select.Option value="android">Android</Select.Option>
            <Select.Option value="ios">iOS</Select.Option>
          </Select>
        </div>

        {loading ? (
          <div style={{ textAlign: 'center', padding: '60px 0' }}>
            <Spin size="large" />
          </div>
        ) : screenshots.length === 0 ? (
          <Empty description="暂无截图" />
        ) : (
          <div className="cards-grid">
            {screenshots.map((screenshot) => {
              const isSelected = selectedRowKeys.includes(screenshot.id);
              const url = screenshot.presigned_url || '';
              const imageUrl = url.startsWith('http') 
                ? url 
                : url ? `${process.env.REACT_APP_API_URL || 'http://localhost:8007'}${url}` : '';

              return (
                <div 
                  key={screenshot.id} 
                  className="screenshot-card"
                  style={{ position: 'relative' }}
                >
                  <Checkbox
                    checked={isSelected}
                    onChange={() => toggleSelection(screenshot.id)}
                    style={{
                      position: 'absolute',
                      top: 12,
                      left: 12,
                      zIndex: 10,
                      background: 'rgba(255, 255, 255, 0.9)',
                      padding: '4px',
                      borderRadius: '4px',
                    }}
                  />
                  <div className="screenshot-image-wrapper">
                    {imageUrl ? (
                      <img src={imageUrl} alt={screenshot.page_title || '截图'} />
                    ) : (
                      <div style={{ color: '#9ca3af', fontSize: 14 }}>无预览</div>
                    )}
                    <div className="screenshot-overlay">
                      <Button
                        type="primary"
                        icon={<EyeOutlined />}
                        onClick={(e) => {
                          e.stopPropagation();
                          handlePreview(screenshot);
                        }}
                        style={{ background: 'white', color: '#8b5cf6', border: 'none' }}
                      >
                        查看
                      </Button>
                      <Button
                        type="primary"
                        icon={<EditOutlined />}
                        onClick={(e) => {
                          e.stopPropagation();
                          openEdit(screenshot);
                        }}
                        style={{ background: 'white', color: '#8b5cf6', border: 'none' }}
                      >
                        编辑
                      </Button>
                    </div>
                  </div>
                  <div className="screenshot-card-meta">
                    <div className="screenshot-card-title">
                      {screenshot.page_title || `截图 #${screenshot.id}`}
                    </div>
                    <div className="screenshot-card-info">
                      <span>
                        <span className="status-dot analyzed"></span>
                        已分析
                      </span>
                      <span className={getPlatformBadgeClass(screenshot.platform)}>
                        {screenshot.platform?.toUpperCase() || 'N/A'}
                      </span>
                    </div>
                    <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
                      {screenshot.project_name || `项目 ${screenshot.project_id}`}
                    </div>
                    <div style={{ marginTop: 12, display: 'flex', gap: 8 }}>
                      <Button
                        size="small"
                        icon={<EditOutlined />}
                        onClick={() => openEdit(screenshot)}
                        style={{ flex: 1 }}
                      >
                        编辑
                      </Button>
                      <Button
                        size="small"
                        danger
                        icon={<DeleteOutlined />}
                        onClick={() => handleDelete(screenshot.id)}
                        style={{ flex: 1 }}
                      >
                        删除
                      </Button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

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
                const limitedFileList = newFileList.slice(0, 50);
                if (newFileList.length > 50) {
                  message.warning('最多只能上传50张图片，已自动截取前50张');
                }
                
                const maxSize = 100 * 1024 * 1024;
                const totalSize = limitedFileList.reduce((sum, file) => {
                  const fileSize = file.originFileObj?.size || 0;
                  return sum + fileSize;
                }, 0);

                if (totalSize > maxSize) {
                  message.error(`总文件大小不能超过100MB，当前总大小为 ${(totalSize / 1024 / 1024).toFixed(2)}MB`);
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

      <Modal
        open={previewVisible}
        footer={null}
        onCancel={() => setPreviewVisible(false)}
        width={800}
        centered
      >
        <img alt="预览" style={{ width: '100%' }} src={previewImage} />
      </Modal>
    </div>
  );
};

export default Screenshots;
