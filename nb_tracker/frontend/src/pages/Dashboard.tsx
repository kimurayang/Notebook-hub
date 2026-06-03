import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import CreateTicketModal from '../components/CreateTicketModal';
import ProjectManager from '../components/ProjectManager';
import { 
  LayoutDashboard, Plus, Download, 
  Activity, ShieldCheck, Cpu, CheckCircle,
  Briefcase, Search, ChevronRight,
  Terminal, Boxes, Bot, AlertTriangle, RefreshCw
} from 'lucide-react';

interface Ticket {
  id: number;
  title: string;
  project?: { name: string };
  status: string;
  severity: string;
  phase: string;
  conversation_id?: string;
  ai_owner?: string;
  ai_action?: string;
  priority?: string;
  due_date?: string;
}

interface DashboardProps {
  onSelectTicket: (id: number) => void;
}

const Dashboard: React.FC<DashboardProps> = ({ onSelectTicket }) => {
  const { token } = useAuth();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterProject, setFilterProject] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [filterPriority, setFilterPriority] = useState('');
  const [filterUrgent, setFilterUrgent] = useState(false);

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isProjectManagerOpen, setIsProjectManagerOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  const fetchData = async () => {
    if (!token) return;
    try {
      setLoading(true);
      const [pData, tData] = await Promise.all([
        api.getProjects(token),
        api.getTickets(token)
      ]);
      setProjects(Array.isArray(pData) ? pData : []);
      setTickets(Array.isArray(tData) ? tData : []);
    } catch (err: any) {
      console.error(err.message);
    } finally {
      setLoading(false);
    }
  };

  const [isSyncing, setIsSyncing] = useState(false);

  const handleTriggerEsas = async () => {
    try {
      setIsSyncing(true);
      await api.triggerEsas(token || '');
      alert('ESAS Sync started in background using Local LLM. Please check back later.');
    } catch (err: any) {
      alert('Failed to trigger ESAS Sync: ' + err.message);
    } finally {
      setIsSyncing(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [token]);

  const handleExport = async () => {
    if (!token) return;
    try {
      const blob = await api.exportTickets(token);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a'); a.href = url; a.download = `NB_PT_REPORT.xlsx`; a.click();
    } catch (err: any) { alert(err.message); }
  };

  const filteredTickets = tickets.filter(t => {
    const matchesProject = !filterProject || t.project?.name === filterProject;
    const matchesStatus  = !filterStatus  || t.status === filterStatus;
    const matchesPriority = !filterPriority || (t.severity ? t.severity.toLowerCase() === filterPriority.toLowerCase() : false);

    const matchesSearch  = !searchQuery   || t.title.toLowerCase().includes(searchQuery.toLowerCase()) || String(t.id).includes(searchQuery);
    const matchesUrgent = filterUrgent
      ? (
        t.severity === 'Urgent' &&
        t.due_date &&
        (new Date(t.due_date) <= new Date(Date.now() + 3 * 24 * 60 * 60 * 1000)) &&
        t.ai_owner && t.ai_owner.includes('@Ashton Yang')
      )
      : true;
    return matchesProject && matchesStatus && matchesPriority && matchesSearch && matchesUrgent;
  });

  const pendingReviewCount = tickets.filter(t => t.status === 'Pending Review').length;

  const stats = [
    { label: 'Active Tickets', val: tickets.length, icon: Activity, color: 'text-blue-500' },
    { label: 'Pending Review', val: pendingReviewCount, icon: Bot, color: 'text-violet-400' },
    { label: 'Analyzing', val: tickets.filter(t => t.status === 'Analyzing').length, icon: Cpu, color: 'text-amber-500' },
    { label: 'Resolved', val: tickets.filter(t => t.status === 'Closed').length, icon: CheckCircle, color: 'text-emerald-500' },
  ];

  const getStatusStyle = (status: string) => {
    const map: Record<string, string> = {
      'Pending Review':    'border-violet-900/50 text-violet-400 bg-violet-950/20',
      'Open':              'border-red-900/50 text-red-500 bg-red-950/20',
      'Analyzing':         'border-amber-900/50 text-amber-500 bg-amber-950/20',
      'Pending Injection': 'border-blue-900/50 text-blue-400 bg-blue-950/20',
      'Verifying':         'border-purple-900/50 text-purple-400 bg-purple-950/20',
      'Closed':            'border-emerald-900/50 text-emerald-500 bg-emerald-950/20',
    };
    return map[status] || 'border-slate-900/50 text-slate-400 bg-slate-950/20';
  };

  const STATUS_OPTIONS = ['Pending Review', 'Open', 'Analyzing', 'Pending Injection', 'Verifying', 'Closed'];
  const PRIORITY_OPTIONS = ['Urgent', 'High', 'Medium', 'Low'];

  return (
    <div className="flex flex-col h-screen w-screen bg-proart-bg text-proart-text overflow-hidden">
      
      {/* Main Content */}
      <main className="flex-1 flex flex-col overflow-hidden relative">
        {/* Header */}
        <header className="h-16 border-b border-proart-border bg-proart-bg/80 backdrop-blur-md px-8 flex items-center justify-between z-20 shrink-0">
          <div className="flex items-center space-x-4">
            {/* Logo */}
            <div className="flex items-center space-x-3 mr-6">
              <div className="w-8 h-8 border border-proart-gold flex items-center justify-center">
                <span className="text-[10px] font-black text-proart-gold">PA</span>
              </div>
              <div className="flex flex-col">
                <span className="text-xs font-bold tracking-widest text-white uppercase leading-none">ProArt Hub</span>
                <span className="text-[8px] font-medium text-proart-muted uppercase tracking-[0.2em] mt-1">Engineering</span>
              </div>
            </div>
            
            <div className="h-6 w-[1px] bg-proart-border mr-2" />
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-proart-muted" />
              <input 
                type="text" 
                id="input-search-tickets"
                placeholder="Search resources..."
                className="bg-proart-card border border-proart-border pl-10 pr-4 py-1.5 text-xs text-white focus:outline-none focus:border-proart-gold w-64 transition-all"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <div className="h-4 w-[1px] bg-proart-border" />
            {/* Project filter */}
            <select 
              id="select-filter-project"
              className="bg-proart-card border border-proart-border text-[10px] font-bold text-white uppercase tracking-widest focus:outline-none cursor-pointer hover:border-proart-gold px-2 py-1.5 transition-all"
              value={filterProject}
              onChange={(e) => setFilterProject(e.target.value)}
            >
              <option value="" className="bg-[#141414] text-white">All Projects Matrix</option>
              {projects.map(p => (
                <option key={p.id} value={p.name} className="bg-[#141414] text-white">
                  {p.name}
                </option>
              ))}
            </select>
            {/* Status filter */}
            <select
              id="select-filter-status"
              className="bg-proart-card border border-proart-border text-[10px] font-bold text-white uppercase tracking-widest focus:outline-none cursor-pointer hover:border-proart-gold px-2 py-1.5 transition-all"
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
            >
              <option value="" className="bg-[#141414] text-white">All Status</option>
              {STATUS_OPTIONS.map(s => (
                <option key={s} value={s} className="bg-[#141414] text-white">{s}</option>
              ))}
            </select>
            {/* Priority filter */}
            <select
              id="select-filter-priority"
              className="bg-proart-card border border-proart-border text-[10px] font-bold text-white uppercase tracking-widest focus:outline-none cursor-pointer hover:border-proart-gold px-2 py-1.5 transition-all"
              value={filterPriority}
              onChange={(e) => setFilterPriority(e.target.value)}
            >
              <option value="" className="bg-[#141414] text-white">All Priority</option>
              {PRIORITY_OPTIONS.map(s => (
                <option key={s} value={s} className="bg-[#141414] text-white">{s}</option>
              ))}
            </select>
          </div>

          <div className="flex items-center space-x-4">
            {/* Nav Buttons Moved from Sidebar */}
            <div className="flex items-center space-x-2 mr-4">
              {pendingReviewCount > 0 && (
                <button
                  onClick={() => setFilterStatus(filterStatus === 'Pending Review' ? '' : 'Pending Review')}
                  className={`flex items-center space-x-2 px-3 py-1.5 rounded-sm transition-all text-[10px] font-bold uppercase tracking-widest ${
                    filterStatus === 'Pending Review'
                      ? 'bg-violet-500/20 text-violet-400 border border-violet-500/30'
                      : 'text-violet-400 border border-violet-500/20 hover:bg-violet-500/10'
                  }`}
                  title="AI Pending Review"
                >
                  <Bot className="w-3.5 h-3.5" />
                  <span>Review ({pendingReviewCount})</span>
                </button>
              )}
            {/* Daily Urgent Button */}
            <button
              onClick={() => setFilterUrgent(!filterUrgent)}
              className={`flex items-center space-x-2 px-3 py-1.5 rounded-sm transition-all text-[10px] font-bold uppercase tracking-widest ${
                filterUrgent ? 'bg-red-500/20 text-red-400 border border-red-500/30' : 'text-red-400 border border-red-500/20 hover:bg-red-500/10'
              }`}
              title="Daily Urgent"
            >
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>Urgent</span>
            </button>
              <button 
                className="flex items-center space-x-2 px-3 py-1.5 text-[10px] font-bold uppercase tracking-widest text-proart-muted hover:text-white border border-transparent hover:border-white/10 rounded-sm transition-all"
                title="System Logs"
              >
                <Terminal className="w-3.5 h-3.5" />
                <span>Logs</span>
              </button>
            </div>
            
            <div className="h-6 w-[1px] bg-proart-border" />
            <button onClick={handleExport} className="p-2 text-proart-muted hover:text-white transition-colors" title="Export Excel">
              <Download className="w-4 h-4" />
            </button>
            <div className="h-6 w-[1px] bg-proart-border" />
            <div className="flex items-center space-x-3">
              <div className="text-right">
                <p className="text-[10px] font-bold text-white leading-none">Admin User</p>
                <p className="text-[8px] font-medium text-proart-gold mt-1 uppercase tracking-tighter">System SE</p>
              </div>
              <div className="w-8 h-8 bg-proart-gold text-black flex items-center justify-center font-black text-[10px]">AD</div>
            </div>
          </div>
        </header>

        {/* Scrollable View */}
        <div className="flex-1 overflow-y-auto p-8 space-y-8">
          
          {/* Welcome Area */}
          <div className="flex justify-between items-end">
            <div>
              <h2 className="text-2xl font-light text-white tracking-tight uppercase">Engineering Control Hub</h2>
              <p className="text-xs text-proart-muted mt-1 uppercase tracking-[0.2em]">Precision Notebook Quality Management System</p>
            </div>
            <div className="flex items-center space-x-3">
              <button 
                id="btn-sync-esas"
                onClick={handleTriggerEsas}
                disabled={isSyncing}
                className={`border border-violet-500/40 text-violet-400 px-5 py-2.5 text-xs font-black uppercase tracking-widest flex items-center transition-all ${
                  isSyncing ? 'opacity-50 cursor-not-allowed' : 'hover:bg-violet-500 hover:text-white'
                }`}
              >
                <RefreshCw className={`w-4 h-4 mr-2 ${isSyncing ? 'animate-spin' : ''}`} />
                {isSyncing ? 'Syncing...' : 'Sync ESAS (Local LLM)'}
              </button>
              <button 
                id="btn-manage-projects"
                onClick={() => setIsProjectManagerOpen(true)}
                className="border border-proart-gold/40 text-proart-gold px-5 py-2.5 text-xs font-black uppercase tracking-widest flex items-center hover:bg-proart-gold hover:text-black transition-all"
              >
                <Briefcase className="w-4 h-4 mr-2" />
                Manage Projects
              </button>
              <button 
                id="btn-new-ticket"
                onClick={() => setIsModalOpen(true)}
                className="bg-proart-gold text-black px-6 py-2.5 text-xs font-black uppercase tracking-widest flex items-center hover:bg-white transition-all gold-glow"
              >
                <Plus className="w-4 h-4 mr-2" />
                Initialise New Ticket
              </button>
            </div>
          </div>

          {/* Table Area */}
          <div className="glass-panel overflow-hidden">
            <div className="px-6 py-4 border-b border-proart-border flex justify-between items-center bg-white/[0.02]">
              <div className="flex items-center space-x-2">
                <Boxes className="w-4 h-4 text-proart-gold" />
                <h3 className="text-xs font-bold text-white uppercase tracking-widest">Active Tracking Matrix</h3>
                {filterStatus && (
                  <span className="bg-violet-500/15 border border-violet-500/30 text-violet-400 text-[9px] font-bold px-2 py-0.5 rounded-sm">
                    {filterStatus}
                  </span>
                )}
              </div>
              <span className="text-[9px] font-mono text-proart-muted uppercase tracking-tighter">Records: {filteredTickets.length}</span>
            </div>

            <div className="w-full">
              <div className="grid grid-cols-12 px-6 py-3 border-b border-proart-border text-[9px] font-bold text-proart-muted uppercase tracking-widest bg-black/20">
                <div className="col-span-1">Ref</div>
                <div className="col-span-3">MessageSubject</div>
                <div className="col-span-1">Project</div>
                <div className="col-span-1">Owner</div>
                <div className="col-span-1 text-center">Status</div>
                <div className="col-span-1 text-center">Priority</div>
                <div className="col-span-4">Action</div>
              </div>

              <div className="divide-y divide-proart-border">
                {loading ? (
                  <div className="py-20 text-center animate-pulse text-[10px] uppercase tracking-[0.5em] text-proart-muted">Syncing_Data_Stream...</div>
                ) : filteredTickets.length === 0 ? (
                  <div className="py-20 text-center text-[10px] uppercase tracking-[0.5em] text-proart-muted opacity-40">No_Active_Nodes_Found</div>
                ) : (
                  filteredTickets.map(t => (
                    <div 
                      key={t.id} 
                      id={`ticket-row-${t.id}`}
                      onClick={() => onSelectTicket(t.id)}
                      className="grid grid-cols-12 px-6 py-4 items-center hover:bg-white/[0.03] cursor-pointer transition-all group"
                    >
                      <div className="col-span-1 font-mono text-[10px] text-proart-muted group-hover:text-proart-gold transition-colors">
                        #{String(t.id).padStart(4, '0')}
                      </div>
                      <div className="col-span-3 flex items-center space-x-2 pr-2">
                        {/* AI 匯入圖示 */}
                        {t.conversation_id && (
                          <span title="AI Imported" className="flex items-center">
                            <Bot className="w-3.5 h-3.5 text-violet-400 shrink-0" />
                          </span>
                        )}
                        <span className="text-sm font-medium text-white group-hover:translate-x-1 transition-transform truncate" title={t.title}>
                          {t.title}
                        </span>
                      </div>
                      <div className="col-span-1 text-[10px] font-bold text-proart-muted uppercase tracking-wider truncate">
                        {t.project?.name || 'Unassigned'}
                      </div>
                      <div className="col-span-1 text-[10px] font-bold text-proart-gold uppercase tracking-wider truncate" title={t.ai_owner || 'Unassigned'}>
                        {t.ai_owner || 'Unassigned'}
                      </div>
                      <div className="col-span-1 flex justify-center">
                        <span className={`px-2 py-0.5 text-[8px] font-black rounded-full border uppercase tracking-wider ${getStatusStyle(t.status)}`}>
                          {t.status}
                        </span>
                      </div>
                      <div className="col-span-1 text-center">
                        <span className={`text-[10px] font-black uppercase tracking-widest ${
                          t.severity === 'High' ? 'text-red-500' :
                          t.severity === 'Medium' ? 'text-amber-500' : 'text-proart-muted'
                        }`}>
                          {t.severity}
                        </span>
                      </div>
                      <div className="col-span-4 text-[10px] text-slate-300 truncate" title={t.ai_action || 'N/A'}>
                        {t.ai_action || 'N/A'}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      </main>

      <CreateTicketModal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} onSuccess={fetchData} />
      <ProjectManager isOpen={isProjectManagerOpen} onClose={() => setIsProjectManagerOpen(false)} onProjectsChange={fetchData} />
    </div>
  );
};

export default Dashboard;

