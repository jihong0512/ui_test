/**
 * 批量操作模态框组件
 */
import React, { useState } from 'react';
import { Modal, Button, Select, InputNumber, message, Progress, Descriptions } from 'antd';
import api from '../services/api';

const { Option } = Select;

interface BatchOperationModalProps {
  visible: boolean;
  onCancel: () => void;
  entityType: 'test_case' | 'test_task';
  selectedIds: number[];
  onSuccess?: () => void;
}

const BatchOperationModal: React.FC<BatchOperationModalProps> = ({
  visible,
  onCancel,
  entityType,
  selectedIds,
  onSuccess,
}) => {
  const [operation, setOperation] = useState<'delete' | 'execute' | 'update'>('delete');
  const [loading, setLoading] = useState(false);
  const [operationId, setOperationId] = useState<number | null>(null);
  const [operationStatus, setOperationStatus] = useState<any>(null);
  const [pollingInterval, setPollingInterval] = useState<NodeJS.Timeout | null>(null);

  const handleSubmit = async () => {
    if (selectedIds.length === 0) {
      message.warning('请先选择要操作的项目');
      return;
    }

    setLoading(true);
    try {
      const response = await api.batchOperation({
        entity_type: entityType,
        entity_ids: selectedIds,
        operation: operation,
      });

      setOperationId(response.operation_id);
      message.success('批量操作已提交，正在后台执行');

      // 开始轮询操作状态
      startPolling(response.operation_id);
    } catch (error: any) {
      message.error(error.response?.data?.message || '批量操作提交失败');
    } finally {
      setLoading(false);
    }
  };

  const startPolling = (opId: number) => {
    const poll = async () => {
      try {
        const status = await api.getBatchOperationStatus(opId);
        setOperationStatus(status);

        if (status.status === 'completed' || status.status === 'failed') {
          if (pollingInterval) {
            clearInterval(pollingInterval);
            setPollingInterval(null);
          }

          if (status.status === 'completed') {
            message.success(`批量操作完成：成功 ${status.success_count}，失败 ${status.failed_count}`);
            onSuccess?.();
          } else {
            message.error('批量操作失败');
          }
        }
      } catch (error) {
        console.error('Failed to poll operation status:', error);
      }
    };

    poll(); // 立即执行一次
    const interval = setInterval(poll, 2000); // 每2秒轮询一次
    setPollingInterval(interval);
  };

  const handleCancel = () => {
    if (pollingInterval) {
      clearInterval(pollingInterval);
      setPollingInterval(null);
    }
    setOperationStatus(null);
    setOperationId(null);
    onCancel();
  };

  return (
    <Modal
      title="批量操作"
      visible={visible}
      onCancel={handleCancel}
      footer={[
        <Button key="cancel" onClick={handleCancel}>
          取消
        </Button>,
        <Button
          key="submit"
          type="primary"
          loading={loading}
          onClick={handleSubmit}
          disabled={!!operationId}
        >
          {operationId ? '执行中...' : '确认'}
        </Button>,
      ]}
      width={600}
    >
      <div>
        <div style={{ marginBottom: 16 }}>
          <label>操作类型：</label>
          <Select
            value={operation}
            onChange={setOperation}
            style={{ width: '100%', marginTop: 8 }}
            disabled={!!operationId}
          >
            <Option value="delete">删除</Option>
            <Option value="execute">执行</Option>
            <Option value="update">更新</Option>
          </Select>
        </div>

        <div style={{ marginBottom: 16 }}>
          <label>选择数量：</label>
          <InputNumber
            value={selectedIds.length}
            disabled
            style={{ width: '100%', marginTop: 8 }}
          />
        </div>

        {operationStatus && (
          <div style={{ marginTop: 24 }}>
            <Descriptions column={1} bordered>
              <Descriptions.Item label="状态">
                {operationStatus.status === 'pending' && '等待中'}
                {operationStatus.status === 'running' && '执行中'}
                {operationStatus.status === 'completed' && '已完成'}
                {operationStatus.status === 'failed' && '失败'}
              </Descriptions.Item>
              <Descriptions.Item label="总数">{operationStatus.total_count}</Descriptions.Item>
              <Descriptions.Item label="成功数">{operationStatus.success_count}</Descriptions.Item>
              <Descriptions.Item label="失败数">{operationStatus.failed_count}</Descriptions.Item>
            </Descriptions>

            {operationStatus.status === 'running' && (
              <Progress
                percent={Math.round(
                  ((operationStatus.success_count + operationStatus.failed_count) /
                    operationStatus.total_count) *
                    100
                )}
                status="active"
                style={{ marginTop: 16 }}
              />
            )}
          </div>
        )}
      </div>
    </Modal>
  );
};

export default BatchOperationModal;

