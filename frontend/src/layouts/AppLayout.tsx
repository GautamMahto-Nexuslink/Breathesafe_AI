import * as React from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { Bell, CalendarCheck, Home, LayoutDashboard, Leaf, LogOut, Menu, Settings, Users, Globe2, X, FlaskConical } from "lucide-react";
import { Logo } from "@/components/Logo";
import { ChatWidget } from "@/components/ChatWidget";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { useLive } from "@/hooks/useLive";
import { cn } from "@/lib/utils";

const NAV = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/daily-plan", label: "My Air-Safe Plan", icon: CalendarCheck },
  { to: "/indoor-air", label: "Indoor Air", icon: Home },
  { to: "/greener-choices", label: "Greener Choices", icon: Leaf },
  { to: "/family", label: "Family Protection", icon: Users },
  { to: "/community", label: "Community", icon: Globe2 },
  { to: "/alerts", label: "Alerts", icon: Bell },
  { to: "/settings", label: "Settings", icon: Settings },
];

function NavList({ unread, onNavigate }: { unread: number; onNavigate?: () => void }) {
  return (
    <nav className="flex flex-col gap-1" aria-label="Main">
      {NAV.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} onClick={onNavigate}
          className={({ isActive }) => cn("group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
            isActive ? "bg-forest-700 text-white shadow-soft" : "text-slate-600 hover:bg-secondary hover:text-forest-800")}>
          <Icon className="h-[18px] w-[18px]" />{label}
          {to === "/alerts" && unread > 0 && <span className="ml-auto rounded-full bg-red-500 px-1.5 text-[11px] font-bold text-white">{unread > 9 ? "9+" : unread}</span>}
        </NavLink>
      ))}
    </nav>
  );
}

export default function AppLayout() {
  const { user, logout } = useAuth();
  const live = useLive(!!user);
  const [drawer, setDrawer] = React.useState(false);
  const loc = useLocation();
  const nav = useNavigate();
  React.useEffect(() => { setDrawer(false); window.scrollTo(0, 0); }, [loc.pathname]);

  const signOut = () => { logout(); nav("/"); };
  const city = user?.household?.city ?? "Your area";

  return (
    <div className="min-h-screen bg-background">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r bg-white px-4 py-5 lg:flex">
        <Logo to="/dashboard" className="px-2" />
        <div className="mt-8 flex-1 overflow-y-auto scrollbar-thin"><NavList unread={live.unread} /></div>
        <div className="mt-4 rounded-2xl bg-gradient-to-br from-forest-50 to-teal-50 p-3">
          <p className="truncate text-sm font-semibold">{user?.name}</p>
          <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
          <Button variant="ghost" size="sm" className="mt-2 w-full justify-start px-2" onClick={signOut}><LogOut />Sign out</Button>
        </div>
      </aside>

      <AnimatePresence>
        {drawer && (
          <>
            <motion.div className="fixed inset-0 z-40 bg-slate-900/40 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setDrawer(false)} />
            <motion.aside className="fixed inset-y-0 left-0 z-50 flex w-72 flex-col bg-white px-4 py-5 shadow-lift lg:hidden" initial={{ x: -300 }} animate={{ x: 0 }} exit={{ x: -300 }} transition={{ type: "spring", damping: 26, stiffness: 260 }}>
              <div className="flex items-center justify-between"><Logo to="/dashboard" /><Button variant="ghost" size="icon" onClick={() => setDrawer(false)} aria-label="Close menu"><X /></Button></div>
              <div className="mt-6 flex-1 overflow-y-auto"><NavList unread={live.unread} onNavigate={() => setDrawer(false)} /></div>
              <Button variant="outline" onClick={signOut}><LogOut />Sign out</Button>
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      <div className="lg:pl-64">
        <header className="glass sticky top-0 z-20 border-b">
          <div className="mx-auto flex h-16 max-w-7xl items-center gap-3 px-4 sm:px-6">
            <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setDrawer(true)} aria-label="Open menu"><Menu /></Button>
            <div className="min-w-0 lg:hidden"><Logo to="/dashboard" className="[&_span]:hidden sm:[&_span]:inline" /></div>
            <div className="ml-auto flex items-center gap-2">
              {live.aqi != null && (
                <Link to="/dashboard" className="hidden items-center gap-2 rounded-full border bg-white px-3 py-1.5 text-xs font-semibold shadow-sm sm:flex" title="Live AQI (updates every minute)">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: live.color ?? "#94a3b8" }} />
                  <span className="max-w-[120px] truncate text-slate-600">{city}</span>
                  <span style={{ color: live.color ?? undefined }}>AQI {live.aqi}</span>
                  {live.isDemo && <span className="flex items-center gap-0.5 text-amber-700"><FlaskConical className="h-3 w-3" />Demo</span>}
                </Link>
              )}
              <Button variant="ghost" size="icon" asChild className="relative" aria-label={`Alerts (${live.unread} unread)`}>
                <Link to="/alerts"><Bell />{live.unread > 0 && <span className="absolute right-1 top-1 h-2.5 w-2.5 rounded-full border-2 border-white bg-red-500" />}</Link>
              </Button>
              <Link to="/settings" className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-forest-600 to-teal-500 text-sm font-bold text-white" aria-label="Settings">
                {user?.name?.[0]?.toUpperCase() ?? "U"}
              </Link>
            </div>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 pb-28 sm:px-6 lg:py-8">
          <Outlet />
        </main>
      </div>
      <ChatWidget />
    </div>
  );
}
