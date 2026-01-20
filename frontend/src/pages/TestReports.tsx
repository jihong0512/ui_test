import React, { useEffect, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Table,
  Button,
  Space,
  Tag,
  Card,
  Descriptions,
  Badge,
  Progress,
  message,
  Modal,
  Tabs,
  Select,
  Statistic,
  Row,
  Col,
} from 'antd';
import {
  EyeOutlined,
  DownloadOutlined,
  ReloadOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  MinusCircleOutlined,
} from '@ant-design/icons';
import api from '../services/api';

const renderSummaryContent = (summary: any): React.ReactNode => {
  if (summary === null || summary === undefined) {
    return '暂无摘要';
  }

  if (typeof summary === 'string') {
    return summary;
  }

  if (Array.isArray(summary)) {
    return (
      <ul style={{ paddingLeft: 20, marginBottom: 0 }}>
        {summary.map((item, index) => (
          <li key={index}>
            {typeof item === 'string' ? item : JSON.stringify(item)}
          </li>
        ))}
      </ul>
    );
  }

  if (typeof summary === 'object') {
    const {
      total,
      passed,
      failed,
      skipped,
      duration,
      platform,
      test_cases: testCases,
      execution_log: executionLog,
      ...rest
    } = summary;

    const extraEntries = Object.entries(rest || {});

    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {typeof total !== 'undefined' && <div>总用例: {total}</div>}
        {typeof passed !== 'undefined' && <div>通过: {passed}</div>}
        {typeof failed !== 'undefined' && <div>失败: {failed}</div>}
        {typeof skipped !== 'undefined' && <div>跳过: {skipped}</div>}
        {typeof duration !== 'undefined' && <div>耗时: {duration}s</div>}
        {platform && <div>平台: {platform}</div>}
        {Array.isArray(testCases) && testCases.length > 0 && (
          <div>
            <div>测试用例:</div>
            <ul style={{ paddingLeft: 20, marginBottom: 0 }}>
              {testCases.map((testCase, index) => (
                <li key={index}>
                  {typeof testCase === 'string'
                    ? testCase
                    : testCase?.name || JSON.stringify(testCase)}
                </li>
              ))}
            </ul>
          </div>
        )}
        {executionLog && (
          <div>
            执行日志:
            <pre
              style={{
                background: '#f5f5f5',
                padding: '8px',
                borderRadius: 4,
                marginTop: 4,
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
              }}
            >
              {executionLog}
            </pre>
          </div>
        )}
        {extraEntries.length > 0 &&
          extraEntries.map(([key, value]) => (
            <div key={key}>
              {key}: {typeof value === 'string' ? value : JSON.stringify(value)}
            </div>
          ))}
      </div>
    );
  }

  return String(summary);
};

