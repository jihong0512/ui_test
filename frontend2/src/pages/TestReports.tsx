import React, { useEffect, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Button,
  Space,
  Tag,
  Modal,
  Tabs,
  message,
  Descriptions,
  Progress,
  Statistic,
  Row,
  Col,
  Spin,
  Empty,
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
      navigate('/test-reports', { replace: true });
    } catch (error: any) {
      message.error(error.response?.data?.detail || '获取报告详情失败');
    }
  };

  const handleViewReportHTML = async (taskId: number) => {
    try {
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

  const getPassRate = (report: any) => {
    const total = report.total_tests || 0;
    const passed = report.passed_tests || 0;
    return total > 0 ? ((passed / total) * 100).toFixed(1) : 0;
  };

  const filteredReports = reports.filter((report: any) => {
    // 这里可以根据activeTab过滤，但API可能已经过滤了
    return true;
  });

  return (
    <div className="page-container">
      <div className="page-section">
        <div className="page-header">
          <h2 className="page-title">测试报告</h2>
          <Button 
            icon={<ReloadOutlined />} 
            onClick={loadReports} 
            loading={loading} 
            className="btn-primary-gradient"
          >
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
              children: loading ? (
                <div style={{ textAlign: 'center', padding: '60px 0' }}>
                  <Spin size="large" />
                </div>
              ) : filteredReports.length === 0 ? (
                <Empty description="暂无报告" />
              ) : (
                <div className="cards-grid">
                  {filteredReports.map((report) => {
                    const passRate = Number(getPassRate(report));
                    return (
                      <div key={report.id} className="card">
                        <div className="card-header">
                          <h3 className="card-title">任务 #{report.task_id}</h3>
                          <Tag color={report.report_type === 'allure' ? 'blue' : 'green'}>
                            {report.report_type}
                          </Tag>
                        </div>
                        <div className="card-meta">
                          <div className="card-stat">
                            <div className="card-stat-value">{report.total_tests || 0}</div>
                            <div className="card-stat-label">总测试数</div>
                          </div>
                          <div className="card-stat">
                            <div className="card-stat-value" style={{ color: '#10b981' }}>
                              {report.passed_tests || 0}
                            </div>
                            <div className="card-stat-label">通过</div>
                          </div>
                          <div className="card-stat">
                            <div className="card-stat-value" style={{ color: '#ef4444' }}>
                              {report.failed_tests || 0}
                            </div>
                            <div className="card-stat-label">失败</div>
                          </div>
                        </div>
                        <div style={{ marginTop: 16 }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                            <span style={{ fontSize: 14, color: '#64748b' }}>通过率</span>
                            <span style={{ fontSize: 14, fontWeight: 600, color: passRate === 100 ? '#10b981' : passRate >= 80 ? '#f59e0b' : '#ef4444' }}>
                              {passRate}%
                            </span>
                          </div>
                          <Progress
                            percent={passRate}
                            status={passRate === 100 ? 'success' : passRate >= 80 ? 'normal' : 'exception'}
                            strokeColor={passRate === 100 ? '#10b981' : passRate >= 80 ? '#f59e0b' : '#ef4444'}
                          />
                        </div>
                        {report.duration && (
                          <div style={{ marginTop: 12, fontSize: 12, color: '#94a3b8' }}>
                            执行时长: {report.duration.toFixed(2)}秒
                          </div>
                        )}
                        <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
                          创建时间: {new Date(report.created_at).toLocaleString('zh-CN')}
                        </div>
                        <div className="card-actions">
                          <Button
                            type="primary"
                            icon={<EyeOutlined />}
                            onClick={() => handleViewReport(report.task_id)}
                            className="card-btn card-btn-primary"
                          >
                            详情
                          </Button>
                          <Button
                            icon={<EyeOutlined />}
                            onClick={() => handleViewReportHTML(report.task_id)}
                            className="card-btn"
                          >
                            查看
                          </Button>
                          <Button
                            icon={<DownloadOutlined />}
                            onClick={() => handleDownloadReport(report.task_id)}
                            className="card-btn"
                          >
                            下载
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ),
            },
            {
              key: 'android',
              label: 'Android',
              children: loading ? (
                <div style={{ textAlign: 'center', padding: '60px 0' }}>
                  <Spin size="large" />
                </div>
              ) : filteredReports.length === 0 ? (
                <Empty description="暂无报告" />
              ) : (
                <div className="cards-grid">
                  {filteredReports.map((report) => {
                    const passRate = Number(getPassRate(report));
                    return (
                      <div key={report.id} className="card">
                        <div className="card-header">
                          <h3 className="card-title">任务 #{report.task_id}</h3>
                          <Tag color={report.report_type === 'allure' ? 'blue' : 'green'}>
                            {report.report_type}
                          </Tag>
                        </div>
                        <div className="card-meta">
                          <div className="card-stat">
                            <div className="card-stat-value">{report.total_tests || 0}</div>
                            <div className="card-stat-label">总测试数</div>
                          </div>
                          <div className="card-stat">
                            <div className="card-stat-value" style={{ color: '#10b981' }}>
                              {report.passed_tests || 0}
                            </div>
                            <div className="card-stat-label">通过</div>
                          </div>
                          <div className="card-stat">
                            <div className="card-stat-value" style={{ color: '#ef4444' }}>
                              {report.failed_tests || 0}
                            </div>
                            <div className="card-stat-label">失败</div>
                          </div>
                        </div>
                        <div style={{ marginTop: 16 }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                            <span style={{ fontSize: 14, color: '#64748b' }}>通过率</span>
                            <span style={{ fontSize: 14, fontWeight: 600, color: passRate === 100 ? '#10b981' : passRate >= 80 ? '#f59e0b' : '#ef4444' }}>
                              {passRate}%
                            </span>
                          </div>
                          <Progress
                            percent={passRate}
                            status={passRate === 100 ? 'success' : passRate >= 80 ? 'normal' : 'exception'}
                            strokeColor={passRate === 100 ? '#10b981' : passRate >= 80 ? '#f59e0b' : '#ef4444'}
                          />
                        </div>
                        {report.duration && (
                          <div style={{ marginTop: 12, fontSize: 12, color: '#94a3b8' }}>
                            执行时长: {report.duration.toFixed(2)}秒
                          </div>
                        )}
                        <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
                          创建时间: {new Date(report.created_at).toLocaleString('zh-CN')}
                        </div>
                        <div className="card-actions">
                          <Button
                            type="primary"
                            icon={<EyeOutlined />}
                            onClick={() => handleViewReport(report.task_id)}
                            className="card-btn card-btn-primary"
                          >
                            详情
                          </Button>
                          <Button
                            icon={<EyeOutlined />}
                            onClick={() => handleViewReportHTML(report.task_id)}
                            className="card-btn"
                          >
                            查看
                          </Button>
                          <Button
                            icon={<DownloadOutlined />}
                            onClick={() => handleDownloadReport(report.task_id)}
                            className="card-btn"
                          >
                            下载
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ),
            },
            {
              key: 'ios',
              label: 'iOS',
              children: loading ? (
                <div style={{ textAlign: 'center', padding: '60px 0' }}>
                  <Spin size="large" />
                </div>
              ) : filteredReports.length === 0 ? (
                <Empty description="暂无报告" />
              ) : (
                <div className="cards-grid">
                  {filteredReports.map((report) => {
                    const passRate = Number(getPassRate(report));
                    return (
                      <div key={report.id} className="card">
                        <div className="card-header">
                          <h3 className="card-title">任务 #{report.task_id}</h3>
                          <Tag color={report.report_type === 'allure' ? 'blue' : 'green'}>
                            {report.report_type}
                          </Tag>
                        </div>
                        <div className="card-meta">
                          <div className="card-stat">
                            <div className="card-stat-value">{report.total_tests || 0}</div>
                            <div className="card-stat-label">总测试数</div>
                          </div>
                          <div className="card-stat">
                            <div className="card-stat-value" style={{ color: '#10b981' }}>
                              {report.passed_tests || 0}
                            </div>
                            <div className="card-stat-label">通过</div>
                          </div>
                          <div className="card-stat">
                            <div className="card-stat-value" style={{ color: '#ef4444' }}>
                              {report.failed_tests || 0}
                            </div>
                            <div className="card-stat-label">失败</div>
                          </div>
                        </div>
                        <div style={{ marginTop: 16 }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                            <span style={{ fontSize: 14, color: '#64748b' }}>通过率</span>
                            <span style={{ fontSize: 14, fontWeight: 600, color: passRate === 100 ? '#10b981' : passRate >= 80 ? '#f59e0b' : '#ef4444' }}>
                              {passRate}%
                            </span>
                          </div>
                          <Progress
                            percent={passRate}
                            status={passRate === 100 ? 'success' : passRate >= 80 ? 'normal' : 'exception'}
                            strokeColor={passRate === 100 ? '#10b981' : passRate >= 80 ? '#f59e0b' : '#ef4444'}
                          />
                        </div>
                        {report.duration && (
                          <div style={{ marginTop: 12, fontSize: 12, color: '#94a3b8' }}>
                            执行时长: {report.duration.toFixed(2)}秒
                          </div>
                        )}
                        <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
                          创建时间: {new Date(report.created_at).toLocaleString('zh-CN')}
                        </div>
                        <div className="card-actions">
                          <Button
                            type="primary"
                            icon={<EyeOutlined />}
                            onClick={() => handleViewReport(report.task_id)}
                            className="card-btn card-btn-primary"
                          >
                            详情
                          </Button>
                          <Button
                            icon={<EyeOutlined />}
                            onClick={() => handleViewReportHTML(report.task_id)}
                            className="card-btn"
                          >
                            查看
                          </Button>
                          <Button
                            icon={<DownloadOutlined />}
                            onClick={() => handleDownloadReport(report.task_id)}
                            className="card-btn"
                          >
                            下载
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ),
            },
          ]}
        />
      </div>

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
