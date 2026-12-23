import "./console.css";
import {
  Component,
  type ReactNode,
  Suspense,
  useEffect,
  useRef,
  useState,
} from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Blocks,
  BookOpen,
  BrainCircuit,
  ChevronRight,
  FileText,
  FolderOpen,
  LayoutDashboard,
  LogOut,
  Menu,
  Monitor,
  Moon,
  Server,
  Sun,
  Network,
  PanelLeft,
  Search,
  Settings,
  ShieldAlert,
  Radar,
  Sparkles,
} from "lucide-react";
import { useAppDispatch, useAppSelector } from "@/store/hooks";
import { logout } from "@/store/slices/authSlice";
import { api, message } from "@/lib/api";
import {
  applyTheme,
  preference,
  remember,
  theme,
  type Theme,
} from "@/lib/preferences";
import {
  Sheet,
  SheetContent,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Command,
  CommandEmpty,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";

const groups = [
  {
    label: "Workspace",
    items: [
      ["/", "Overview", LayoutDashboard],
      ["/host", "Host & Network", Server],
      ["/agents", "Agents", Monitor],
      ["/assessment", "Assessment Lab", Radar],
      ["/network", "Network", Network],
    ],
  },
  {
    label: "Investigate",
    items: [
      ["/findings", "Findings", ShieldAlert],
      ["/incidents", "Incidents", FolderOpen],
      ["/analyst", "AI Analyst", Sparkles],
    ],
  },
  {
    label: "More tools",
    items: [
      ["/alerts", "Alerts", Bell],
      ["/events", "Events", FileText],
      ["/advisories", "Advisories", BookOpen],
      ["/scoring", "Scoring", Activity],
      ["/models", "Models", BrainCircuit],
    ],
  },
] as const;
const settings = ["/settings", "Settings", Settings] as const;
type Item = (typeof groups)[number]["items"][number] | typeof settings;
const pages: Item[] = [...groups.flatMap<Item>((g) => [...g.items]), settings];

class PageBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    if (this.state.failed)
      return (
        <p role="alert">
          This page could not load.{" "}
          <button className="underline" onClick={() => location.reload()}>
            Reload page
          </button>
        </p>
      );
    return this.props.children;
  }
}

function Jump() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  useEffect(() => {
    function shortcut(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (!document.querySelector('[role="dialog"]') || open)
          setOpen((v) => !v);
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [open]);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger
        className="jump"
        aria-label="Find a page"
        aria-keyshortcuts="Control+k Meta+k"
      >
        <Search size={16} />
        <span>Find a page</span>
        <kbd>Ctrl K</kbd>
      </DialogTrigger>
      <DialogContent
        aria-describedby={undefined}
        className="max-w-[min(92vw,28rem)] p-0 overflow-hidden rounded-xl"
      >
        <DialogTitle className="sr-only">Find a page</DialogTitle>
        <Command label="Navigation">
          <CommandInput placeholder="Find a page…" />
          <CommandList className="p-2">
            <CommandEmpty>No matching pages</CommandEmpty>
            {pages.map(([to, label, Icon]) => (
              <CommandItem
                key={to}
                value={label}
                className="cursor-pointer gap-3 py-3"
                onSelect={() => {
                  setOpen(false);
                  navigate(to);
                }}
              >
                <Icon size={17} />
                {label}
              </CommandItem>
            ))}
          </CommandList>
        </Command>
      </DialogContent>
    </Dialog>
  );
}

