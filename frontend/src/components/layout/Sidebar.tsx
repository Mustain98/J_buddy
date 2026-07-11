'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { LayoutDashboard, FileText, Briefcase, MessageSquare, LogOut, Sparkles, Map, ClipboardList } from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';
import clsx from 'clsx';

const navItems = [
  { name: 'Overview', href: '/dashboard', icon: LayoutDashboard },
  { name: 'My CV', href: '/dashboard/cv', icon: FileText },
  { name: 'Job Feed', href: '/dashboard/jobs', icon: Briefcase },
  { name: 'Suggestions', href: '/dashboard/suggestions', icon: Sparkles },
  { name: 'Job Tracker', href: '/dashboard/board', icon: ClipboardList },
  { name: 'Roadmaps', href: '/dashboard/roadmaps', icon: Map },
  { name: 'Cover Letters', href: '/dashboard/cover-letters', icon: FileText },
  { name: 'AI Agent', href: '/dashboard/agent', icon: MessageSquare },
];

export default function Sidebar() {
  const pathname = usePathname();
  const { logout } = useAuth();

  return (
    <div className="flex h-screen w-64 flex-col border-r border-slate-300 bg-white shadow-sm">
      <div className="flex h-16 shrink-0 items-center px-6">
        <span className="text-xl font-bold tracking-tight text-blue-600">J_buddy</span>
      </div>
      <div className="flex flex-1 flex-col overflow-y-auto pt-5 pb-4">
        <nav className="mt-5 flex-1 space-y-1 px-4">
          {navItems.map((item) => {
            const isActive = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.name}
                href={item.href}
                className={clsx(
                  isActive
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-slate-700 hover:bg-slate-50 hover:text-black',
                  'group flex items-center rounded-md px-3 py-2 text-sm font-medium transition-colors'
                )}
              >
                <Icon
                  className={clsx(
                    isActive ? 'text-blue-700' : 'text-slate-600 group-hover:text-slate-700',
                    'mr-3 h-5 w-5 shrink-0'
                  )}
                  aria-hidden="true"
                />
                {item.name}
              </Link>
            );
          })}
        </nav>
      </div>
      <div className="flex shrink-0 border-t border-slate-300 p-4">
        <button
          onClick={logout}
          className="group flex w-full items-center rounded-md px-3 py-2 text-sm font-medium text-slate-700 hover:bg-red-50 hover:text-red-700 transition-colors"
        >
          <LogOut
            className="mr-3 h-5 w-5 shrink-0 text-slate-600 group-hover:text-red-500"
            aria-hidden="true"
          />
          Logout
        </button>
      </div>
    </div>
  );
}
