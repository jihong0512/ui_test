import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { ConfigProvider } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import Layout from './components/Layout';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Projects from './pages/Projects';
import Screenshots from './pages/Screenshots';
import TestCases from './pages/TestCases';
import TestTasks from './pages/TestTasks';
import './App.css';
import './styles/uitest-styles.css';

const App: React.FC = () => {
  return (
    <ConfigProvider locale={zhCN}>
      <Router>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<Layout />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="projects" element={<Projects />} />
            <Route path="screenshots" element={<Screenshots />} />
            <Route path="test-cases" element={<TestCases />} />
            <Route path="test-tasks" element={<TestTasks />} />
          </Route>
        </Routes>
      </Router>
    </ConfigProvider>
  );
};

export default App;