export default function AppLayout() {
  const user = useAppSelector((s) => s.auth.user);
  const dispatch = useAppDispatch();
  const [error, setError] = useState("");
  const [mobile, setMobile] = useState(false);
  const [compact, setCompact] = useState(() => preference("compact"));
  const [mode, setMode] = useState<Theme>(() => theme());
  function toggleTheme() {
    const next: Theme = mode === "dark" ? "light" : "dark";
    applyTheme(next);
    setMode(next);
  }
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  const current =
    pages.find(
      ([to]) => pathname === to || pathname.startsWith(to + "/"),
    )?.[1] ?? "Overview";
  useEffect(() => {
    document.title = current + " · SIEM";
    main.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [current, pathname]);
  useEffect(() => {
    const wide = window.matchMedia("(min-width: 1024px)");
    function close() {
      if (wide.matches) setMobile(false);
    }
    wide.addEventListener("change", close);
    return () => wide.removeEventListener("change", close);
  }, []);
  async function signOut() {
    try {
      await api.logout();
      dispatch(logout());
    } catch (e) {
      setMobile(false);
      setError(message(e));
    }
  }
  function navigation(small: boolean) {
    function item([to, label, Icon]: Item) {
      return (
        <NavLink
          key={to}
          end={to === "/"}
          onClick={() => setMobile(false)}
          to={to}
          className="nav-item"
          aria-label={label}
          title={small ? label : undefined}
        >
          <Icon size={18} strokeWidth={1.75} />
          {!small && label}
        </NavLink>
      );
    }
    return (
      <nav className="rail" aria-label="Main" data-compact={small}>
        <div className="brand">
          <img src="/siem.svg" alt="" width="28" height="32" />
          {!small && "SIEM"}
        </div>
        <div className="rail-links">
          {groups.map((g) =>
            g.label === "More tools" && !small ? (
              <details
                className="rail-tools"
                key={g.label}
                open={g.items.some(
                  ([url]) => pathname === url || pathname.startsWith(url + "/"),
                )}
              >
                <summary className="nav-label cursor-pointer">
                  More tools
                </summary>
                {g.items.map(item)}
              </details>
            ) : (
              <div key={g.label}>
                <div className="nav-label">{!small && g.label}</div>
                {g.items.map(item)}
              </div>
            ),
          )}
        </div>
        <div className="rail-footer">
          {item(settings)}
          <div className="account">
            {!small && (
              <>
                <span className="avatar">
                  {user?.name.slice(0, 1).toUpperCase()}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium">
                    {user?.name}
                  </div>
                  <div className="truncate text-xs text-zinc-400">
                    {user?.email}
                  </div>
                </div>
              </>
            )}
            <button
              className="icon-button"
              aria-label="Sign out"
              title="Sign out"
              onClick={signOut}
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </nav>
    );
  }
  return (
    <div className="console" data-compact={compact}>
      <a className="skip-link" href="#content">
        Skip to content
      </a>
      <aside className="desktop-rail">{navigation(compact)}</aside>
      <div className="min-w-0">
        <header className="top-bar">
          <Sheet open={mobile} onOpenChange={setMobile}>
            <SheetTrigger
              className="icon-button lg:hidden"
              aria-label="Open navigation"
            >
              <Menu size={20} />
            </SheetTrigger>
            <SheetContent
              aria-describedby={undefined}
              side="left"
              className="p-0 w-64"
            >
              <SheetTitle className="sr-only">Navigation</SheetTitle>
              {navigation(false)}
            </SheetContent>
          </Sheet>
          <button
            className="icon-button hidden lg:inline-flex"
            aria-label={compact ? "Expand navigation" : "Collapse navigation"}
            aria-expanded={!compact}
            onClick={() => {
              remember("compact", !compact);
              setCompact(!compact);
            }}
          >
            <PanelLeft size={18} />
          </button>
          <span className="top-divider" />
          <Blocks size={15} className="hidden sm:block" />
          <span className="hidden sm:block">Workspace</span>
          <ChevronRight size={14} className="hidden sm:block text-zinc-500" />
          <span className="text-zinc-200">{current}</span>
          <div className="ml-auto flex items-center gap-2">
            <Jump />
            <button
              type="button"
              className="icon-button theme-toggle"
              aria-label={
                mode === "dark"
                  ? "Switch to light theme"
                  : "Switch to dark theme"
              }
              aria-pressed={mode === "light"}
              title={mode === "dark" ? "Light theme" : "Dark theme"}
              onClick={toggleTheme}
            >
              {mode === "dark" ? <Sun size={17} /> : <Moon size={17} />}
            </button>
          </div>
        </header>
        <main tabIndex={-1} id="content" ref={main}>
          {error && <p role="alert">{error}</p>}
          <div key={pathname.split("/")[1]} className="page-entry">
            <PageBoundary>
              <Suspense fallback={<p role="status">Loading page…</p>}>
                <Outlet />
              </Suspense>
            </PageBoundary>
          </div>
        </main>
      </div>
    </div>
  );
}
