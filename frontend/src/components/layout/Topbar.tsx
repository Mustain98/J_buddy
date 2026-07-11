'use client';

import { useAuth } from '@/contexts/AuthContext';
import { UserCircle } from 'lucide-react';

export default function Topbar() {
  const { user } = useAuth();

  return (
    <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-x-4 border-b border-slate-300 bg-white/80 px-4 shadow-sm backdrop-blur-md sm:gap-x-6 sm:px-6 lg:px-8">
      <div className="flex flex-1 gap-x-4 self-stretch lg:gap-x-6">
        <div className="flex flex-1 items-center">
          {/* Breadcrumbs or page title could go here */}
        </div>
        <div className="flex items-center gap-x-4 lg:gap-x-6">
          <div className="hidden lg:block lg:h-6 lg:w-px lg:bg-slate-200" aria-hidden="true" />
          <div className="flex items-center gap-x-4">
            <span className="hidden lg:flex lg:items-center">
              <span className="text-sm font-medium leading-6 text-black" aria-hidden="true">
                {user?.fullname || user?.username || 'User'}
              </span>
            </span>
            <UserCircle className="h-8 w-8 text-slate-600" />
          </div>
        </div>
      </div>
    </header>
  );
}