const TestReports: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('web');
  const [selectedReport, setSelectedReport] = useState<any>(null);
  const [reportDetailVisible, setReportDetailVisible] = useState(false);
  const [reportViewVisible, setReportViewVisible] = useState(false);
  const [reportViewUrl, setReportViewUrl] = useState<string>('');

  useEffect(() => {
    loadReports();
  }, [activeTab]);

  // 当URL参数变化时，自动查看报告
  useEffect(() => {
    const taskId = searchParams.get('taskId');
    if (taskId) {
      handleViewReport(Number(taskId));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const loadReports = async () => {
    setLoading(true);
    try {
      const data = await api.getTestReports();
      // 根据平台筛选 - 需要从任务中获取平台信息
      // 暂时显示所有报告，后续可以根据任务信息筛选
      setReports(data);
    } catch (error) {
      message.error('加载测试报告失败');
    } finally {
      setLoading(false);
    }
  };

  const handleViewReport = async (taskId: number) => {
    try {
      const report = await api.getTaskReport(taskId);
      setSelectedReport(report);
      setReportDetailVisible(true);
      // 清除URL参数
      navigate('/test-reports', { replace: true });
    } catch (error: any) {
      message.error(error.response?.data?.detail || '获取报告详情失败');
    }
  };

  const handleViewReportHTML = async (taskId: number) => {
    try {
      // 创建blob URL来显示报告
      const blob = await api.viewTaskReport(taskId);
      const url = window.URL.createObjectURL(blob);
      setReportViewUrl(url);
      setReportViewVisible(true);
    } catch (error: any) {
      message.error(error.response?.data?.detail || '查看报告失败');
    }
  };

  const handleDownloadReport = async (taskId: number) => {
    try {
      const blob = await api.downloadTaskReport(taskId);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `test_report_task_${taskId}.html`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
      message.success('报告下载成功');
    } catch (error: any) {
      message.error(error.response?.data?.detail || '下载报告失败');
    }
  };

  const getStatusColor = (status: string) => {
    const colorMap: any = {
      success: 'success',
      failed: 'error',
      partial: 'warning',
    };
    return colorMap[status] || 'default';
  };

  const columns = [
    {
      title: 'ID',
      dataIndex: 'id',
      key: 'id',
      width: 80,
    },
    {
      title: '任务ID',
      dataIndex: 'task_id',
      key: 'task_id',
      width: 100,
    },
    {
      title: '报告类型',
      dataIndex: 'report_type',
      key: 'report_type',
      render: (type: string) => (
        <Tag color={type === 'allure' ? 'blue' : 'green'}>{type}</Tag>
      ),
    },
    {
      title: '测试统计',
      key: 'statistics',
      render: (_: any, record: any) => (
        <Space>
          <Tag color="success">
            <CheckCircleOutlined /> {record.passed_tests || 0}
          </Tag>
          <Tag color="error">
            <CloseCircleOutlined /> {record.failed_tests || 0}
          </Tag>
          <Tag color="default">
            <MinusCircleOutlined /> {record.skipped_tests || 0}
          </Tag>
        </Space>
      ),
    },
    {
      title: '总计',
      dataIndex: 'total_tests',
      key: 'total_tests',
      width: 80,
      render: (total: number) => <strong>{total || 0}</strong>,
    },
    {
      title: '通过率',
      key: 'pass_rate',
      width: 120,
      render: (_: any, record: any) => {
        const total = record.total_tests || 0;
        const passed = record.passed_tests || 0;
        const rate = total > 0 ? ((passed / total) * 100).toFixed(1) : 0;
        return (
          <Progress
            percent={Number(rate)}
            size="small"
            status={Number(rate) === 100 ? 'success' : Number(rate) >= 80 ? 'normal' : 'exception'}
          />
        );
      },
    },
    {
      title: '执行时长',
      dataIndex: 'duration',
      key: 'duration',
      width: 120,
      render: (duration: number) => duration ? `${duration.toFixed(2)}s` : '-',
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
      width: 250,
      render: (_: any, record: any) => (
        <Space>
          <Button
            type="link"
            icon={<EyeOutlined />}
            onClick={() => handleViewReport(record.task_id)}
          >
            详情
          </Button>
          <Button
            type="link"
            icon={<EyeOutlined />}
            onClick={() => handleViewReportHTML(record.task_id)}
          >
            查看
          </Button>
          <Button
            type="link"
            icon={<DownloadOutlined />}
            onClick={() => handleDownloadReport(record.task_id)}
          >
            下载
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={loadReports} loading={loading}>
          刷新
        </Button>
      </div>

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
                dataSource={reports}
                rowKey="id"
                loading={loading}
                pagination={{ pageSize: 10 }}
              />
            ),
          },
          {
            key: 'android',
            label: 'Android',
            children: (
              <Table
                columns={columns}
                dataSource={reports}
                rowKey="id"
                loading={loading}
                pagination={{ pageSize: 10 }}
              />
            ),
          },
          {
            key: 'ios',
            label: 'iOS',
            children: (
              <Table
                columns={columns}
                dataSource={reports}
                rowKey="id"
                loading={loading}
                pagination={{ pageSize: 10 }}
              />
            ),
          },
        ]}
      />

      {/* 报告详情Modal */}
      <Modal
        title="测试报告详情"
        open={reportDetailVisible}
        onCancel={() => setReportDetailVisible(false)}
        footer={null}
        width={800}
      >
        {selectedReport && (
          <div>
            <Row gutter={16} style={{ marginBottom: 24 }}>
              <Col span={6}>
                <Statistic
                  title="总测试数"
                  value={selectedReport.total_tests || 0}
                  prefix={<CheckCircleOutlined />}
                />
              </Col>
              <Col span={6}>
                <Statistic
                  title="通过"
                  value={selectedReport.passed_tests || 0}
                  valueStyle={{ color: '#3f8600' }}
                  prefix={<CheckCircleOutlined />}
                />
              </Col>
              <Col span={6}>
                <Statistic
                  title="失败"
                  value={selectedReport.failed_tests || 0}
                  valueStyle={{ color: '#cf1322' }}
                  prefix={<CloseCircleOutlined />}
                />
              </Col>
              <Col span={6}>
                <Statistic
                  title="跳过"
                  value={selectedReport.skipped_tests || 0}
                  valueStyle={{ color: '#8c8c8c' }}
                  prefix={<MinusCircleOutlined />}
                />
              </Col>
            </Row>

            <Descriptions bordered column={1}>
              <Descriptions.Item label="任务ID">
                {selectedReport.task_id}
              </Descriptions.Item>
              <Descriptions.Item label="报告类型">
                <Tag color={selectedReport.report_type === 'allure' ? 'blue' : 'green'}>
                  {selectedReport.report_type}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="执行时长">
                {selectedReport.duration ? `${selectedReport.duration.toFixed(2)}秒` : '-'}
              </Descriptions.Item>
              <Descriptions.Item label="通过率">
                {selectedReport.total_tests > 0
                  ? `${((selectedReport.passed_tests / selectedReport.total_tests) * 100).toFixed(2)}%`
                  : '0%'}
              </Descriptions.Item>
              <Descriptions.Item label="创建时间">
                {new Date(selectedReport.created_at).toLocaleString('zh-CN')}
              </Descriptions.Item>
              {typeof selectedReport.summary !== 'undefined' && (
                <Descriptions.Item label="摘要">
                  {renderSummaryContent(selectedReport.summary)}
                </Descriptions.Item>
              )}
            </Descriptions>

            <div style={{ marginTop: 16 }}>
              <Space>
                <Button
                  type="primary"
                  icon={<EyeOutlined />}
                  onClick={() => {
                    setReportDetailVisible(false);
                    handleViewReportHTML(selectedReport.task_id);
                  }}
                >
                  查看完整报告
                </Button>
                <Button
                  icon={<DownloadOutlined />}
                  onClick={() => {
                    handleDownloadReport(selectedReport.task_id);
                  }}
                >
                  下载报告
                </Button>
              </Space>
            </div>
          </div>
        )}
      </Modal>

      {/* 报告查看Modal */}
      <Modal
        title="测试报告"
        open={reportViewVisible}
        onCancel={() => {
          setReportViewVisible(false);
          if (reportViewUrl) {
            window.URL.revokeObjectURL(reportViewUrl);
            setReportViewUrl('');
          }
        }}
        footer={null}
        width="90%"
        style={{ top: 20 }}
        bodyStyle={{ height: '80vh', padding: 0 }}
      >
        {reportViewUrl && (
          <iframe
            src={reportViewUrl}
            style={{ width: '100%', height: '100%', border: 'none' }}
            title="Test Report"
          />
        )}
      </Modal>
    </div>
  );
};

export default TestReports;

