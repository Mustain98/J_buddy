'use client';

import { useState, useEffect } from 'react';
import api from '@/lib/api';
import Link from 'next/link';
import { FileText, Loader2, Calendar, ChevronRight, Briefcase, FileSignature, Trash2 } from 'lucide-react';

export default function CoverLettersPage() {
  const [letters, setLetters] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchLetters = async () => {
      try {
        const res = await api.get('/agent/cover-letters');
        setLetters(res.data);
      } catch (err) {
        console.error('Failed to fetch cover letters', err);
      } finally {
        setLoading(false);
      }
    };
    fetchLetters();
  }, []);

  const deleteCoverLetter = async (e: React.MouseEvent, id: string) => {
    e.preventDefault();
    if (!window.confirm('Are you sure you want to permanently delete this cover letter?')) return;
    try {
      await api.delete(`/agent/cover-letters/${id}`);
      setLetters(prev => prev.filter(l => l.id !== id));
    } catch (err) {
      console.error(err);
      alert('Failed to delete cover letter');
    }
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="h-10 w-10 animate-spin text-blue-600" />
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-8">
      <div className="flex items-center justify-between rounded-2xl bg-white p-8 shadow-sm border-2 border-slate-200">
        <div>
          <h1 className="text-3xl font-extrabold text-black flex items-center">
            <FileSignature className="mr-3 h-8 w-8 text-blue-600" />
            Cover Letters
          </h1>
          <p className="mt-2 font-medium text-slate-700">
            Professional cover letters tailored specifically to your profile and the job description.
          </p>
        </div>
      </div>

      {letters.length === 0 ? (
        <div className="rounded-2xl bg-white p-16 text-center border-2 border-dashed border-slate-300 shadow-sm">
          <FileSignature className="mx-auto h-16 w-16 text-slate-400 mb-6" />
          <h3 className="text-xl font-bold text-black">No cover letters yet</h3>
          <p className="mt-3 font-medium text-slate-700 max-w-md mx-auto">
            Ask the AI Agent to write a cover letter for a specific job, and you'll be able to edit and copy it here.
          </p>
          <Link href="/dashboard/agent" className="mt-8 inline-flex items-center justify-center rounded-lg bg-blue-600 px-6 py-3 font-bold text-white shadow-md hover:bg-blue-700 transition">
            Chat with Agent
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {letters.map((letter) => (
            <Link key={letter.id} href={`/dashboard/cover-letters/${letter.id}`}>
              <div className="group flex flex-col h-full rounded-2xl bg-white border-2 border-slate-200 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-xl hover:border-blue-400 overflow-hidden">
                
                <div className="h-20 bg-gradient-to-r from-slate-800 to-slate-700 relative flex items-center px-6">
                  <div className="absolute right-4 opacity-10">
                    <FileText className="h-24 w-24" />
                  </div>
                  <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-extrabold bg-blue-500 text-white shadow-sm z-10">
                    Ready to Edit
                  </span>
                  <button 
                    onClick={(e) => deleteCoverLetter(e, letter.id)}
                    className="absolute top-4 right-4 text-slate-300 hover:text-red-400 hover:bg-slate-700/50 p-2 rounded-full transition-colors z-20"
                    title="Delete Cover Letter"
                  >
                    <Trash2 className="h-5 w-5" />
                  </button>
                </div>
                
                <div className="p-6 flex-1 flex flex-col">
                  <h3 className="text-xl font-extrabold text-black mb-4 group-hover:text-blue-700 transition-colors flex items-center">
                    <FileText className="mr-2 h-5 w-5 text-slate-400 group-hover:text-blue-500" />
                    Application Draft
                  </h3>
                  
                  <div className="flex flex-col gap-2 mb-6">
                    <div className="flex items-center text-sm font-bold text-slate-700 bg-slate-50 p-2 rounded-lg border border-slate-200">
                      <Briefcase className="mr-2 h-4 w-4 text-slate-500 shrink-0" />
                      <span className="truncate">Job Ref: {letter.job_id ? letter.job_id.slice(0,12).toUpperCase() : 'General'}</span>
                    </div>
                  </div>

                  <div className="mt-auto pt-5 flex items-center justify-between border-t-2 border-slate-100">
                    <div className="flex items-center text-xs font-bold text-slate-600">
                      <Calendar className="mr-1.5 h-4 w-4" />
                      {new Date(letter.created_at).toLocaleDateString()}
                    </div>
                    <div className="flex items-center text-sm font-extrabold text-blue-600 group-hover:translate-x-1 transition-transform">
                      Review <ChevronRight className="ml-1 h-5 w-5" />
                    </div>
                  </div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
