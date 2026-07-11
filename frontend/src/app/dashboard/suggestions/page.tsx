'use client';

import { useState, useEffect } from 'react';
import api from '@/lib/api';
import { useRouter } from 'next/navigation';
import { Sparkles, MapPin, Briefcase, ChevronRight, Loader2, RefreshCw, ChevronLeft, MessageSquare, Bookmark, Map, FileSignature } from 'lucide-react';
import clsx from 'clsx';
import Link from 'next/link';

export default function SuggestionsPage() {
  const [suggestions, setSuggestions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [savingJob, setSavingJob] = useState<string | null>(null);
  
  const [generatingRoadmap, setGeneratingRoadmap] = useState<string | null>(null);
  const [generatingLetter, setGeneratingLetter] = useState<string | null>(null);
  const [selectedItem, setSelectedItem] = useState<any | null>(null);
  const router = useRouter();

  const fetchSuggestions = async (pageNum: number) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get(`/suggestions?page=${pageNum}&count=10`);
      setStatus(res.data.status);
      setTotalPages(res.data.total_pages || 1);
      setHasNext(res.data.has_next || false);
      if (res.data.jobs) {
        setSuggestions(res.data.jobs);
      }
    } catch (err: any) {
      setError('Failed to fetch suggestions.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSuggestions(page);
  }, [page]);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await api.post('/suggestions/refresh');
      setPage(1);
      await fetchSuggestions(1);
    } catch (err) {
      console.error(err);
    } finally {
      setRefreshing(false);
    }
  };

  const handleSaveJob = async (jobId: string) => {
    setSavingJob(jobId);
    try {
      await api.post('/board/jobs', { job_id: jobId, status: 'saved' });
      alert('Job saved to your board!');
    } catch (err: any) {
      if (err.response?.status === 409 || err.response?.data?.detail?.includes('already')) {
        alert('Job is already on your board.');
      } else {
        alert('Failed to save job.');
      }
    } finally {
      setSavingJob(null);
    }
  };

  const handleGenerateRoadmap = async (jobId: string) => {
    setGeneratingRoadmap(jobId);
    try {
      const res = await api.post('/agent/roadmaps/generate', { job_id: jobId });
      router.push(`/dashboard/roadmaps/${res.data.id}`);
    } catch (err) {
      console.error(err);
      alert('Failed to generate roadmap');
    } finally {
      setGeneratingRoadmap(null);
    }
  };

  const handleGenerateLetter = async (jobId: string) => {
    setGeneratingLetter(jobId);
    try {
      const res = await api.post('/agent/cover-letters/generate', { job_id: jobId });
      router.push(`/dashboard/cover-letters/${res.data.id}`);
    } catch (err) {
      console.error(err);
      alert('Failed to generate cover letter');
    } finally {
      setGeneratingLetter(null);
    }
  };

  if (loading && suggestions.length === 0) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="h-10 w-10 animate-spin text-blue-600" />
      </div>
    );
  }

  if (status === 'no_cv') {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-slate-700 bg-white rounded-2xl shadow-md border-2 border-slate-200">
        <Sparkles className="h-12 w-12 text-slate-400 mb-4" />
        <h2 className="text-xl font-bold text-black mb-2">Upload your CV first</h2>
        <p className="text-slate-800 font-medium">We need your CV to suggest personalized jobs.</p>
      </div>
    );
  }

  return (
    <div className="flex h-[calc(100vh-8rem)] gap-6">
      {/* Left side: Feed */}
      <div className={clsx("flex flex-col transition-all duration-300", selectedItem ? "w-1/2" : "w-full max-w-4xl")}>
        
        <div className="flex items-center justify-between rounded-2xl bg-white p-6 shadow-md border-2 border-slate-200 mb-6 shrink-0">
          <div>
            <h1 className="text-2xl font-bold text-black flex items-center">
              <Sparkles className="mr-2 h-6 w-6 text-blue-700" /> Top Matches
            </h1>
            <p className="text-sm font-medium text-slate-700 mt-1">Jobs AI-selected based on your resume.</p>
          </div>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center rounded-lg bg-slate-200 border border-slate-300 px-4 py-2 text-sm font-bold text-black hover:bg-slate-300 transition disabled:opacity-50"
          >
            <RefreshCw className={clsx("mr-2 h-4 w-4", refreshing && "animate-spin")} />
            Refresh Feed
          </button>
        </div>

        <div className="flex-1 overflow-y-auto pr-2 pb-4 space-y-4">
          {error && <p className="text-center text-red-600 font-bold">{error}</p>}
          
          {suggestions.length === 0 && !error && (
            <div className="text-center p-12 text-slate-700 bg-slate-100 rounded-xl border-2 border-dashed border-slate-400 font-medium">
              {status === 'building' ? 'Building your personalized job pool... Please refresh in a moment.' : 'No suggestions found right now.'}
            </div>
          )}

          {suggestions.map((item) => {
            const job = item.job;
            if (!job) return null;
            return (
              <div
                key={item.job_id}
                onClick={() => setSelectedItem(item)}
                className={clsx(
                  "group cursor-pointer rounded-xl border-2 p-5 transition-all relative overflow-hidden shrink-0",
                  selectedItem?.job_id === item.job_id 
                    ? "border-blue-600 bg-blue-50 shadow-md ring-1 ring-blue-600" 
                    : "border-slate-300 bg-gradient-to-br from-slate-50 to-white hover:border-blue-400 hover:shadow-md"
                )}
              >
                <div className="absolute top-0 right-0 bg-blue-700 text-white font-extrabold text-xs px-3 py-1.5 rounded-bl-lg shadow-sm">
                  {item.fit}% Match
                </div>
                
                <div className="flex justify-between items-start mt-3">
                  <div className="flex-1 pr-4">
                    <h3 className="text-lg font-bold text-black group-hover:text-blue-700 transition-colors">
                      {job.job_title}
                    </h3>
                    <div className="mt-2 flex items-center text-sm font-bold text-slate-700 space-x-4">
                      <span className="flex items-center"><Briefcase className="mr-1.5 h-4 w-4 text-slate-600" /> {job.employer_name}</span>
                      <span className="flex items-center"><MapPin className="mr-1.5 h-4 w-4 text-slate-600" /> {job.job_location || 'Remote'}</span>
                    </div>
                    <p className="mt-4 text-sm font-medium text-slate-800 line-clamp-2">
                      {item.reason}
                    </p>
                    {item.matched && item.matched.length > 0 && (
                      <div className="mt-4 flex flex-wrap gap-2">
                        {item.matched.slice(0, 3).map((m: string, i: number) => (
                          <span key={i} className="inline-flex items-center px-2 py-0.5 rounded text-xs font-bold bg-green-100 text-green-900 border border-green-200">
                            ✓ {m}
                          </span>
                        ))}
                        {item.matched.length > 3 && (
                          <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-bold bg-slate-100 text-slate-700 border border-slate-200">
                            +{item.matched.length - 3} more
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                  <ChevronRight className={clsx("h-6 w-6 mt-2 shrink-0 transition-colors", selectedItem?.job_id === item.job_id ? "text-blue-600" : "text-slate-400 group-hover:text-blue-500")} />
                </div>
              </div>
            );
          })}
          
          {/* Pagination Controls */}
          {suggestions.length > 0 && (
            <div className="mt-6 flex items-center justify-between rounded-xl bg-white p-4 border-2 border-slate-200 shadow-sm">
              <button
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page === 1 || loading}
                className="flex items-center rounded-lg bg-slate-100 px-4 py-2 text-sm font-bold text-black hover:bg-slate-200 disabled:opacity-50 border border-slate-300 transition-colors"
              >
                <ChevronLeft className="mr-1 h-4 w-4" /> Prev
              </button>
              <span className="text-sm font-bold text-slate-800">
                Page {page} of {totalPages}
              </span>
              <button
                onClick={() => setPage(p => p + 1)}
                disabled={!hasNext || loading}
                className="flex items-center rounded-lg bg-slate-100 px-4 py-2 text-sm font-bold text-black hover:bg-slate-200 disabled:opacity-50 border border-slate-300 transition-colors"
              >
                Next <ChevronRight className="ml-1 h-4 w-4" />
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Right side: Job Details & Fit Score */}
      {selectedItem && selectedItem.job && (
        <div className="w-1/2 flex flex-col rounded-2xl bg-white shadow-xl border-2 border-slate-200 overflow-hidden shrink-0 animate-in slide-in-from-right-8 duration-300">
          <div className="p-6 border-b-2 border-slate-200 bg-slate-100 flex justify-between items-start">
            <div>
              <h2 className="text-2xl font-extrabold text-black">{selectedItem.job.job_title}</h2>
              <p className="text-slate-800 mt-2 font-bold text-lg">{selectedItem.job.employer_name}</p>
            </div>
            <div className="flex items-center gap-2 flex-wrap justify-end max-w-[50%]">
              <button
                onClick={() => handleGenerateRoadmap(selectedItem.job_id)}
                disabled={generatingRoadmap === selectedItem.job_id}
                className="inline-flex items-center rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-indigo-700 transition shadow-sm disabled:opacity-50"
              >
                {generatingRoadmap === selectedItem.job_id ? <Loader2 className="mr-1.5 h-3 w-3 animate-spin" /> : <Map className="mr-1.5 h-3 w-3" />}
                Roadmap
              </button>
              <button
                onClick={() => handleGenerateLetter(selectedItem.job_id)}
                disabled={generatingLetter === selectedItem.job_id}
                className="inline-flex items-center rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-indigo-700 transition shadow-sm disabled:opacity-50"
              >
                {generatingLetter === selectedItem.job_id ? <Loader2 className="mr-1.5 h-3 w-3 animate-spin" /> : <FileSignature className="mr-1.5 h-3 w-3" />}
                Cover Letter
              </button>
              <button
                onClick={() => handleSaveJob(selectedItem.job_id)}
                disabled={savingJob === selectedItem.job_id}
                className="inline-flex items-center rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-emerald-700 transition shadow-sm disabled:opacity-50"
              >
                {savingJob === selectedItem.job_id ? <Loader2 className="mr-1.5 h-3 w-3 animate-spin" /> : <Bookmark className="mr-1.5 h-3 w-3" />}
                Save
              </button>
              <Link
                href={`/dashboard/agent?job_id=${selectedItem.job_id}`}
                className="inline-flex items-center rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-blue-700 transition shadow-sm"
              >
                <MessageSquare className="mr-1.5 h-3 w-3" /> Ask AI Agent
              </Link>
              <button 
                onClick={() => setSelectedItem(null)}
                className="p-1.5 text-slate-500 hover:text-red-600 hover:bg-slate-200 rounded-full transition-colors focus:outline-none"
              >
                <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
              </button>
            </div>
          </div>
          
          <div className="flex-1 overflow-y-auto p-6">
            <div className="mb-8 p-6 rounded-xl border-2 bg-gradient-to-br from-blue-50 to-indigo-50 border-blue-200 shadow-sm">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-extrabold uppercase tracking-wider text-blue-900">Fit Score</h3>
                <span className="px-4 py-1.5 bg-blue-700 text-white font-extrabold rounded-full text-sm shadow-sm">
                  {selectedItem.fit}/100
                </span>
              </div>
              <p className="text-slate-900 font-medium text-sm leading-relaxed">{selectedItem.reason}</p>
              {selectedItem.matched && selectedItem.matched.length > 0 && (
                <div className="mt-5 flex flex-wrap gap-2">
                  {selectedItem.matched.map((m: string, i: number) => (
                    <span key={i} className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-bold bg-green-200 text-green-900 border border-green-300">
                      ✓ {m}
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div className="prose prose-slate prose-sm max-w-none text-slate-800 font-medium whitespace-pre-wrap">
              {selectedItem.job.job_description}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
