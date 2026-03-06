import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';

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

interface Ticket {
  id: number;
  title: string;
  description: string;
  project_name: string;
  status: string;
  severity: string;
  phase: string;
  sub_tasks: SubTask[];
}

interface TicketDetailProps {
  ticketId: number;
  onBack: () => void;
}

const TicketDetail: React.FC<TicketDetailProps> = ({ ticketId, onBack }) => {
  const { token } = useAuth();
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [loading, setLoading] = useState(true);
  const [editingSubTaskId, setEditingSubTaskId] = useState<number | null>(null);
  const [editForm, setEditForm] = useState<Partial<SubTask>>({});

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
      fetchTicket(); // Refresh
    } catch (error) {
      alert('Failed to update sub-task');
    }
  };

  const getStatusColor = (status: string) => {
    const colors: Record<string, string> = {
      'Open': 'bg-red-100 text-red-600',
      'Analyzing': 'bg-orange-100 text-orange-600',
      'Fixed': 'bg-green-100 text-green-600',
      'Closed': 'bg-gray-100 text-gray-600',
    };
    return colors[status] || 'bg-blue-100 text-blue-600';
  };

  if (loading) return <div className="p-12 text-center text-gray-500">Loading details...</div>;
  if (!ticket) return <div className="p-12 text-center text-red-500">Ticket not found.</div>;

  return (
    <div className="min-h-screen bg-gray-50 pb-12">
      <div className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between sticky top-0 z-10">
        <div className="flex items-center space-x-4">
          <button onClick={onBack} className="text-gray-500 hover:text-blue-600 transition-colors">
            ← Back to Dashboard
          </button>
          <div className="h-4 w-[1px] bg-gray-300"></div>
          <h1 className="text-lg font-bold text-gray-900">Ticket #{ticket.id}</h1>
        </div>
        <div className="flex items-center space-x-3">
          <span className={`px-3 py-1 text-xs font-bold rounded-full uppercase tracking-wider ${getStatusColor(ticket.status)}`}>
            {ticket.status}
          </span>
        </div>
      </div>

      <div className="container mx-auto px-6 mt-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Main Content */}
          <div className="lg:col-span-2 space-y-8">
            <section className="bg-white p-8 rounded-xl shadow-sm border border-gray-100">
              <h2 className="text-2xl font-bold text-gray-900 mb-4">{ticket.title}</h2>
              <div className="prose max-w-none text-gray-600 mb-6">
                <p>{ticket.description || 'No description provided.'}</p>
              </div>
              <div className="grid grid-cols-3 gap-4 py-4 border-t border-gray-100">
                <div>
                  <label className="block text-[10px] uppercase font-bold text-gray-400 mb-1">Project</label>
                  <p className="text-sm font-medium">{ticket.project_name}</p>
                </div>
                <div>
                  <label className="block text-[10px] uppercase font-bold text-gray-400 mb-1">Phase</label>
                  <p className="text-sm font-medium">{ticket.phase}</p>
                </div>
                <div>
                  <label className="block text-[10px] uppercase font-bold text-gray-400 mb-1">Severity</label>
                  <p className="text-sm font-medium">{ticket.severity}</p>
                </div>
              </div>
            </section>

            <section>
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-bold text-gray-900">Technical Sub-tasks</h3>
                <span className="text-xs text-gray-400">Multi-department Collaboration</span>
              </div>
              
              <div className="space-y-4">
                {ticket.sub_tasks.length === 0 ? (
                  <div className="bg-gray-100 border-2 border-dashed border-gray-200 rounded-xl p-8 text-center text-gray-400">
                    No sub-tasks assigned yet.
                  </div>
                ) : (
                  ticket.sub_tasks.map(st => (
                    <div key={st.id} className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                      <div className="px-6 py-4 bg-gray-50 border-b border-gray-100 flex items-center justify-between">
                        <div className="flex items-center space-x-3">
                          <span className="bg-blue-600 text-white text-[10px] font-bold px-2 py-0.5 rounded uppercase">
                            {st.department}
                          </span>
                          <span className="text-sm font-bold text-gray-700">Analyst: {st.assignee_id}</span>
                        </div>
                        {editingSubTaskId !== st.id ? (
                          <button 
                            onClick={() => handleEditSubTask(st)}
                            className="text-xs text-blue-600 hover:underline"
                          >
                            Edit Update
                          </button>
                        ) : (
                          <div className="space-x-3">
                            <button onClick={() => setEditingSubTaskId(null)} className="text-xs text-gray-500 hover:underline">Cancel</button>
                            <button onClick={() => handleSaveSubTask(st.id)} className="text-xs text-blue-600 font-bold hover:underline">Save</button>
                          </div>
                        )}
                      </div>
                      
                      <div className="p-6">
                        {editingSubTaskId === st.id ? (
                          <div className="space-y-4">
                            <div>
                              <label className="block text-xs font-bold text-gray-500 mb-1 uppercase">Root Cause Analysis</label>
                              <textarea 
                                className="w-full px-3 py-2 border rounded-md text-sm"
                                rows={3}
                                value={editForm.root_cause || ''}
                                onChange={e => setEditForm({...editForm, root_cause: e.target.value})}
                              />
                            </div>
                            <div>
                              <label className="block text-xs font-bold text-gray-500 mb-1 uppercase">Technical Solution</label>
                              <textarea 
                                className="w-full px-3 py-2 border rounded-md text-sm"
                                rows={3}
                                value={editForm.solution || ''}
                                onChange={e => setEditForm({...editForm, solution: e.target.value})}
                              />
                            </div>
                            <div className="grid grid-cols-2 gap-4">
                              <div>
                                <label className="block text-xs font-bold text-gray-500 mb-1 uppercase">Injection Version</label>
                                <input 
                                  className="w-full px-3 py-2 border rounded-md text-sm"
                                  value={editForm.inject_version || ''}
                                  onChange={e => setEditForm({...editForm, inject_version: e.target.value})}
                                />
                              </div>
                              <div>
                                <label className="block text-xs font-bold text-gray-500 mb-1 uppercase">Injection Date</label>
                                <input 
                                  type="date"
                                  className="w-full px-3 py-2 border rounded-md text-sm"
                                  value={editForm.inject_date || ''}
                                  onChange={e => setEditForm({...editForm, inject_date: e.target.value})}
                                />
                              </div>
                            </div>
                          </div>
                        ) : (
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                            <div>
                              <h4 className="text-[10px] uppercase font-bold text-gray-400 mb-2">Root Cause</h4>
                              <p className="text-sm text-gray-800 bg-gray-50 p-3 rounded-lg border border-gray-100 min-h-[60px]">
                                {st.root_cause || 'Awaiting analysis...'}
                              </p>
                            </div>
                            <div>
                              <h4 className="text-[10px] uppercase font-bold text-gray-400 mb-2">Solution</h4>
                              <p className="text-sm text-gray-800 bg-gray-50 p-3 rounded-lg border border-gray-100 min-h-[60px]">
                                {st.solution || 'No solution recorded yet.'}
                              </p>
                            </div>
                            <div className="flex space-x-12">
                              <div>
                                <h4 className="text-[10px] uppercase font-bold text-gray-400 mb-1">Injection Ver.</h4>
                                <p className="text-sm font-mono text-blue-600 font-bold">{st.inject_version || 'N/A'}</p>
                              </div>
                              <div>
                                <h4 className="text-[10px] uppercase font-bold text-gray-400 mb-1">Target Date</h4>
                                <p className="text-sm font-medium">{st.inject_date || 'TBD'}</p>
                              </div>
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </section>
          </div>

          {/* Sidebar */}
          <div className="space-y-6">
            <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <h3 className="text-sm font-bold text-gray-900 mb-4">Audit History</h3>
              <div className="space-y-4">
                <div className="flex space-x-3">
                  <div className="w-2 h-2 rounded-full bg-blue-500 mt-1.5 shrink-0"></div>
                  <div>
                    <p className="text-xs font-bold text-gray-900">Ticket Created</p>
                    <p className="text-[10px] text-gray-400 uppercase">2026-03-06 14:00</p>
                  </div>
                </div>
                {/* More history items could be mapped here */}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TicketDetail;
