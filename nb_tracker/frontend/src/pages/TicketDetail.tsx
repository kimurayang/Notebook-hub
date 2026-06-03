import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { 
  ChevronLeft, Save, Cpu, Clock, 
  ShieldAlert, CheckCircle, Settings,
  Calendar, Layers, FileText, Info, Bot, ThumbsUp
} from 'lucide-react';

interface SubTask {
  id: number;
  department: string;
  root_cause: string;
  solution: string;
  inject_version: string;
  inject_date: string;
  status: string;
  assignee_id: string;
}

interface Comment {
  id: number;
  ticket_id: number;
  author_name: string | null;
  content: string;
  created_at: string;
}

interface Ticket {
  id: number;
  title: string;
  description: string;
  project_id: number;
  project?: { name: string };
  status: string;
  severity: string;
  phase: string;
  conversation_id?: string;
  sub_tasks: SubTask[];
  comments: Comment[];
  created_at: string;
}

interface TicketDetailProps {
  ticketId: number;
  onBack: () => void;
}

const SECTIONS = ['Issue', 'Background', 'Current Status', 'Impact', 'Next Step'];

const parseDescription = (desc: string) => {
  const result: Record<string, string> = {};
  let currentSection = 'Other';
  result[currentSection] = '';

  const lines = desc.split('\n');
  for (const line of lines) {
    let foundSection = false;
    for (const sec of SECTIONS) {
      if (line.trim() === `**【${sec}】**`) {
        currentSection = sec;
        result[currentSection] = '';
        foundSection = true;
        break;
      }
    }
    if (!foundSection) {
      result[currentSection] += line + '\n';
    }
  }
  
  Object.keys(result).forEach(k => {
    result[k] = result[k].trim();
  });
  
  return result;
};

const buildDescription = (parsed: Record<string, string>) => {
  let output = '';
  if (parsed['Other']) {
    output += parsed['Other'] + '\n\n';
  }
  for (const sec of SECTIONS) {
    if (parsed[sec] !== undefined && parsed[sec] !== '') {
      output += `**【${sec}】**\n${parsed[sec]}\n\n`;
    }
  }
  return output.trim();
};

