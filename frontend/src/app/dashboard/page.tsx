'use client';

import { useAuth } from '@/contexts/AuthContext';
import Link from 'next/link';

export default function DashboardOverview() {
  const { user } = useAuth();

  return (
    <div className="space-y-6">
      <div className="rounded-2xl p-8 bg-white/80 backdrop-blur-xl border border-slate-300/60 shadow-[0_8px_30px_rgb(0,0,0,0.04)]">
        <h1 className="text-3xl font-bold text-black">Welcome to J_buddy, {user?.fullname || user?.username}!</h1>
        <p className="mt-2 text-slate-700">Your AI-powered career assistant is ready.</p>
        
        <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-300 bg-slate-50 p-6 transition hover:shadow-md">
            <h3 className="text-lg font-bold text-black">1. Upload your CV</h3>
            <p className="mt-2 text-sm text-slate-800">Start by uploading your resume so we can understand your background.</p>
            <Link href="/dashboard/cv" className="mt-4 inline-flex items-center text-sm font-medium text-blue-600 hover:text-blue-500">
              Manage CV &rarr;
            </Link>
          </div>
          
          <div className="rounded-xl border border-slate-300 bg-slate-50 p-6 transition hover:shadow-md">
            <h3 className="text-lg font-bold text-black">2. Find Best Fit Jobs</h3>
            <p className="mt-2 text-sm text-slate-800">Browse our job feed automatically tailored to your profile.</p>
            <Link href="/dashboard/jobs" className="mt-4 inline-flex items-center text-sm font-medium text-blue-600 hover:text-blue-500">
              View Jobs &rarr;
            </Link>
          </div>

          <div className="rounded-xl border border-slate-300 bg-slate-50 p-6 transition hover:shadow-md">
            <h3 className="text-lg font-bold text-black">3. Ask AI Agent</h3>
            <p className="mt-2 text-sm text-slate-800">Get gap analysis, career roadmaps, and cover letters on demand.</p>
            <Link href="/dashboard/agent" className="mt-4 inline-flex items-center text-sm font-medium text-blue-600 hover:text-blue-500">
              Chat with Agent &rarr;
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
