/**
 * API服务
 */
import axios, { AxiosInstance } from 'axios';

const DEFAULT_BACKEND_PORT = process.env.REACT_APP_API_PORT || '8007';

const resolveApiBaseUrl = (): string => {
  const envUrl = process.env.REACT_APP_API_URL;
  if (envUrl) {
    return envUrl.replace(/\/$/, '');
  }

  // 在开发环境中，使用相对路径通过 setupProxy.js 代理
  // 在生产环境中，使用完整的后端URL
  if (process.env.NODE_ENV === 'development') {
    // 使用空字符串，让请求通过代理
    return '';
  }

  // 生产环境或未设置开发模式时，使用完整URL
  return `http://localhost:${DEFAULT_BACKEND_PORT}`;
};

const API_BASE_URL = resolveApiBaseUrl();

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL ? `${API_BASE_URL}/api/v1` : '/api/v1',
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // 请求拦截器 - 已移除 token 认证
    this.client.interceptors.request.use(
      (config) => {
        return config;
      },
      (error) => {
        return Promise.reject(error);
      }
    );

    // 响应拦截器
    this.client.interceptors.response.use(
      (response) => response,
      (error) => {
        return Promise.reject(error);
      }
    );
  }

  // 认证相关
  async login(username: string, password: string) {
    const formData = new FormData();
    formData.append('username', username);
    formData.append('password', password);
    
    const response = await this.client.post('/auth/login', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  async register(username: string, email: string, password: string) {
    const response = await this.client.post('/auth/register', {
      username,
      email,
      password,
    });
    return response.data;
  }

  async getCurrentUser() {
    const response = await this.client.get('/auth/me');
    return response.data;
  }

  // 项目相关
  async getProjects(platform?: string) {
    const params = platform ? { platform } : {};
    const response = await this.client.get('/projects/', { params });
    return response.data;
  }

  async getProject(id: number) {
    const response = await this.client.get(`/projects/${id}`);
    return response.data;
  }

  async createProject(data: any) {
    const response = await this.client.post('/projects/', data);
    return response.data;
  }

  async updateProject(id: number, data: any) {
    const response = await this.client.put(`/projects/${id}`, data);
    return response.data;
  }

  async deleteProject(id: number) {
    await this.client.delete(`/projects/${id}`);
  }

  // 截图相关
  async getScreenshots(projectId?: number, platform?: string) {
    const params: any = {};
    if (projectId) params.project_id = projectId;
    if (platform) params.platform = platform;
    const response = await this.client.get('/screenshots/', { params });
    return response.data;
  }

  async getScreenshot(id: number) {
    const response = await this.client.get(`/screenshots/${id}`);
    return response.data;
  }

  async updateScreenshot(id: number, data: { page_title?: string; page_url?: string; meta_data?: any }) {
    const response = await this.client.put(`/screenshots/${id}`, data);
    return response.data;
  }

  async crawlWeb(data: any) {
    const response = await this.client.post('/screenshots/crawl/web', data);
    return response.data;
  }

  async crawlAndroid(data: any) {
    const response = await this.client.post('/screenshots/crawl/android', data);
    return response.data;
  }

  async deleteScreenshot(id: number) {
    await this.client.delete(`/screenshots/${id}`);
  }

  async batchDeleteScreenshots(screenshotIds: number[]) {
    const response = await this.client.post('/screenshots/batch-delete', {
      screenshot_ids: screenshotIds,
    });
    return response.data;
  }

  async triggerBatchAnalysis(projectId?: number, platform?: string, batchSize: number = 20) {
    const params: any = { batch_size: batchSize };
    if (projectId) params.project_id = projectId;
    if (platform) params.platform = platform;
    const response = await this.client.post('/screenshots/trigger-batch-analysis', null, { params });
    return response.data;
  }

  async uploadScreenshots(projectId: number, platform: string, files: File[]) {
    const formData = new FormData();
    formData.append('project_id', projectId.toString());
    formData.append('platform', platform);
    files.forEach((file) => {
      formData.append('files', file);
    });
    
    const response = await this.client.post('/screenshots/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  // 测试用例相关
  async getTestCases(
    projectId?: number,
    platform?: string,
    status?: string,
    taskName?: string,
    screenshotName?: string,
    page?: number,
    pageSize?: number
  ) {
    const params: any = {};
    if (projectId) params.project_id = projectId;
    if (platform) params.platform = platform;
    if (status) params.status = status;
    if (taskName) params.task_name = taskName;
    if (screenshotName) params.screenshot_name = screenshotName;
    if (typeof page === 'number') params.page = page;
    if (typeof pageSize === 'number') params.page_size = pageSize;
    const response = await this.client.get('/test-cases/', { params });
    return response.data;
  }

  async getTestCase(id: number) {
    const response = await this.client.get(`/test-cases/${id}`);
    return response.data;
  }

  async createTestCase(data: any) {
    const response = await this.client.post('/test-cases/', data);
    return response.data;
  }

  async generateTestCase(data: any) {
    const response = await this.client.post('/test-cases/generate', data);
    return response.data;
  }

  async updateTestCaseOrder(testCaseIds: number[]) {
    const response = await this.client.post('/test-cases/update-order', {
      test_case_ids: testCaseIds
    });
    return response.data;
  }

  async updateTestCase(id: number, data: any) {
    const response = await this.client.put(`/test-cases/${id}`, data);
    return response.data;
  }

  async deleteTestCase(id: number) {
    await this.client.delete(`/test-cases/${id}`);
  }

  async analyzeScreenshots(screenshotIds: number[]) {
    const response = await this.client.post('/test-cases/analyze-screenshots', {
      screenshot_ids: screenshotIds,
    });
    return response.data;
  }

  async generateTestCaseFromAnalysis(data: { project_id: number; screenshot_ids: number[]; test_scenario?: string }) {
    const response = await this.client.post('/test-cases/generate-from-analysis', data);
    return response.data;
  }

  async validateScript(scriptContent: string, platform: string) {
    const response = await this.client.post('/test-cases/validate-script', {
      script_content: scriptContent,
      platform,
    });
    return response.data;
  }

  async debugScript(data: { script_content: string; platform: string; collect_only?: boolean; timeout?: number }) {
    const response = await this.client.post('/test-cases/debug-script', data);
    return response.data;
  }

  // 测试任务相关
  async getTestTasks(projectId?: number, platform?: string, status?: string) {
    const params: any = {};
    if (projectId) params.project_id = projectId;
    if (platform) params.platform = platform;
    if (status) params.status = status;
    const response = await this.client.get('/test-tasks/', { params });
    return response.data;
  }

  async getTestTask(id: number) {
    const response = await this.client.get(`/test-tasks/${id}`);
    return response.data;
  }

  async createTestTask(data: any) {
    const response = await this.client.post('/test-tasks/', data);
    return response.data;
  }

  async updateTestTask(id: number, data: any) {
    const response = await this.client.put(`/test-tasks/${id}`, data);
    return response.data;
  }

  async startTestTask(id: number) {
    const response = await this.client.post(`/test-tasks/${id}/start`);
    return response.data;
  }

  async pauseTestTask(id: number) {
    const response = await this.client.post(`/test-tasks/${id}/pause`);
    return response.data;
  }

  async cancelTestTask(id: number) {
    const response = await this.client.post(`/test-tasks/${id}/cancel`);
    return response.data;
  }

  async retryTestTask(id: number) {
    const response = await this.client.post(`/test-tasks/${id}/retry`);
    return response.data;
  }

  async deleteTestTask(id: number) {
    await this.client.delete(`/test-tasks/${id}`);
  }

  async getTestTaskReportUrl(id: number) {
    const response = await this.client.get(`/test-tasks/${id}/report-url`);
    return response.data.url;
  }

  // 测试报告相关（新增）
  async getTaskReport(taskId: number) {
    const response = await this.client.get(`/test-reports/task/${taskId}`);
    return response.data;
  }

  async viewTaskReport(taskId: number) {
    const response = await this.client.get(`/test-reports/task/${taskId}/view`, {
      responseType: 'blob',
    });
    return response.data;
  }

  async downloadTaskReport(taskId: number) {
    const response = await this.client.get(`/test-reports/task/${taskId}/download`, {
      responseType: 'blob',
    });
    return response.data;
  }

  async resumeTestTask(id: number) {
    const response = await this.client.post(`/test-tasks/${id}/resume`);
    return response.data;
  }

  async getTaskScreenshots(id: number) {
    const response = await this.client.get(`/test-tasks/${id}/screenshots`);
    return response.data;
  }

  async checkTaskHealth(id: number) {
    const response = await this.client.post(`/test-tasks/${id}/health-check`);
    return response.data;
  }

  async recoverStuckTask(id: number, recoveryAction: 'cancel' | 'retry' = 'cancel') {
    const response = await this.client.post(`/test-tasks/${id}/recover?recovery_action=${recoveryAction}`);
    return response.data;
  }

  // 测试报告相关
  async getTestReports(taskId?: number) {
    const params = taskId ? { task_id: taskId } : {};
    const response = await this.client.get('/test-reports/', { params });
    return response.data;
  }

  async getTestReport(id: number) {
    const response = await this.client.get(`/test-reports/${id}`);
    return response.data;
  }

  async downloadTestReport(id: number) {
    const response = await this.client.get(`/test-reports/${id}/download`, {
      responseType: 'blob',
    });
    return response.data;
  }

  async deleteTestReport(id: number) {
    await this.client.delete(`/test-reports/${id}`);
  }

  // 脚本生成任务相关（使用场景化脚本生成API）
  async createScriptGenerationTask(data: { task_name: string; project_id: number; platform: string; screenshot_ids?: number[]; generation_config?: any }) {
    const response = await this.client.post('/scenario-script-generation/', {
      task_name: data.task_name,
      project_id: data.project_id,
      platform: data.platform,
      screenshot_ids: data.screenshot_ids,
      generation_config: data.generation_config || {
        vision_model: 'gpt-4-vision-preview',
        use_midscene: true,
        use_cache: true
      }
    });
    return response.data;
  }
  
  async listScenarioScriptTasks(projectId?: number, statusFilter?: string) {
    const params: any = {};
    if (projectId) params.project_id = projectId;
    if (statusFilter) params.status_filter = statusFilter;
    const response = await this.client.get('/scenario-script-generation/', { params });
    return response.data;
  }
  
  async getScenarioScriptTask(taskId: number) {
    const response = await this.client.get(`/scenario-script-generation/${taskId}`);
    return response.data;
  }
  
  async pauseScenarioScriptTask(taskId: number) {
    const response = await this.client.post(`/scenario-script-generation/${taskId}/pause`);
    return response.data;
  }
  
  async resumeScenarioScriptTask(taskId: number) {
    const response = await this.client.post(`/scenario-script-generation/${taskId}/resume`);
    return response.data;
  }

  async deleteScenarioScriptTask(taskId: number) {
    await this.client.delete(`/scenario-script-generation/${taskId}`);
  }
  
  async cancelScenarioScriptTask(taskId: number) {
    const response = await this.client.post(`/scenario-script-generation/${taskId}/cancel`);
    return response.data;
  }
  
  async restartScenarioScriptTask(taskId: number) {
    const response = await this.client.post(`/scenario-script-generation/${taskId}/restart`);
    return response.data;
  }

  async getScriptGenerationTask(id: number) {
    const response = await this.client.get(`/script-generation/${id}`);
    return response.data;
  }

  async listScriptGenerationTasks(projectId?: number, platform?: string, status?: string) {
    const params: any = {};
    if (projectId) params.project_id = projectId;
    if (platform) params.platform = platform;
    if (status) params.task_status = status;
    const response = await this.client.get('/script-generation/', { params });
    return response.data;
  }

  async analyzeScenarios(taskId: number) {
    const response = await this.client.post(`/script-generation/${taskId}/analyze-scenarios`);
    return response.data;
  }

  async pauseScriptGenerationTask(taskId: number) {
    const response = await this.client.post(`/script-generation/${taskId}/pause`);
    return response.data;
  }

  async resumeScriptGenerationTask(taskId: number) {
    const response = await this.client.post(`/script-generation/${taskId}/resume`);
    return response.data;
  }

  async retryScriptGenerationTask(taskId: number) {
    const response = await this.client.post(`/script-generation/${taskId}/retry`);
    return response.data;
  }

  async cancelScriptGenerationTask(taskId: number) {
    const response = await this.client.post(`/script-generation/${taskId}/cancel`);
    return response.data;
  }

  async deleteScriptGenerationTask(taskId: number) {
    await this.client.delete(`/script-generation/${taskId}`);
  }

  // 调试相关
  async startDebug(data: { test_case_id: number; scenario_name?: string; modified_script?: string; collect_only?: boolean; timeout?: number }) {
    const response = await this.client.post('/debug/start', data);
    return response.data;
  }

  async listDebugRecords(testCaseId?: number) {
    const params: any = {};
    if (testCaseId) params.test_case_id = testCaseId;
    const response = await this.client.get('/debug/records', { params });
    return response.data;
  }

  async getDebugRecord(recordId: number) {
    const response = await this.client.get(`/debug/records/${recordId}`);
    return response.data;
  }

  async selectScenariosForDebug(testCaseIds: number[]) {
    const response = await this.client.post('/debug/select-scenarios', {
      test_case_ids: testCaseIds,
    });
    return response.data;
  }

  // 批量调试
  async batchStartDebug(data: { test_cases: any[]; platform: string; collect_only?: boolean; timeout?: number }) {
    const response = await this.client.post('/debug/batch-start', data);
    return response.data;
  }

  // 调试任务控制
  async pauseDebugTask(recordId: number) {
    const response = await this.client.post(`/debug/records/${recordId}/pause`);
    return response.data;
  }

  async resumeDebugTask(recordId: number) {
    const response = await this.client.post(`/debug/records/${recordId}/resume`);
    return response.data;
  }

  async retryDebugTask(recordId: number) {
    const response = await this.client.post(`/debug/records/${recordId}/retry`);
    return response.data;
  }

  async cancelDebugTask(recordId: number) {
    const response = await this.client.post(`/debug/records/${recordId}/cancel`);
    return response.data;
  }

  async getDebugTaskStatus(recordId: number) {
    const response = await this.client.get(`/debug/records/${recordId}/status`);
    return response.data;
  }

  // 设备相关
  async listAvailableDevices(platform?: string) {
    const params = platform ? { platform } : {};
    const response = await this.client.get('/debug/devices', { params });
    return response.data;
  }

  // 批量操作相关
  async batchOperation(data: {
    entity_type: 'test_case' | 'test_task';
    entity_ids: number[];
    operation: 'delete' | 'execute' | 'update';
    update_data?: any;
  }) {
    const response = await this.client.post('/batch/batch', data);
    return response.data;
  }

  async getBatchOperationStatus(operationId: number) {
    const response = await this.client.get(`/batch/batch/${operationId}`);
    return response.data;
  }
}

const apiService = new ApiService();
export default apiService;

