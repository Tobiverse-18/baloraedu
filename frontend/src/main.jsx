
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';

import { AuthProvider } from './context/AuthContext.jsx';
import { SchoolProvider } from './context/SchoolContext.jsx';

import App from './App';
import './index.css';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <SchoolProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </SchoolProvider>
    </BrowserRouter>
  </StrictMode>
);
