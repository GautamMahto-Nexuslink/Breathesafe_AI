import * as React from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import AppLayout from "@/layouts/AppLayout";

const Landing = React.lazy(() => import("@/pages/Landing"));
const Login = React.lazy(() => import("@/pages/auth/Login"));
const Register = React.lazy(() => import("@/pages/auth/Register"));
const ForgotPassword = React.lazy(() => import("@/pages/auth/ForgotPassword"));
const ResetPassword = React.lazy(() => import("@/pages/auth/ResetPassword"));
const Onboarding = React.lazy(() => import("@/pages/Onboarding"));
const Dashboard = React.lazy(() => import("@/pages/Dashboard"));
const DailyPlan = React.lazy(() => import("@/pages/DailyPlan"));
const IndoorAir = React.lazy(() => import("@/pages/IndoorAir"));
const GreenerChoices = React.lazy(() => import("@/pages/GreenerChoices"));
const Family = React.lazy(() => import("@/pages/Family"));
const Community = React.lazy(() => import("@/pages/Community"));
const Alerts = React.lazy(() => import("@/pages/Alerts"));
const Settings = React.lazy(() => import("@/pages/Settings"));
const NotFound = React.lazy(() => import("@/pages/NotFound"));

function FullPageLoader() {
  return <div className="flex min-h-[60vh] items-center justify-center"><Loader2 className="h-8 w-8 animate-spin text-teal-600" aria-label="Loading" /></div>;
}

function RequireAuth({ children, allowIncompleteOnboarding = false }: { children: React.ReactNode; allowIncompleteOnboarding?: boolean }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <FullPageLoader />;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  if (!allowIncompleteOnboarding && !user.household?.onboarding_completed) return <Navigate to="/onboarding" replace />;
  return <>{children}</>;
}

function PublicOnly({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <FullPageLoader />;
  if (user) return <Navigate to={user.household?.onboarding_completed ? "/dashboard" : "/onboarding"} replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <React.Suspense fallback={<FullPageLoader />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
        <Route path="/register" element={<PublicOnly><Register /></PublicOnly>} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/onboarding" element={<RequireAuth allowIncompleteOnboarding><Onboarding /></RequireAuth>} />
        <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/daily-plan" element={<DailyPlan />} />
          <Route path="/indoor-air" element={<IndoorAir />} />
          <Route path="/greener-choices" element={<GreenerChoices />} />
          <Route path="/family" element={<Family />} />
          <Route path="/community" element={<Community />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="/settings" element={<Settings />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </React.Suspense>
  );
}
