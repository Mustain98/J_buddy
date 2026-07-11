import { useState, useEffect } from 'react';
import api from '@/lib/api';
import { Loader2, Bookmark, MessageSquare, Map, FileSignature, X, Briefcase, MapPin, Building, ChevronRight } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import clsx from 'clsx';

interface JobDetailModalProps {
  jobId: string;
  onClose: () => void;
}

export default function JobDetailModal({ jobId, onClose }: JobDetailModalProps) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  
  const [savingJob, setSavingJob] = useState<boolean>(false);
  const [generatingRoadmap, setGeneratingRoadmap] = useState<boolean>(false);
  const [generatingLetter, setGeneratingLetter] = useState<boolean>(false);
  
  const router = useRouter();

  useEffect(() => {
    const fetchJob = async () => {
      try {
        const res = await api.get(`/jobs/${jobId}`);
        setData(res.data);
      } catch (err) {
        console.error('Failed to load job details', err);
      } finally {
        setLoading(false);
      }
    };
    fetchJob();
  }, [jobId]);

  const handleSaveJob = async () => {
    setSavingJob(true);
    try {
      await api.post('/board/jobs', { job_id: jobId });
      alert('Job saved to your board!');
    } catch (err: any) {
      if (err.response?.status === 409) {
        alert('Job is already on your board');
      } else {
        alert('Failed to save job');
      }
    } finally {
      setSavingJob(false);
    }
  };

  const handleGenerateRoadmap = async () => {
    setGeneratingRoadmap(true);
    try {
      const res = await api.post('/agent/roadmaps/generate', { job_id: jobId });
      router.push(`/dashboard/roadmaps/${res.data.id}`);
    } catch (err) {
      console.error(err);
      alert('Failed to generate roadmap');
    } finally {
      setGeneratingRoadmap(false);
    }
  };

  const handleGenerateLetter = async () => {
    setGeneratingLetter(true);
    try {
      const res = await api.post('/agent/cover-letters/generate', { job_id: jobId });
      router.push(`/dashboard/cover-letters/${res.data.id}`);
    } catch (err) {
      console.error(err);
      alert('Failed to generate cover letter');
    } finally {
      setGeneratingLetter(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in duration-200">
      <div className="bg-white rounded-2xl shadow-2xl border-2 border-slate-200 w-full max-w-4xl max-h-[90vh] overflow-hidden flex flex-col">
        
        <div className="flex items-center justify-between p-6 border-b-2 border-slate-200 bg-slate-50 shrink-0">
          <div className="flex items-center space-x-3">
            <div className="bg-indigo-600 text-white p-2 rounded-lg shadow-sm">
              <Briefcase className="h-6 w-6" />
            </div>
            <h2 className="text-2xl font-extrabold text-black">Job Details</h2>
          </div>
          <button 
            onClick={onClose}
            className="text-slate-400 hover:text-slate-700 bg-white rounded-full p-2 border border-slate-200 shadow-sm transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {loading ? (
          <div className="flex-1 flex items-center justify-center p-12">
            <Loader2 className="h-12 w-12 animate-spin text-indigo-600" />
          </div>
        ) : !data ? (
          <div className="flex-1 flex flex-col items-center justify-center p-12 text-slate-500">
            <Briefcase className="h-16 w-16 mb-4 text-slate-300" />
            <p className="font-bold text-lg">Failed to load job details.</p>
          </div>
        ) : (
          <div className="flex-1 overflow-y-auto flex flex-col md:flex-row relative">
            
            {/* Main Job Content */}
            <div className="flex-1 p-8 overflow-y-auto">
              <h1 className="text-3xl font-extrabold text-black mb-3">{data.job.job_title}</h1>
              
              <div className="flex flex-wrap items-center gap-4 text-slate-700 font-bold mb-8">
                <span className="flex items-center bg-slate-100 px-3 py-1.5 rounded-lg border border-slate-200">
                  <Building className="mr-2 h-4 w-4 text-slate-500" /> {data.job.employer_name}
                </span>
                <span className="flex items-center bg-slate-100 px-3 py-1.5 rounded-lg border border-slate-200">
                  <MapPin className="mr-2 h-4 w-4 text-slate-500" /> {data.job.job_location || 'Remote'}
                </span>
              </div>

              {data.fit && (
                <div className="mb-8 p-6 rounded-2xl border-2 bg-gradient-to-br from-indigo-50 to-blue-50 border-indigo-200 shadow-sm">
                  <div className="flex items-center justify-between mb-4">
                    <h3 className="text-sm font-extrabold uppercase tracking-wider text-indigo-900">AI Fit Score</h3>
                    <span className="px-4 py-1.5 bg-indigo-700 text-white font-extrabold rounded-full text-sm shadow-sm">
                      {data.fit}/100
                    </span>
                  </div>
                  <p className="text-slate-700 text-sm leading-relaxed font-medium">{data.reason}</p>
                  {data.matched && data.matched.length > 0 && (
                    <div className="mt-4 flex flex-wrap gap-2">
                      {data.matched.map((m: string, i: number) => (
                        <span key={i} className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">
                          ✓ {m}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <div className="prose prose-sm sm:prose-base max-w-none text-slate-800 whitespace-pre-wrap font-medium">
                {data.job.job_description}
              </div>
            </div>

            {/* Sticky Actions Sidebar */}
            <div className="w-full md:w-80 bg-slate-50 border-l-2 border-slate-200 p-6 flex flex-col gap-4 shrink-0">
              <h3 className="text-sm font-extrabold uppercase tracking-wider text-slate-500 mb-2">Actions</h3>
              
              <button
                onClick={handleGenerateRoadmap}
                disabled={generatingRoadmap}
                className="w-full flex items-center justify-between rounded-xl bg-indigo-600 p-4 text-white hover:bg-indigo-700 transition shadow-sm border border-indigo-700 disabled:opacity-50 group"
              >
                <div className="flex items-center font-extrabold text-sm">
                  {generatingRoadmap ? <Loader2 className="mr-3 h-5 w-5 animate-spin" /> : <Map className="mr-3 h-5 w-5 text-indigo-200" />}
                  Generate Roadmap
                </div>
                <ChevronRight className="h-5 w-5 text-indigo-300 group-hover:text-white transition-colors" />
              </button>

              <button
                onClick={handleGenerateLetter}
                disabled={generatingLetter}
                className="w-full flex items-center justify-between rounded-xl bg-indigo-600 p-4 text-white hover:bg-indigo-700 transition shadow-sm border border-indigo-700 disabled:opacity-50 group"
              >
                <div className="flex items-center font-extrabold text-sm">
                  {generatingLetter ? <Loader2 className="mr-3 h-5 w-5 animate-spin" /> : <FileSignature className="mr-3 h-5 w-5 text-indigo-200" />}
                  Draft Cover Letter
                </div>
                <ChevronRight className="h-5 w-5 text-indigo-300 group-hover:text-white transition-colors" />
              </button>

              <button
                onClick={handleSaveJob}
                disabled={savingJob}
                className="w-full flex items-center justify-between rounded-xl bg-emerald-600 p-4 text-white hover:bg-emerald-700 transition shadow-sm border border-emerald-700 disabled:opacity-50 group"
              >
                <div className="flex items-center font-extrabold text-sm">
                  {savingJob ? <Loader2 className="mr-3 h-5 w-5 animate-spin" /> : <Bookmark className="mr-3 h-5 w-5 text-emerald-200" />}
                  Save to Board
                </div>
                <ChevronRight className="h-5 w-5 text-emerald-300 group-hover:text-white transition-colors" />
              </button>

              <Link
                href={`/dashboard/agent?job_id=${jobId}`}
                className="w-full flex items-center justify-between rounded-xl bg-blue-600 p-4 text-white hover:bg-blue-700 transition shadow-sm border border-blue-700 group"
              >
                <div className="flex items-center font-extrabold text-sm">
                  <MessageSquare className="mr-3 h-5 w-5 text-blue-200" />
                  Ask AI Agent
                </div>
                <ChevronRight className="h-5 w-5 text-blue-300 group-hover:text-white transition-colors" />
              </Link>
              
              {data.job.job_apply_link && (
                <a
                  href={data.job.job_apply_link}
                  target="_blank"
                  rel="noreferrer"
                  className="w-full mt-4 flex items-center justify-center rounded-xl bg-white p-4 text-indigo-700 hover:bg-indigo-50 transition shadow-sm border-2 border-indigo-200 font-extrabold text-sm"
                >
                  Open Application Link
                </a>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
