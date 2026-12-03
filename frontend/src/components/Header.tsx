import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  MessageSquare,
  Wrench,
  Image as ImageIcon,
  Eye,
  Code2,
  Workflow,
  Activity,
  Settings as SettingsIcon,
  ChevronDown,
  Plus,
  HardDrive,
  Shield,
  Bot,
  Brain,
  Download,
  Monitor,
  Sun,
  Moon
} from 'lucide-react';
import { ModelDetails } from '../types';

export type NavItem =
  | 'power'
  | 'chat'
  | 'memory'
  | 'coding'
  | 'vision'
  | 'tools'
  | 'automation'
  | 'diagnostics'
  | 'settings';

interface HeaderProps {
  activeTab: NavItem;
  setActiveTab: (tab: NavItem) => void;
  selectedModel: string;
  setSelectedModel: (model: string) => void;
  models: ModelDetails[];
  ollamaOnline: boolean;
  comfyOnline: boolean;
  workspacePath: string;
  theme?: 'dark' | 'light';
  setTheme?: (theme: 'dark' | 'light') => void;
  onOpenModelManager?: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  activeTab,
  setActiveTab,
  selectedModel,
  setSelectedModel,
  models,
  ollamaOnline,
  comfyOnline,
  workspacePath,
  theme = 'dark',
  setTheme,
  onOpenModelManager
}) => {
  const navItems: Array<{ id: NavItem; label: string; icon: React.ReactNode; isFlagship?: boolean; badge?: string }> = [
    { id: 'power', label: 'All-in-One Studio', icon: <Sparkles size={15} />, isFlagship: true, badge: 'PRO' },
    { id: 'chat', label: 'Chat Only', icon: <MessageSquare size={15} /> },
    { id: 'memory', label: 'Memory Hub', icon: <Brain size={15} />, badge: 'AI TOOLS' },
    { id: 'coding', label: 'Coding Agent', icon: <Code2 size={15} /> },
    { id: 'vision', label: 'Vision Multimodal', icon: <Eye size={15} /> },
    { id: 'tools', label: 'AI Tools', icon: <Wrench size={15} /> },
    { id: 'automation', label: 'Automation', icon: <Workflow size={15} /> },
    { id: 'diagnostics', label: 'Diagnostics', icon: <Activity size={15} /> },
    { id: 'settings', label: 'Settings', icon: <SettingsIcon size={15} /> }
  ];

  const folderName = workspacePath ? workspacePath.split('\\').pop() : 'workspace';

  // PWA Install State & Native Desktop Detection
  const [isStandalone, setIsStandalone] = useState(false);
  const [deferredPrompt, setDeferredPrompt] = useState<any>(null);

  useEffect(() => {
    const checkStandalone =
      window.matchMedia('(display-mode: standalone)').matches ||
      (window.navigator as any).standalone === true;
    setIsStandalone(checkStandalone);

    const handleBeforeInstallPrompt = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e);
    };

    window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
    window.addEventListener('appinstalled', () => {
      setIsStandalone(true);
      setDeferredPrompt(null);
    });

    return () => {
      window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
    };
  }, []);

  const handleInstallApp = async () => {
    if (deferredPrompt) {
      deferredPrompt.prompt();
      const { outcome } = await deferredPrompt.userChoice;
      if (outcome === 'accepted') {
        setDeferredPrompt(null);
      }
    } else {
      alert('To install LenAI – Your Intelligence. Your Way as an app:\n\n1. Look for the Install icon (⊞ or ⬇) in your browser address bar (top-right).\n2. Or open your browser menu (⋮) and click "Install LenAI – Your Intelligence. Your Way".');
    }
  };

  return (
    <header className="bg-white/95 backdrop-blur-md border-b border-slate-200/80 select-none shrink-0 shadow-2xs z-30 sticky top-0">
      <div className="px-4 py-2.5 flex items-center justify-between gap-3">
        {/* Left: Brand Identity */}
        <div className="flex items-center gap-3 shrink-0">
          <img
            src="/icons/logo-sm.png"
            alt="LenAI Logo"
            className="w-8.5 h-8.5 rounded-full object-cover shadow-sm ring-1 ring-red-500/40"
          />
          <div>
            <div className="flex items-center gap-1.5">
              <span className="font-extrabold text-sm text-slate-900 tracking-tight">LenAI</span>
              <span className="badge badge-success text-[10px] py-0.5 px-1.5 font-bold">
                Local-First
              </span>
            </div>
            <p className="text-[11px] text-slate-500 font-medium hidden sm:block">Private Workstation</p>
          </div>
        </div>

        {/* Center: Module Navigation Tabs */}
        <nav className="flex items-center gap-1 overflow-x-auto py-1 scrollbar-none max-w-[62vw]">
          {navItems.map(item => {
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium transition cursor-pointer whitespace-nowrap ${
                  isActive
                    ? 'bg-indigo-50/90 text-indigo-700 font-bold border border-indigo-200/90 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100/80 border border-transparent'
                }`}
              >
                <span className={isActive ? 'text-indigo-600' : 'text-slate-400'}>{item.icon}</span>
                <span>{item.label}</span>
                {item.badge && (
                  <span className={`text-[9px] font-bold px-1.5 py-0.2 rounded-md ${
                    isActive ? 'bg-indigo-200/60 text-indigo-800' : 'bg-slate-200/60 text-slate-600'
                  }`}>
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Right: Model Selector & Live Status Pills */}
        <div className="flex items-center gap-2 shrink-0">
          {/* Active Model Selector */}
          <div className="flex items-center gap-1.5 bg-slate-50/90 border border-slate-200/90 rounded-xl p-1 pr-1.5 shadow-2xs">
            <div className="pl-1.5 text-indigo-500">
              <Bot size={15} />
            </div>
            <div className="relative">
              <select
                value={selectedModel}
                onChange={e => setSelectedModel(e.target.value)}
                disabled={!ollamaOnline || models.length === 0}
                className="bg-transparent text-xs font-bold text-slate-800 pr-5 pl-1 py-0.5 outline-none cursor-pointer appearance-none max-w-[130px] truncate"
              >
                {models.length === 0 && <option value="">No models installed</option>}
                {models.map(m => (
                  <option key={m.name} value={m.name}>
                    {m.name} {m.is_preferred ? '★' : ''}
                  </option>
                ))}
              </select>
              <ChevronDown size={12} className="absolute right-0 top-1 text-slate-400 pointer-events-none" />
            </div>

            {onOpenModelManager && (
              <button
                onClick={onOpenModelManager}
                className="text-xs text-indigo-600 hover:text-indigo-800 font-bold px-1.5 py-0.5 rounded-lg hover:bg-indigo-50 transition flex items-center gap-0.5"
                title="Install or manage models"
              >
                <Plus size={12} />
                <span>Model</span>
              </button>
            )}
          </div>

          {/* Status Badges */}
          <div className="hidden lg:flex items-center gap-1.5 border-l border-slate-200/90 pl-2">
            {/* Ollama Status */}
            <div
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-2xs font-bold border shadow-2xs ${
                ollamaOnline
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200/80'
                  : 'bg-red-50 text-red-600 border-red-200/80'
              }`}
              title={ollamaOnline ? 'Ollama running on 127.0.0.1:11434' : 'Ollama is offline'}
            >
              <span className={`status-dot ${ollamaOnline ? 'status-dot-active' : 'status-dot-inactive'}`} />
              <span>Ollama</span>
            </div>

            {/* ComfyUI Status */}
            <div
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-2xs font-bold border shadow-2xs ${
                comfyOnline
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200/80'
                  : 'bg-amber-50 text-amber-700 border-amber-200/80'
              }`}
              title={comfyOnline ? 'ComfyUI active on 127.0.0.1:8188' : 'ComfyUI idle (auto-starts in Image Lab)'}
            >
              <span className={`status-dot ${comfyOnline ? 'status-dot-active' : 'status-dot-warning'}`} />
              <span>ComfyUI</span>
            </div>

            {/* Workspace Directory Pill */}
            <div
              className="hidden xl:flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-2xs font-mono font-medium text-slate-600 bg-slate-50 border border-slate-200/80"
              title={`Authorized Workspace: ${workspacePath}`}
            >
              <HardDrive size={12} className="text-slate-400" />
              <span>{folderName}</span>
            </div>

            {/* Theme Mode Switcher (Dark / Light) */}
            {setTheme && (
              <button
                onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
                className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-2xs font-bold bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-200/90 shadow-2xs transition cursor-pointer"
                title={`Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Mode`}
              >
                {theme === 'dark' ? <Sun size={12} className="text-amber-500" /> : <Moon size={12} className="text-indigo-500" />}
                <span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
              </button>
            )}

            {/* Install Desktop App (PWA) Button */}
            {!isStandalone ? (
              <button
                onClick={handleInstallApp}
                className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-2xs font-bold bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200/90 shadow-2xs transition"
                title="Install LenAI – Your Intelligence. Your Way as a Native Web App"
              >
                <Download size={12} />
                <span>Install App</span>
              </button>
            ) : (
              <div
                className="hidden md:flex items-center gap-1 px-2 py-1 rounded-lg text-2xs font-bold bg-slate-100 text-slate-600 border border-slate-200"
                title="Running in Standalone Desktop App mode"
              >
                <Monitor size={11} className="text-slate-400" />
                <span>Desktop</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
