import React, { useCallback, useEffect, useState } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import Dashboard from './pages/Dashboard';
import NewApplication from './pages/NewApplication';
import AllApplications from './pages/AllApplications';
import ResumeManager from './pages/ResumeManager';
import GmailSettings from './pages/GmailSettings';
import ProfileSettings from './pages/ProfileSettings';
import { api } from './api/client';

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [configStatus, setConfigStatus] = useState(null);

  const refreshStatus = useCallback(async () => {
    try {
      const data = await api.getConfigStatus();
      setConfigStatus(data);
    } catch {
      setConfigStatus(null);
    }
  }, []);

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus]);

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} configStatus={configStatus} />
      <div className="flex-1 flex flex-col min-w-0 lg:pl-64">
        <Header onOpenSidebar={() => setSidebarOpen(true)} configStatus={configStatus} />
        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-7xl w-full mx-auto">
          <Routes>
            <Route path="/" element={<Dashboard configStatus={configStatus} onRefreshStatus={refreshStatus} />} />
            <Route path="/new" element={<NewApplication configStatus={configStatus} onRefreshStatus={refreshStatus} />} />
            <Route path="/applications" element={<AllApplications configStatus={configStatus} />} />
            <Route path="/resumes" element={<ResumeManager onRefreshStatus={refreshStatus} />} />
            <Route path="/gmail" element={<GmailSettings onRefreshStatus={refreshStatus} />} />
            <Route path="/profile" element={<ProfileSettings />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
