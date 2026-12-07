import { Link, NavLink, Outlet, useOutletContext } from "react-router-dom";
import { UserButton } from "@clerk/react";
import { HeartHandshake, History as HistoryIcon, Siren } from "lucide-react";
import { Brand } from "@/components/Brand";

const NAV = [
  { to: "/", label: "SOS", icon: Siren, testid: "nav-sos" },
  { to: "/responder", label: "Responder", icon: HeartHandshake, testid: "nav-responder" },
  { to: "/history", label: "History", icon: HistoryIcon, testid: "nav-history" },
];

const ResponderChip = ({ responder }) => {
  const on = responder.opted_in && responder.available;
  return (
    <Link
      to="/responder"
      data-testid="header-responder-chip"
      className={`hidden min-[380px]:inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
        on ? "bg-[#064E3B] text-[#6EE7B7]" : "bg-secondary text-muted-foreground"
      }`}
    >
      <span className={`h-2 w-2 rounded-full ${on ? "bg-[#10B981]" : "bg-[#475569]"}`} />
      {on ? "Responder on" : "Responder off"}
    </Link>
  );
};

const BottomNav = () => (
  <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-border/80 bg-background/80 backdrop-blur-lg" data-testid="bottom-nav">
    <div className="mx-auto grid h-16 max-w-[640px] grid-cols-3">
      {NAV.map(({ to, label, icon: Icon, testid }) => (
        <NavLink
          key={to}
          to={to}
          end={to === "/"}
          data-testid={testid}
          className={({ isActive }) =>
            `flex flex-col items-center justify-center gap-1 text-xs font-semibold transition-colors ${
              isActive ? "text-white" : "text-muted-foreground hover:text-white"
            }`
          }
        >
          {({ isActive }) => (
            <>
              <span className={`grid h-7 w-7 place-items-center rounded-full transition-colors ${isActive ? "bg-primary/15" : ""}`}>
                <Icon className={`h-5 w-5 ${isActive ? "text-primary" : ""}`} />
              </span>
              {label}
            </>
          )}
        </NavLink>
      ))}
    </div>
  </nav>
);

export default function AppShell() {
  const { me } = useOutletContext();
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-border/80 bg-background/80 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-[640px] items-center justify-between px-4">
          <Link to="/" data-testid="header-brand-link">
            <Brand compact />
          </Link>
          <div className="flex items-center gap-3">
            <ResponderChip responder={me.responder} />
            <UserButton />
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[640px] px-4 pb-28 pt-6">
        <Outlet context={{ me }} />
      </main>
      <BottomNav />
    </div>
  );
}
