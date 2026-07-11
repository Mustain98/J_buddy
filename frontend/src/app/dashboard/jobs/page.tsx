'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import api from '@/lib/api';
import { Search, MapPin, Briefcase, ChevronRight, Loader2, MessageSquare, Bookmark, Map, FileSignature } from 'lucide-react';
import clsx from 'clsx';
import Link from 'next/link';

export default function JobsPage() {
  const [query, setQuery] = useState('');
  const [location, setLocation] = useState('');
  const [jobs, setJobs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  
  const [selectedJob, setSelectedJob] = useState<any | null>(null);
  const [jobFitData, setJobFitData] = useState<any | null>(null);
  const [jobFitLoading, setJobFitLoading] = useState(false);
  const [savingJob, setSavingJob] = useState<string | null>(null);
  const [generatingRoadmap, setGeneratingRoadmap] = useState<string | null>(null);
  const [generatingLetter, setGeneratingLetter] = useState<string | null>(null);
  
  const router = useRouter();

  const searchJobs = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setSelectedJob(null);
    setJobFitData(null);
    
    try {
      const payload: any = { query };
      if (location) payload.location = location;
      
      const res = await api.post('/jobs/get_live_jobs', payload);
      setJobs(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to fetch jobs.');
    } finally {
      setLoading(false);
    }
  };

  const fetchJobScore = async (job: any) => {
    setSelectedJob(job);
    setJobFitLoading(true);
    setJobFitData(null);
    try {
      const res = await api.get(`/jobs/${job.id}`);
      setJobFitData(res.data);
    } catch (err) {
      console.error('Failed to get fit score', err);
    } finally {
      setJobFitLoading(false);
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

  return (
    <div className="flex h-[calc(100vh-8rem)] gap-6">
      {/* Left side: Search & Feed */}
      <div className={clsx("flex flex-col transition-all duration-300", selectedJob ? "w-1/2" : "w-full max-w-4xl")}>
        
        <div className="rounded-2xl p-6 bg-white/80 backdrop-blur-xl border border-slate-300/60 shadow-[0_8px_30px_rgb(0,0,0,0.04)] mb-6 shrink-0">
          <h1 className="text-2xl font-bold text-black mb-4">Find Jobs</h1>
          <form onSubmit={searchJobs} className="flex gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-3 h-5 w-5 text-slate-600" />
              <input
                type="text"
                placeholder="Job title, keywords, or company"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                required
                className="w-full rounded-lg border border-slate-400 bg-white text-black placeholder-slate-400 pl-10 pr-3 py-2.5 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
            </div>
            <div className="relative w-64 hidden sm:block">
              <MapPin className="absolute left-3 top-3 h-5 w-5 text-slate-600" />
              <input
                type="text"
                placeholder="Location (optional)"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                className="w-full rounded-lg border border-slate-400 bg-white text-black placeholder-slate-400 pl-10 pr-3 py-2.5 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="flex items-center justify-center rounded-lg bg-blue-600 px-6 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-70"
            >
              {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : 'Search'}
            </button>
          </form>
          {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
        </div>

        <div className="flex-1 overflow-y-auto pr-2 pb-4 space-y-4">
          {error && <p className="text-center text-red-600 font-bold">{error}</p>}
          {jobs.length === 0 && !loading && !error && (
            <div className="text-center p-12 text-slate-700 bg-slate-100 rounded-xl border-2 border-dashed border-slate-400 font-medium">
              No jobs found. Try adjusting your search.
            </div>
          )}

          {jobs.map((job) => (
            <div
              key={job.id}
              onClick={() => fetchJobScore(job)}
              className={clsx(
                "group cursor-pointer rounded-xl border-2 p-5 transition-all relative overflow-hidden shrink-0",
                selectedJob?.id === job.id 
                  ? "border-blue-600 bg-blue-50 shadow-md ring-1 ring-blue-600" 
                  : "border-slate-300 bg-gradient-to-br from-slate-50 to-white hover:border-blue-400 hover:shadow-md"
              )}
            >
              <div className="flex justify-between items-start">
                <div>
                  <h3 className="text-lg font-bold text-black group-hover:text-blue-600 transition-colors">
                    {job.job_title}
                  </h3>
                  <div className="mt-2 flex items-center text-sm text-slate-700 space-x-4">
                    <span className="flex items-center"><Briefcase className="mr-1.5 h-4 w-4" /> {job.employer_name}</span>
                    <span className="flex items-center"><MapPin className="mr-1.5 h-4 w-4" /> {job.job_location || 'Remote'}</span>
                  </div>
                </div>
                <ChevronRight className={clsx("h-5 w-5 transition-colors", selectedJob?.id === job.id ? "text-blue-500" : "text-slate-300 group-hover:text-blue-400")} />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Right side: Job Details & Fit Score */}
      {selectedJob && (
        <div className="w-1/2 flex flex-col rounded-2xl bg-white shadow-xl border-2 border-slate-200 overflow-hidden shrink-0 animate-in slide-in-from-right-8 duration-300">
          <div className="p-6 border-b-2 border-slate-200 bg-slate-100 flex justify-between items-start">
            <div>
              <h2 className="text-2xl font-extrabold text-black">{selectedJob.job_title}</h2>
              <p className="text-slate-800 mt-2 font-bold text-lg">{selectedJob.employer_name}</p>
            </div>
            <div className="flex items-center gap-2 flex-wrap justify-end max-w-[50%]">
              <button
                onClick={() => handleGenerateRoadmap(selectedJob.id)}
                disabled={generatingRoadmap === selectedJob.id}
                className="inline-flex items-center rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-indigo-700 transition shadow-sm disabled:opacity-50"
              >
                {generatingRoadmap === selectedJob.id ? <Loader2 className="mr-1.5 h-3 w-3 animate-spin" /> : <Map className="mr-1.5 h-3 w-3" />}
                Roadmap
              </button>
              <button
                onClick={() => handleGenerateLetter(selectedJob.id)}
                disabled={generatingLetter === selectedJob.id}
                className="inline-flex items-center rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-indigo-700 transition shadow-sm disabled:opacity-50"
              >
                {generatingLetter === selectedJob.id ? <Loader2 className="mr-1.5 h-3 w-3 animate-spin" /> : <FileSignature className="mr-1.5 h-3 w-3" />}
                Cover Letter
              </button>
              <button
                onClick={() => handleSaveJob(selectedJob.id)}
                disabled={savingJob === selectedJob.id}
                className="inline-flex items-center rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-emerald-700 transition shadow-sm disabled:opacity-50"
              >
                {savingJob === selectedJob.id ? <Loader2 className="mr-1.5 h-3 w-3 animate-spin" /> : <Bookmark className="mr-1.5 h-3 w-3" />}
                Save
              </button>
              <Link
                href={`/dashboard/agent?job_id=${selectedJob.id}`}
                className="inline-flex items-center rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-blue-700 transition shadow-sm"
              >
                <MessageSquare className="mr-1.5 h-3 w-3" /> Ask AI Agent
              </Link>
              <button 
                onClick={() => setSelectedJob(null)}
                className="p-1.5 text-slate-500 hover:text-red-600 hover:bg-slate-200 rounded-full transition-colors focus:outline-none"
              >
                <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
              </button>
            </div>
          </div>
          
          <div className="flex-1 overflow-y-auto p-6">
            
            {jobFitLoading ? (
              <div className="flex justify-center p-12 text-blue-600">
                <Loader2 className="h-8 w-8 animate-spin" />
              </div>
            ) : jobFitData ? (
              <div className="mb-8 p-6 rounded-xl border-2 bg-gradient-to-br from-blue-50 to-indigo-50 border-blue-200 shadow-sm">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-sm font-extrabold uppercase tracking-wider text-blue-900">Fit Score</h3>
                  <span className="px-4 py-1.5 bg-blue-700 text-white font-extrabold rounded-full text-sm shadow-sm">
                    {jobFitData.fit}/100
                  </span>
                </div>
                <p className="text-slate-700 text-sm leading-relaxed">{jobFitData.reason}</p>
                {jobFitData.matched && jobFitData.matched.length > 0 && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {jobFitData.matched.map((m: string, i: number) => (
                      <span key={i} className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-800">
                        ✓ {m}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ) : null}

            <div className="prose prose-sm max-w-none text-slate-800 whitespace-pre-wrap">
              {selectedJob.job_description}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
