import { lazy, Suspense } from "react";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { DirectionProvider } from "@radix-ui/react-direction";
import { useTranslation } from "react-i18next";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";

import { ThemeProvider } from "@/contexts/ThemeContext";
import { CurrencyProvider } from "@/contexts/CurrencyContext";
import { DateRangeProvider } from "@/contexts/DateRangeContext";
import { AuthContextProvider } from "@/contexts/AuthContext";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import LoadingSpinner from "@/components/LoadingSpinner";

const Index = lazy(() => import("./pages/Index"));

const Dashboard = lazy(() => import("./pages/Dashboard"));
const Forecasting = lazy(() => import("./pages/Forecasting"));
const Inventory = lazy(() => import("./pages/Inventory"));
const Bom = lazy(() => import("./pages/Bom"));
const AIInsights = lazy(() => import("./pages/AIInsights"));
const Reports = lazy(() => import("./pages/Reports"));
const MLOps = lazy(() => import("./pages/MLOps"));
const Alerts = lazy(() => import("./pages/Alerts"));
const PurchaseOrders = lazy(() => import("./pages/PurchaseOrders"));

const Settings = lazy(() => import("./pages/Settings"));
const NotFound = lazy(() => import("./pages/NotFound"));
const Login = lazy(() => import("./pages/Login"));
const ChangePassword = lazy(() => import("./pages/ChangePassword"));
const Unauthorized = lazy(() => import("./pages/Unauthorized"));
const AdminUsers = lazy(() => import("./pages/AdminUsers"));

import { ProtectedRoute } from './components/ProtectedRoute';
import { AIChatbot } from '@/components/chatbot/AIChatbot';
import { onAuthEvent } from '@/lib/auth';

const queryClient = new QueryClient();

// Cached responses belong to the user who fetched them.
onAuthEvent((event) => {
  if (event === 'session-cleared') queryClient.clear();
});

const SuspenseWrapper = ({ children }: { children: React.ReactNode }) => (
  <Suspense fallback={<LoadingSpinner />}>
    {children}
  </Suspense>
);

const AppRoutes = () => (
  <SuspenseWrapper>
    <Routes>
      <Route path="/" element={<Index />} />
      <Route path="/login" element={<Login />} />
      <Route path="/unauthorized" element={<Unauthorized />} />
      <Route path="/change-password" element={<ProtectedRoute allowPendingPassword><ChangePassword /></ProtectedRoute>} />

      {/* Protected routes — any authenticated @supplymind.tech user */}
      <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
      <Route path="/inventory" element={<ProtectedRoute><Inventory /></ProtectedRoute>} />
      <Route path="/insights" element={<ProtectedRoute><AIInsights /></ProtectedRoute>} />

      {/* Analyst+ required */}
      <Route path="/forecasting" element={<ProtectedRoute requiredRole="analyst"><Forecasting /></ProtectedRoute>} />
      <Route path="/bom" element={<ProtectedRoute requiredRole="analyst"><Bom /></ProtectedRoute>} />

      {/* Manager+ required */}
      <Route path="/reports" element={<ProtectedRoute requiredRole="manager"><Reports /></ProtectedRoute>} />
      <Route path="/purchase-orders" element={<ProtectedRoute requiredRole="manager"><PurchaseOrders /></ProtectedRoute>} />
      <Route path="/alerts" element={<ProtectedRoute><Alerts /></ProtectedRoute>} />

      {/* Admin only */}
      <Route path="/mlops" element={<ProtectedRoute requiredRole="admin"><MLOps /></ProtectedRoute>} />
      <Route path="/admin/users" element={<ProtectedRoute requiredRole="admin"><AdminUsers /></ProtectedRoute>} />
      <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />
      
      <Route path="*" element={<NotFound />} />
    </Routes>
  </SuspenseWrapper>
);

const App = () => {
  const { i18n } = useTranslation();
  console.log("[App] Initializing — frontend URL:", window.location.origin);
  console.log("[App] Backend API URL:", import.meta.env.VITE_API_URL || "/api/v1");
  console.log("[App] Router base:", import.meta.env.BASE_URL);

  return (
    <DirectionProvider dir={i18n.dir()}>
    <ErrorBoundary>
      <AuthContextProvider>
        <QueryClientProvider client={queryClient}>
          <ThemeProvider>
            <CurrencyProvider>
              <DateRangeProvider>
                <TooltipProvider>
                  <Toaster />
                  <Sonner />
                  <BrowserRouter>
                    <AppRoutes />
                    <AIChatbot />
                  </BrowserRouter>
                </TooltipProvider>
              </DateRangeProvider>
            </CurrencyProvider>
          </ThemeProvider>
        </QueryClientProvider>
      </AuthContextProvider>
    </ErrorBoundary>
    </DirectionProvider>
  );
};

export default App;
