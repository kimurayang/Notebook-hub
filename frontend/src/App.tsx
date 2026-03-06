import React, { useState } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import LoginPage from './pages/LoginPage';
import Dashboard from './pages/Dashboard';
import TicketDetail from './pages/TicketDetail';

const AppContent: React.FC = () => {
  const { isAuthenticated } = useAuth();
  const [selectedTicketId, setSelectedTicketId] = useState<number | null>(null);

  if (!isAuthenticated) return <LoginPage />;

  if (selectedTicketId) {
    return (
      <TicketDetail 
        ticketId={selectedTicketId} 
        onBack={() => setSelectedTicketId(null)} 
      />
    );
  }

  return <Dashboard onSelectTicket={(id) => setSelectedTicketId(id)} />;
};

function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}

export default App;

export default App;
