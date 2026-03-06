import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';

interface Ticket {
  id: number;
  title: string;
  project_name: string;
  status: string;
  severity: string;
  phase: string;
}

interface DashboardProps {
  onSelectTicket: (id: number) => void;
}

const Dashboard: React.FC<DashboardProps> = ({ onSelectTicket }) => {
  const { token, logout } = useAuth();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterProject, setFilterProject] = useState('');
  const [filterStatus, setFilterStatus] = useState('');

  const fetchTickets = async () => {
    if (!token) return;
    setLoading(true);
    try {
      let query = '';
      const params = new URLSearchParams();
      if (filterProject) params.append('project', filterProject);
      if (filterStatus) params.append('status', filterStatus);
      
      const queryString = params.toString();
      if (queryString) query = `?${queryString}`;
      
      const data = await api.getTickets(token, query);
      setTickets(data);
    } catch (error) {
      console.error('Failed to fetch tickets:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTickets();
  }, [token, filterProject, filterStatus]);

  const getStatusColor = (status: string) => {
    const colors: Record<string, string> = {
      'Open': 'bg-red-100 text-red-600',
      'Analyzing': 'bg-orange-100 text-orange-600',
      'Pending Injection': 'bg-blue-100 text-blue-600',
      'Verifying': 'bg-purple-100 text-purple-600',
      'Closed': 'bg-green-100 text-green-600',
    };
    return colors[status] || 'bg-gray-100 text-gray-600';
  };

  return (
    <div className="min-h-screen bg-gray-50 text-gray-900 font-sans">
      <header className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between sticky top-0 z-10">
        <h1 className="text-xl font-bold text-blue-600">NB-PT <span className="text-gray-400 font-normal">| Notebook Project Tracker</span></h1>
        <div className="flex items-center space-x-4">
          <button className="text-sm font-medium text-blue-600">Dashboard</button>
          <button 
            onClick={logout}
            className="text-sm font-medium text-red-500 hover:text-red-700"
          >
            Logout
          </button>
          <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 font-bold cursor-pointer">
            SE
          </div>
        </div>
      </header>
      
      <main className="container mx-auto px-6 py-8">
        <div className="flex flex-col md:flex-row md:items-center justify-between mb-8 gap-4">
          <div>
            <h2 className="text-2xl font-bold mb-1">Issue Dashboard</h2>
            <p className="text-gray-500 text-sm">Real-time status tracking for NB development.</p>
          </div>
          
          <div className="flex flex-wrap gap-3">
            <select 
              value={filterProject}
              onChange={(e) => setFilterProject(e.target.value)}
              className="px-3 py-2 bg-white border border-gray-300 rounded-md text-sm focus:ring-blue-500 focus:border-blue-500"
            >
              <option value="">All Projects</option>
              <option value="Project Apollo">Project Apollo</option>
              <option value="Project X">Project X</option>
            </select>
            <select 
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="px-3 py-2 bg-white border border-gray-300 rounded-md text-sm focus:ring-blue-500 focus:border-blue-500"
            >
              <option value="">All Status</option>
              <option value="Open">Open</option>
              <option value="Analyzing">Analyzing</option>
              <option value="Pending Injection">Pending Injection</option>
              <option value="Verifying">Verifying</option>
              <option value="Closed">Closed</option>
            </select>
            <button 
              onClick={fetchTickets}
              className="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-md hover:bg-blue-700 transition-colors"
            >
              Refresh
            </button>
          </div>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Total Tickets</h3>
            <p className="text-2xl font-bold">{tickets.length}</p>
          </div>
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Open Issues</h3>
            <p className="text-2xl font-bold text-red-600">{tickets.filter(t => t.status === 'Open').length}</p>
          </div>
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Analyzing</h3>
            <p className="text-2xl font-bold text-orange-600">{tickets.filter(t => t.status === 'Analyzing').length}</p>
          </div>
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Closed</h3>
            <p className="text-2xl font-bold text-green-600">{tickets.filter(t => t.status === 'Closed').length}</p>
          </div>
        </div>
        
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
          {loading ? (
            <div className="p-12 text-center text-gray-500">Loading tickets...</div>
          ) : tickets.length === 0 ? (
            <div className="p-12 text-center text-gray-500">No tickets found for the selected filters.</div>
          ) : (
            <table className="w-full text-left">
              <thead>
                <tr className="text-xs text-gray-400 uppercase tracking-wider bg-gray-50">
                  <th className="px-6 py-4 font-semibold">ID</th>
                  <th className="px-6 py-4 font-semibold">Title</th>
                  <th className="px-6 py-4 font-semibold">Project / Phase</th>
                  <th className="px-6 py-4 font-semibold">Status</th>
                  <th className="px-6 py-4 font-semibold">Severity</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {tickets.map((ticket) => (
                  <tr 
                    key={ticket.id} 
                    onClick={() => onSelectTicket(ticket.id)}
                    className="hover:bg-gray-50 transition-colors cursor-pointer group"
                  >
                    <td className="px-6 py-4 font-mono text-sm text-gray-500">#{ticket.id}</td>
                    <td className="px-6 py-4">
                      <div className="font-medium text-gray-900 group-hover:text-blue-600 transition-colors">{ticket.title}</div>
                    </td>
                    <td className="px-6 py-4">
                      <div className="text-sm text-gray-900">{ticket.project_name}</div>
                      <div className="text-xs text-gray-400">{ticket.phase}</div>
                    </td>
                    <td className="px-6 py-4">
                      <span className={`px-2 py-1 text-[10px] font-bold rounded-full uppercase tracking-tighter ${getStatusColor(ticket.status)}`}>
                        {ticket.status}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <span className="text-sm text-gray-600">{ticket.severity}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </main>
    </div>
  );
};

export default Dashboard;