const TicketDetail: React.FC<TicketDetailProps> = ({ ticketId, onBack }) => {
  const { token } = useAuth();
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [loading, setLoading] = useState(true);
  const [editingSubTaskId, setEditingSubTaskId] = useState<number | null>(null);
  const [editForm, setEditForm] = useState<Partial<SubTask>>({});
  const [approvingId, setApprovingId] = useState<number | null>(null);
  const [isEditingDesc, setIsEditingDesc] = useState(false);
  const [descSections, setDescSections] = useState<Record<string, string>>({});
  const [isEditingMeta, setIsEditingMeta] = useState(false);
  const [metaForm, setMetaForm] = useState({ status: '', severity: '', due_date: '' });

  const handleEditMeta = () => {
    setMetaForm({
      status: ticket?.status || 'Open',
      severity: ticket?.severity || 'Medium',
      due_date: ticket?.due_date || ''
    });
    setIsEditingMeta(true);
  };

  const handleSaveMeta = async () => {
    if (!token || !ticket) return;
    try {
      await api.updateTicket(ticket.id, metaForm, token);
      setIsEditingMeta(false);
      fetchTicket();
    } catch (e: any) {
      alert(e.message || 'Failed to update ticket attributes');
    }
  };

  const fetchTicket = async () => {
    if (!token) return;
    setLoading(true);
    try {
      const data = await api.getTicket(ticketId, token);
      setTicket(data);
    } catch (error) {
      console.error('Failed to fetch ticket detail:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTicket();
  }, [ticketId, token]);

  const handleEditSubTask = (subTask: SubTask) => {
    setEditingSubTaskId(subTask.id);
    setEditForm(subTask);
  };

  const handleSaveSubTask = async (id: number) => {
    if (!token) return;
    try {
      await api.updateSubTask(id, editForm, token);
      setEditingSubTaskId(null);
      fetchTicket();
    } catch (error) {
      alert('Failed to update sub-task');
    }
  };

  const handleStatusChange = async (newStatus: string) => {
    if (!token || !ticket) return;
    try {
      await api.updateTicket(ticket.id, { status: newStatus }, token);
      fetchTicket();
    } catch (error: any) {
      alert(error.message || 'Failed to update status');
    }
  };

  // 一鍵 Approve：將 Pending Review → Open
  const handleApprove = async () => {
    if (!token || !ticket) return;
    setApprovingId(ticket.id);
    try {
      let finalDescription = ticket.description || '';
      
      if (ticket.comments && ticket.comments.length > 0) {
        const commentsText = ticket.comments.map(c => 
          `\n\n--- [AI Update: ${new Date(c.created_at).toLocaleString()}] ---\n${c.content}`
        ).join('');
        finalDescription += commentsText;
      }

      await api.updateTicket(ticket.id, { 
        status: 'Open',
        description: finalDescription
      }, token);

      if (ticket.comments && ticket.comments.length > 0) {
        await api.deleteTicketComments(ticket.id, token);
      }

      fetchTicket();
    } catch (error: any) {
      alert(error.message || 'Failed to approve ticket');
    } finally {
      setApprovingId(null);
    }
  };

  const handleSaveDesc = async () => {
    if (!token || !ticket) return;
    try {
      const newDesc = buildDescription(descSections);
      await api.updateTicket(ticket.id, { description: newDesc }, token);
      setIsEditingDesc(false);
      fetchTicket();
    } catch (error: any) {
      alert(error.message || 'Failed to update description');
    }
  };

  const getStatusBadge = (status: string) => {
    const base = "px-4 py-1 text-[10px] font-bold rounded-sm border uppercase tracking-wider transition-all cursor-pointer hover:brightness-125";
    const styles: Record<string, string> = {
      'Pending Review': 'bg-violet-500/15 text-violet-400 border-violet-500/30',
      'Open': 'bg-red-500/10 text-red-500 border-red-500/20',
      'Analyzing': 'bg-amber-500/10 text-amber-500 border-amber-500/20',
      'Pending Injection': 'bg-blue-500/10 text-blue-500 border-blue-500/20',
      'Verifying': 'bg-purple-500/10 text-purple-500 border-purple-500/20',
      'Closed': 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20',
    };
    return `${base} ${styles[status] || 'bg-slate-500/10 text-slate-500 border-slate-500/20'}`;
  };

  const isAiComment = (comment: Comment) =>
    comment.author_name?.includes('AI') || comment.author_name?.includes('ESAS');

  const renderContent = (content: string, headerColor: string = 'text-proart-gold') => {
    return content.split('\n').map((line, i) => {
      if (line.startsWith('**') && line.endsWith('**')) {
        return <p key={i} className={`text-[10px] font-black ${headerColor} uppercase tracking-widest mt-3 mb-1`}>{line.replace(/\*\*/g, '')}</p>;
      }
      if (line.startsWith('**')) {
        const parts = line.split('**');
        return <p key={i} className="text-xs text-proart-text/80">{parts.map((p, j) => j % 2 === 1 ? <strong key={j} className="text-white">{p}</strong> : p)}</p>;
      }
      return line ? <p key={i} className="text-xs text-proart-text/70 leading-relaxed">{line}</p> : <div key={i} className="h-1" />;
    });
  };

  if (loading) return (
    <div className="min-h-screen bg-proart-bg flex items-center justify-center">
      <div className="flex flex-col items-center">
        <div className="w-12 h-12 border-2 border-proart-gold/30 border-t-proart-gold rounded-full animate-spin mb-4" />
        <span className="text-xs font-bold text-proart-gold tracking-widest uppercase">Fetching_Specs...</span>
      </div>
    </div>
  );
  
  if (!ticket) return <div className="p-12 text-center text-red-500 font-bold uppercase">Critical_Fault: Session_Sync_Error</div>;

  const nextStatusesMap: Record<string, string[]> = {
    'Pending Review': ['Open', 'Closed'],
    'Open': ['Analyzing', 'Closed'],
    'Analyzing': ['Pending Injection', 'Open'],
    'Pending Injection': ['Verifying'],
    'Verifying': ['Closed', 'Analyzing'],
    'Closed': ['Open']
  };
  const nextStatuses = nextStatusesMap[ticket.status] || [];

  const isPendingReview = ticket.status === 'Pending Review';

  return (
    <div className="h-screen w-screen bg-proart-bg flex flex-col overflow-hidden">
      
      {/* Header */}
      <header className="h-16 border-b border-proart-border bg-proart-bg/80 backdrop-blur-md px-8 flex items-center justify-between z-50">
        <div className="flex items-center space-x-6">
          <button onClick={onBack} className="flex items-center space-x-2 text-proart-muted hover:text-white transition-colors group">
            <ChevronLeft className="w-4 h-4 group-hover:-translate-x-1 transition-transform" />
            <span className="text-xs font-bold uppercase tracking-widest">Back</span>
          </button>
          <div className="h-6 w-[1px] bg-proart-border" />
          <div className="flex items-center space-x-3">
            <span className="text-[10px] font-bold text-proart-gold uppercase tracking-tighter">Issue_Ref</span>
            <h1 className="text-lg font-light text-white uppercase tracking-tight">#{String(ticket.id).padStart(4, '0')}</h1>
            {/* AI 匯入標記 */}
            {ticket.conversation_id && (
              <span className="flex items-center space-x-1 bg-violet-500/15 border border-violet-500/30 px-2 py-0.5 rounded-sm">
                <Bot className="w-3 h-3 text-violet-400" />
                <span className="text-[9px] font-bold text-violet-400 uppercase tracking-widest">AI Import</span>
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center space-x-4">
          {/* 一鍵 Approve 按鈕（僅在 Pending Review 狀態顯示）*/}
          {isPendingReview && (
            <button
              id="btn-approve-ticket"
              onClick={handleApprove}
              disabled={approvingId === ticket.id}
              className="flex items-center space-x-2 bg-emerald-500 hover:bg-emerald-400 text-black font-black text-[10px] uppercase tracking-widest px-5 py-2 transition-colors disabled:opacity-50"
            >
              <ThumbsUp className="w-3.5 h-3.5" />
              <span>{approvingId === ticket.id ? 'Approving...' : 'Approve & Activate'}</span>
            </button>
          )}

          <div className="relative group/status">
            <div className={getStatusBadge(ticket.status)}>{ticket.status}</div>
            <div className="absolute top-full right-0 mt-2 w-48 glass-panel opacity-0 invisible group-hover/status:opacity-100 group-hover/status:visible transition-all z-[100] py-2">
              <p className="px-4 py-2 text-[8px] font-bold text-proart-muted uppercase tracking-widest border-b border-proart-border mb-1">Transition_To</p>
              {nextStatuses.map((s: string) => (
                <button 
                  key={s}
                  onClick={() => handleStatusChange(s)}
                  className="w-full text-left px-4 py-2 text-xs font-bold text-white hover:bg-proart-gold hover:text-black transition-colors uppercase tracking-widest"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
          <div className="h-6 w-[1px] bg-proart-border" />
          <div className="flex items-center space-x-3">
            <div className="text-right">
              <p className="text-[10px] font-bold text-white uppercase">System Admin</p>
              <p className="text-[8px] font-medium text-proart-muted uppercase tracking-widest mt-0.5">Control Mode</p>
            </div>
            <div className="w-8 h-8 bg-proart-border flex items-center justify-center text-proart-gold font-black text-[10px] border border-proart-gold/20">PA</div>
          </div>
        </div>
      </header>

      {/* Main View Area */}
      <main className="flex-1 overflow-y-auto p-10">
        <div className="max-w-6xl mx-auto grid grid-cols-12 gap-10">
          
          {/* Left Column - Core Info */}
          <div className="col-span-8 space-y-8">
            <section className="glass-panel p-10 relative overflow-hidden">
              <div className="absolute top-0 right-0 p-8 opacity-5">
                <ShieldAlert className="w-32 h-32 text-white" />
              </div>
              
              <div className="flex items-center space-x-2 text-proart-gold mb-6">
                <Layers className="w-4 h-4" />
                <span className="text-[10px] font-bold uppercase tracking-[0.4em]">{ticket.project?.name || 'GENERIC'} PIPELINE</span>
              </div>
              
              <h2 className="text-3xl font-light text-white mb-6 uppercase tracking-tight">{ticket.title}</h2>
              
              <div className="relative group/desc">
                {isEditingDesc ? (
                  <div className="mb-10 bg-black/30 border-l-4 border-blue-500/70 p-6 relative">
                    <div className="flex items-center space-x-2 mb-6">
                      <Settings className="w-3.5 h-3.5 text-blue-400" />
                      <span className="text-[10px] font-bold uppercase tracking-widest text-blue-400">
                        Structured Spec Editor
                      </span>
                    </div>
                    <div className="space-y-6">
                      {descSections['Other'] !== undefined && descSections['Other'].trim() !== '' && (
                        <div className="space-y-2">
                          <label className="text-[10px] font-bold text-proart-gold uppercase tracking-widest">Other / Uncategorized</label>
                          <textarea 
                            className="w-full bg-black/60 border border-proart-border p-3 text-xs text-white focus:border-blue-500/50 outline-none" 
                            rows={3}
                            value={descSections['Other'] || ''} 
                            onChange={e => setDescSections({...descSections, 'Other': e.target.value})} 
                          />
                        </div>
                      )}
                      {SECTIONS.map(sec => (
                        <div key={sec} className="space-y-2">
                          <label className="text-[10px] font-bold text-blue-400 uppercase tracking-widest">{sec}</label>
                          <textarea 
                            className="w-full bg-black/60 border border-proart-border p-3 text-xs text-white focus:border-blue-500/50 outline-none" 
                            rows={4}
                            value={descSections[sec] || ''} 
                            onChange={e => setDescSections({...descSections, [sec]: e.target.value})} 
                            placeholder={`Enter ${sec} details...`}
                          />
                        </div>
                      ))}
                    </div>
                    <div className="flex space-x-4 mt-6 justify-end pt-6 border-t border-proart-border">
                      <button onClick={() => setIsEditingDesc(false)} className="text-[10px] font-bold text-proart-muted hover:text-white uppercase tracking-widest">Abort</button>
                      <button onClick={handleSaveDesc} className="text-[10px] font-bold text-emerald-500 hover:text-white uppercase tracking-widest flex items-center">
                        <Save className="w-3.5 h-3.5 mr-2" /> Commit Spec
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="bg-black/30 border-l-4 border-blue-500/70 p-6 text-sm text-proart-text/90 leading-relaxed font-light mb-10 space-y-1 relative">
                    <div className="flex items-center justify-between mb-4">
                      <div className="flex items-center space-x-2">
                        <FileText className="w-3.5 h-3.5 text-blue-400" />
                        <span className="text-[10px] font-bold uppercase tracking-widest text-blue-400">
                          Initial Ticket Content
                        </span>
                      </div>
                      <button 
                        onClick={() => { setDescSections(parseDescription(ticket.description || '')); setIsEditingDesc(true); }}
                        className="opacity-0 group-hover/desc:opacity-100 transition-opacity text-[10px] font-bold text-blue-400 hover:text-white uppercase tracking-widest flex items-center bg-black/50 px-3 py-1 rounded cursor-pointer"
                      >
                        <Settings className="w-3.5 h-3.5 mr-2" /> Edit Log
                      </button>
                    </div>
                    <div className="space-y-1">
                      {renderContent(ticket.description || 'No detailed specification logs provided for this node.', 'text-blue-400')}
                    </div>
                  </div>
                )}
              </div>

              <div className="relative group/meta grid grid-cols-3 gap-8 pt-8 border-t border-proart-border">
                {!isEditingMeta && (
                  <button 
                    onClick={handleEditMeta}
                    className="absolute top-4 right-0 opacity-0 group-hover/meta:opacity-100 transition-opacity text-[10px] font-bold text-proart-gold hover:text-white uppercase tracking-widest flex items-center bg-black/50 px-3 py-1 rounded cursor-pointer z-10"
                  >
                    <Settings className="w-3.5 h-3.5 mr-2" /> Edit Meta
                  </button>
                )}
                
                {isEditingMeta ? (
                  <>
                    <div className="space-y-2">
                      <p className="text-[9px] font-bold text-proart-gold uppercase tracking-widest">Status</p>
                      <select className="w-full bg-black/60 border border-proart-border p-2 text-xs text-white focus:border-proart-gold outline-none" value={metaForm.status} onChange={e => setMetaForm({...metaForm, status: e.target.value})}>
                        <option value="Pending Review">Pending Review</option>
                        <option value="Open">Open</option>
                        <option value="Analyzing">Analyzing</option>
                        <option value="Pending Injection">Pending Injection</option>
                        <option value="Verifying">Verifying</option>
                        <option value="Closed">Closed</option>
                      </select>
                    </div>
                    <div className="space-y-2">
                      <p className="text-[9px] font-bold text-proart-gold uppercase tracking-widest">Priority</p>
                      <select className="w-full bg-black/60 border border-proart-border p-2 text-xs text-white focus:border-proart-gold outline-none" value={metaForm.severity} onChange={e => setMetaForm({...metaForm, severity: e.target.value})}>
                        <option value="Urgent">Urgent</option>
                        <option value="High">High</option>
                        <option value="Medium">Medium</option>
                        <option value="Low">Low</option>
                      </select>
                    </div>
                    <div className="space-y-2 relative">
                      <p className="text-[9px] font-bold text-proart-gold uppercase tracking-widest">Target_Date</p>
                      <input type="date" className="w-full bg-black/60 border border-proart-border p-2 text-xs text-white focus:border-proart-gold outline-none" value={metaForm.due_date} onChange={e => setMetaForm({...metaForm, due_date: e.target.value})} />
                      <div className="absolute top-12 right-0 flex justify-end space-x-3 mt-3">
                        <button onClick={() => setIsEditingMeta(false)} className="text-[9px] font-bold uppercase tracking-widest text-proart-muted hover:text-white">Cancel</button>
                        <button onClick={handleSaveMeta} className="text-[9px] font-bold uppercase tracking-widest text-emerald-500 hover:text-white flex items-center">
                          <Save className="w-3 h-3 mr-1" /> Save
                        </button>
                      </div>
                    </div>
                  </>
                ) : (
                  <>
                    <div className="space-y-2">
                      <p className="text-[9px] font-bold text-proart-muted uppercase tracking-widest">Status</p>
                      <p className="text-sm font-bold text-white uppercase tracking-wider">{ticket.status}</p>
                    </div>
                    <div className="space-y-2">
                      <p className="text-[9px] font-bold text-proart-muted uppercase tracking-widest">Priority</p>
                      <p className="text-sm font-bold text-white uppercase tracking-wider">{ticket.severity}</p>
                    </div>
                    <div className="space-y-2">
                      <p className="text-[9px] font-bold text-proart-muted uppercase tracking-widest">Target_Date</p>
                      <p className="text-xs font-mono text-white">{ticket.due_date || 'Not Set'}</p>
                    </div>
                  </>
                )}
              </div>

              {/* AI Update History (Merged into PIPELINE) */}
              {ticket.comments && ticket.comments.length > 0 && (
                <div className="mt-10 pt-8 border-t border-proart-border space-y-4">
                  <div className="flex items-center space-x-3 mb-2">
                    <Bot className="w-4 h-4 text-violet-400" />
                    <h3 className="text-xs font-bold text-white uppercase tracking-[0.3em]">AI Update History</h3>
                    <span className="bg-violet-500/15 border border-violet-500/30 text-violet-400 text-[9px] font-bold px-2 py-0.5 rounded-sm">
                      {ticket.comments.length} Updates
                    </span>
                  </div>
                  <div className="space-y-4">
                    {ticket.comments.map((comment) => (
                      <div
                        key={comment.id}
                        className={`bg-black/30 p-6 border-l-4 ${isAiComment(comment) ? 'border-violet-500/70' : 'border-proart-gold/70'}`}
                      >
                        <div className="flex items-center justify-between mb-4">
                          <div className="flex items-center space-x-2">
                            {isAiComment(comment) ? (
                              <Bot className="w-3.5 h-3.5 text-violet-400" />
                            ) : (
                              <CheckCircle className="w-3.5 h-3.5 text-proart-gold" />
                            )}
                            <span className={`text-[10px] font-bold uppercase tracking-widest ${isAiComment(comment) ? 'text-violet-400' : 'text-proart-gold'}`}>
                              {comment.author_name || 'System'}
                            </span>
                          </div>
                          <div className="flex items-center space-x-4">
                            <span className="text-[9px] font-mono text-proart-muted">
                              {new Date(comment.created_at).toLocaleString()}
                            </span>
                            {isAiComment(comment) && (
                              <button
                                onClick={() => {
                                  setDescSections(parseDescription(comment.content));
                                  setIsEditingDesc(true);
                                  window.scrollTo({ top: 0, behavior: 'smooth' });
                                }}
                                className="text-[9px] font-bold text-violet-400 border border-violet-500/50 hover:bg-violet-500/20 px-3 py-1 rounded-sm uppercase tracking-widest flex items-center transition-colors"
                              >
                                <FileText className="w-3 h-3 mr-1.5" /> Approve & Merge
                              </button>
                            )}
                          </div>
                        </div>
                        <div className="space-y-1">
                          {renderContent(comment.content, isAiComment(comment) ? 'text-violet-400' : 'text-proart-gold')}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>

            {/* Departmental Sections */}
            <div className="space-y-6">
              <div className="flex items-center space-x-3 mb-2">
                <FileText className="w-4 h-4 text-proart-gold" />
                <h3 className="text-xs font-bold text-white uppercase tracking-[0.3em]">Departmental Analysis Matrix</h3>
              </div>
              
              {ticket.sub_tasks.map(st => (
                <div key={st.id} className="glass-panel group overflow-hidden transition-all duration-300">
                  <div className="px-8 py-4 bg-white/5 border-b border-proart-border flex justify-between items-center">
                    <div className="flex items-center space-x-4">
                      <span className="bg-proart-gold text-black px-3 py-0.5 text-[10px] font-black uppercase tracking-widest">{st.department}</span>
                      <span className="text-[9px] font-mono text-proart-muted tracking-tighter">NODE_ID: {st.id}</span>
                    </div>
                    {editingSubTaskId !== st.id ? (
                      <button onClick={() => handleEditSubTask(st)} className="text-[10px] font-bold text-proart-gold hover:text-white uppercase tracking-widest transition-colors flex items-center">
                        <Settings className="w-3.5 h-3.5 mr-2" /> Modify_Spec
                      </button>
                    ) : (
                      <div className="flex space-x-4">
                        <button onClick={() => setEditingSubTaskId(null)} className="text-[10px] font-bold text-proart-muted hover:text-white uppercase tracking-widest">Abort</button>
                        <button onClick={() => handleSaveSubTask(st.id)} className="text-[10px] font-bold text-emerald-500 hover:text-white uppercase tracking-widest flex items-center">
                          <Save className="w-3.5 h-3.5 mr-2" /> Commit
                        </button>
                      </div>
                    )}
                  </div>

                  <div className="p-8">
                    {editingSubTaskId === st.id ? (
                      <div className="grid grid-cols-2 gap-8">
                        <div className="col-span-2 grid grid-cols-2 gap-8">
                          <div className="space-y-2">
                            <label className="text-[9px] font-bold text-proart-muted uppercase tracking-widest">Root Cause</label>
                            <textarea className="w-full bg-black/60 border border-proart-border p-4 text-xs text-white focus:border-proart-gold outline-none" rows={3} value={editForm.root_cause || ''} onChange={e => setEditForm({...editForm, root_cause: e.target.value})} />
                          </div>
                          <div className="space-y-2">
                            <label className="text-[9px] font-bold text-proart-muted uppercase tracking-widest">Solution</label>
                            <textarea className="w-full bg-black/60 border border-proart-border p-4 text-xs text-white focus:border-proart-gold outline-none" rows={3} value={editForm.solution || ''} onChange={e => setEditForm({...editForm, solution: e.target.value})} />
                          </div>
                        </div>
                        <div className="space-y-2">
                          <label className="text-[9px] font-bold text-proart-muted uppercase tracking-widest">Injection Version</label>
                          <input className="w-full bg-black/60 border border-proart-border px-4 py-2 text-xs text-white focus:border-proart-gold outline-none" value={editForm.inject_version || ''} onChange={e => setEditForm({...editForm, inject_version: e.target.value})} />
                        </div>
                        <div className="space-y-2">
                          <label className="text-[9px] font-bold text-proart-muted uppercase tracking-widest">Target Date</label>
                          <input type="date" className="w-full bg-black/60 border border-proart-border px-4 py-2 text-xs text-white focus:border-proart-gold outline-none" value={editForm.inject_date || ''} onChange={e => setEditForm({...editForm, inject_date: e.target.value})} />
                        </div>
                      </div>
                    ) : (
                      <div className="grid grid-cols-2 gap-10">
                        <div className="space-y-3">
                          <p className="text-[9px] font-bold text-proart-gold uppercase tracking-widest">Root Cause Log</p>
                          <p className="text-xs text-proart-text/70 italic leading-relaxed min-h-[40px] uppercase tracking-tighter">{st.root_cause || 'Awaiting_Primary_Analysis...'}</p>
                        </div>
                        <div className="space-y-3">
                          <p className="text-[9px] font-bold text-proart-gold uppercase tracking-widest">Engineering Solution</p>
                          <p className="text-xs text-proart-text/70 italic leading-relaxed min-h-[40px] uppercase tracking-tighter">{st.solution || 'Pending_Technical_Input...'}</p>
                        </div>
                        <div className="col-span-2 pt-6 border-t border-proart-border flex items-center space-x-12">
                          <div className="flex flex-col">
                            <span className="text-[9px] font-bold text-proart-muted uppercase mb-1">Version_Inject</span>
                            <span className="text-xs font-mono text-proart-gold font-bold tracking-widest">{st.inject_version || 'TBD'}</span>
                          </div>
                          <div className="flex flex-col">
                            <span className="text-[9px] font-bold text-proart-muted uppercase mb-1">Schedule_Target</span>
                            <span className="text-xs font-bold text-white uppercase tracking-widest">{st.inject_date || 'PENDING'}</span>
                          </div>
                          <div className="flex flex-col ml-auto text-right">
                            <span className="text-[9px] font-bold text-proart-muted uppercase mb-1">Status</span>
                            <span className={`text-[10px] font-black uppercase tracking-widest ${st.status === 'Fixed' ? 'text-emerald-500' : 'text-amber-500'}`}>{st.status}</span>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Right Column - Side Panels */}
          <div className="col-span-4 space-y-8">
            <section className="glass-panel p-8">
              <div className="flex items-center space-x-3 mb-8 border-b border-proart-border pb-4">
                <Clock className="w-4 h-4 text-proart-gold" />
                <h4 className="text-[10px] font-bold text-white uppercase tracking-widest">Verification Trail</h4>
              </div>
              <div className="space-y-8 relative before:absolute before:left-2 before:top-2 before:bottom-2 before:w-[1px] before:bg-proart-border">
                {[
                  { label: 'System Created', date: ticket.created_at, icon: CheckCircle, active: true },
                  { label: 'Analyzing Phase', date: 'Core_Stable', icon: Cpu, active: ticket.status !== 'Open' && ticket.status !== 'Pending Review' },
                ].map((item, i) => (
                  <div key={i} className="flex space-x-6 relative z-10">
                    <div className={`w-4 h-4 border ${item.active ? 'bg-proart-gold border-proart-gold text-black' : 'bg-proart-bg border-proart-border text-proart-muted'} flex items-center justify-center`}>
                      <item.icon className="w-2.5 h-2.5" />
                    </div>
                    <div>
                      <p className="text-[10px] font-bold text-white uppercase tracking-widest">{item.label}</p>
                      <p className="text-[9px] font-mono text-proart-muted mt-0.5 uppercase tracking-tighter">{item.date}</p>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Pending Review 提示面板 */}
            {isPendingReview && (
              <section className="glass-panel p-8 bg-violet-500/5 border-violet-500/20">
                <div className="flex items-center space-x-3 mb-6">
                  <Bot className="w-4 h-4 text-violet-400" />
                  <h4 className="text-[10px] font-bold text-violet-400 uppercase tracking-widest">AI Draft Notice</h4>
                </div>
                <p className="text-[10px] text-proart-text/70 leading-relaxed uppercase tracking-tight mb-4">
                  This ticket was automatically generated by <span className="text-violet-400 font-black">ESAS AI</span>. 
                  Please review the content and press <span className="text-emerald-400 font-black">Approve & Activate</span> to confirm.
                </p>
                <button
                  id="btn-approve-side"
                  onClick={handleApprove}
                  disabled={approvingId === ticket.id}
                  className="w-full flex items-center justify-center space-x-2 bg-emerald-500 hover:bg-emerald-400 text-black font-black text-[10px] uppercase tracking-widest py-3 transition-colors disabled:opacity-50"
                >
                  <ThumbsUp className="w-3.5 h-3.5" />
                  <span>Approve & Activate</span>
                </button>
              </section>
            )}

            <section className="glass-panel p-8 bg-proart-gold/5 border-proart-gold/20">
              <div className="flex items-center space-x-3 mb-6">
                <Info className="w-4 h-4 text-proart-gold" />
                <h4 className="text-[10px] font-bold text-proart-gold uppercase tracking-widest">Personal Workspace</h4>
              </div>
              <p className="text-[10px] text-proart-text/70 leading-relaxed uppercase tracking-tight">
                This instance is operating in <span className="text-proart-gold font-black">SOLO_MODE</span>. 
                Authentication requirements are bypassed. All changes are committed to the local registry directly.
              </p>
            </section>
          </div>

        </div>
      </main>

      <footer className="h-12 border-t border-proart-border px-8 flex items-center justify-between opacity-30 text-[8px] font-mono tracking-widest uppercase">
        <span>ASUS COMPUTER INC. // PRECISION_LOG_SYSTEM</span>
        <div className="flex space-x-8">
          <span>V2.5.0_CORE</span>
          <span>STABLE_BUILD</span>
        </div>
      </footer>

    </div>
  );
};

export default TicketDetail;

