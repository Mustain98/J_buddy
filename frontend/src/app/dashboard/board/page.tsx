'use client';

import { useState, useEffect } from 'react';
import api from '@/lib/api';
import { Loader2, ClipboardList, MapPin, Briefcase, Trash2, ExternalLink, FileText, Map, X } from 'lucide-react';
import clsx from 'clsx';
import Link from 'next/link';
import JobDetailModal from '@/components/jobs/JobDetailModal';

interface BoardItem {
  job_id: string;
  status: string;
  created_at: string;
  updated_at: string;
  job: any;
}

interface ArtifactModalData {
  jobId: string;
  roadmaps: any[];
  coverLetters: any[];
}

const COLUMNS = [
  { id: 'saved', label: 'Saved', color: 'border-blue-200 bg-blue-50', headerText: 'text-blue-900' },
  { id: 'applied', label: 'Applied', color: 'border-amber-200 bg-amber-50', headerText: 'text-amber-900' },
  { id: 'accepted', label: 'Accepted', color: 'border-emerald-200 bg-emerald-50', headerText: 'text-emerald-900' },
  { id: 'rejected', label: 'Rejected', color: 'border-red-200 bg-red-50', headerText: 'text-red-900' },
];

export default function BoardPage() {
  const [board, setBoard] = useState<Record<string, BoardItem[]>>({
    saved: [], applied: [], accepted: [], rejected: []
  });
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState<string | null>(null);

  // Artifact Deletion Modal State
  const [artifactModal, setArtifactModal] = useState<ArtifactModalData | null>(null);
  const [selectedArtifacts, setSelectedArtifacts] = useState<{type: 'roadmap' | 'cover_letter', id: string}[]>([]);
  const [deletingArtifacts, setDeletingArtifacts] = useState(false);
  const [viewingJob, setViewingJob] = useState<string | null>(null);

  useEffect(() => {
    fetchBoard();
  }, []);

  const fetchBoard = async () => {
    try {
      const res = await api.get('/board');
      setBoard(res.data);
    } catch (err) {
      console.error('Failed to load board', err);
    } finally {
      setLoading(false);
    }
  };

  const moveJob = async (jobId: string, newStatus: string) => {
    setUpdating(jobId);
    try {
      await api.patch(`/board/jobs/${jobId}`, { status: newStatus });
      await fetchBoard();
    } catch (err) {
      console.error('Failed to move job', err);
      alert('Failed to update job status.');
    } finally {
      setUpdating(null);
    }
  };

  const removeJob = async (jobId: string) => {
    if (!window.confirm('Are you sure you want to remove this job from your board?')) return;
    
    setUpdating(jobId);
    try {
      const res = await api.delete(`/board/jobs/${jobId}?delete_artifacts=false`);
      const { roadmaps, cover_letters } = res.data;
      
      if (roadmaps?.length > 0 || cover_letters?.length > 0) {
        setArtifactModal({ jobId, roadmaps, coverLetters: cover_letters });
        setSelectedArtifacts([]);
      }
      
      await fetchBoard();
    } catch (err) {
      console.error('Failed to remove job', err);
      alert('Failed to remove job.');
    } finally {
      setUpdating(null);
    }
  };

  const toggleArtifactSelection = (type: 'roadmap' | 'cover_letter', id: string) => {
    setSelectedArtifacts(prev => {
      const exists = prev.find(item => item.type === type && item.id === id);
      if (exists) {
        return prev.filter(item => !(item.type === type && item.id === id));
      }
      return [...prev, { type, id }];
    });
  };

  const handleDeleteSelectedArtifacts = async () => {
    if (selectedArtifacts.length === 0) {
      setArtifactModal(null);
      return;
    }
    
    setDeletingArtifacts(true);
    try {
      // Delete selected artifacts one by one
      for (const item of selectedArtifacts) {
        if (item.type === 'roadmap') {
          await api.delete(`/agent/roadmaps/${item.id}`);
        } else if (item.type === 'cover_letter') {
          await api.delete(`/agent/cover-letters/${item.id}`);
        }
      }
      alert('Selected documents deleted successfully.');
      setArtifactModal(null);
    } catch (err) {
      console.error('Failed to delete artifacts', err);
      alert('Failed to delete some documents.');
    } finally {
      setDeletingArtifacts(false);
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
    <div className="flex flex-col h-[calc(100vh-8rem)] relative">
      <div className="flex items-center justify-between rounded-2xl bg-white p-6 shadow-sm border-2 border-slate-200 mb-6 shrink-0">
        <div>
          <h1 className="text-3xl font-extrabold text-black flex items-center">
            <ClipboardList className="mr-3 h-8 w-8 text-blue-600" />
            Job Tracker
          </h1>
          <p className="mt-1 font-bold text-slate-700">
            Manage your applications and keep track of your career progress.
          </p>
        </div>
      </div>

      <div className="flex-1 flex gap-6 overflow-x-auto pb-4">
        {COLUMNS.map(col => (
          <div key={col.id} className="flex flex-col w-80 shrink-0 rounded-2xl border-2 p-4 bg-white/50 border-slate-200 shadow-sm relative">
            <div className="absolute inset-0 rounded-2xl -z-10 opacity-30 pointer-events-none" style={{ backgroundColor: col.color.split(' ')[1].replace('bg-', '') }}></div>
            <div className="flex items-center justify-between mb-4 px-2">
              <h2 className={clsx("text-lg font-extrabold uppercase tracking-wide", col.headerText)}>
                {col.label}
              </h2>
              <span className={clsx("font-extrabold text-sm px-2 py-1 rounded-md bg-white border shadow-sm", col.headerText)}>
                {board[col.id]?.length || 0}
              </span>
            </div>
            
            <div className="flex-1 overflow-y-auto space-y-4 pr-1">
              {board[col.id]?.map((item) => (
                <div key={item.job_id} className={clsx("bg-white rounded-xl border-2 border-slate-200 shadow-sm p-4 relative group", updating === item.job_id && "opacity-50")}>
                  {updating === item.job_id && (
                    <div className="absolute inset-0 flex items-center justify-center bg-white/50 z-10 rounded-xl">
                      <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
                    </div>
                  )}
                  
                  <div className="flex justify-between items-start mb-2">
                    <button 
                      onClick={() => setViewingJob(item.job_id)}
                      className="font-extrabold text-black hover:text-blue-600 line-clamp-2 text-sm leading-snug pr-6 text-left"
                    >
                      {item.job.job_title}
                    </button>
                    <button 
                      onClick={() => removeJob(item.job_id)}
                      className="absolute top-3 right-3 text-slate-400 hover:text-red-500 transition-colors bg-white rounded-full"
                      title="Remove from board"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  
                  <div className="flex items-center text-xs font-bold text-slate-600 mb-4">
                    <Briefcase className="mr-1 h-3 w-3" />
                    <span className="truncate">{item.job.employer_name}</span>
                  </div>
                  
                  <div className="flex flex-col gap-2 pt-3 border-t-2 border-slate-100 mt-auto">
                    <select
                      value={item.status}
                      onChange={(e) => moveJob(item.job_id, e.target.value)}
                      className="text-xs font-extrabold bg-slate-100 border border-slate-300 text-slate-700 rounded-lg px-2 py-1.5 focus:outline-none focus:border-blue-500 w-full"
                    >
                      <option value="saved">Saved</option>
                      <option value="applied">Applied</option>
                      <option value="accepted">Accepted</option>
                      <option value="rejected">Rejected</option>
                    </select>
                    
                    {item.job.job_apply_link && (
                      <a 
                        href={item.job.job_apply_link} 
                        target="_blank" 
                        rel="noreferrer"
                        className="text-xs font-extrabold flex items-center justify-center text-blue-700 bg-blue-50 border border-blue-200 rounded-lg px-2 py-1.5 hover:bg-blue-100 transition"
                      >
                        Apply Link <ExternalLink className="ml-1 h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              ))}
              
              {(!board[col.id] || board[col.id].length === 0) && (
                <div className="text-center p-6 border-2 border-dashed border-slate-300 rounded-xl bg-white/50">
                  <p className="text-sm font-bold text-slate-500">No jobs {col.label.toLowerCase()}</p>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Artifact Deletion Modal */}
      {artifactModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in duration-200">
          <div className="bg-white rounded-2xl shadow-2xl border-2 border-slate-200 w-full max-w-lg overflow-hidden flex flex-col max-h-[90vh]">
            <div className="flex items-center justify-between p-6 border-b-2 border-slate-200 bg-slate-50">
              <h2 className="text-xl font-extrabold text-black">Job Removed Successfully</h2>
              <button 
                onClick={() => setArtifactModal(null)}
                className="text-slate-400 hover:text-slate-700 bg-white rounded-full p-1"
                disabled={deletingArtifacts}
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            
            <div className="p-6 overflow-y-auto">
              <p className="text-sm font-bold text-slate-700 mb-4">
                We noticed you have generated documents associated with this job. Select any you wish to permanently delete. Unselected items will be kept in your account.
              </p>
              
              <div className="space-y-3">
                {artifactModal.roadmaps.map(rm => (
                  <label key={rm.id} className="flex items-start p-3 rounded-xl border-2 border-slate-200 hover:bg-slate-50 cursor-pointer transition-colors has-[:checked]:border-blue-500 has-[:checked]:bg-blue-50">
                    <input 
                      type="checkbox" 
                      className="mt-1 mr-3 h-4 w-4 text-blue-600 rounded border-slate-300 focus:ring-blue-500"
                      checked={selectedArtifacts.some(s => s.type === 'roadmap' && s.id === rm.id)}
                      onChange={() => toggleArtifactSelection('roadmap', rm.id)}
                      disabled={deletingArtifacts}
                    />
                    <div>
                      <div className="font-extrabold text-black text-sm flex items-center">
                        <Map className="h-4 w-4 mr-2 text-blue-600" /> Roadmap
                      </div>
                      <div className="text-xs text-slate-500 font-medium mt-1">Ref: {rm.id.slice(0, 8)}</div>
                    </div>
                  </label>
                ))}
                
                {artifactModal.coverLetters.map(cl => (
                  <label key={cl.id} className="flex items-start p-3 rounded-xl border-2 border-slate-200 hover:bg-slate-50 cursor-pointer transition-colors has-[:checked]:border-blue-500 has-[:checked]:bg-blue-50">
                    <input 
                      type="checkbox" 
                      className="mt-1 mr-3 h-4 w-4 text-blue-600 rounded border-slate-300 focus:ring-blue-500"
                      checked={selectedArtifacts.some(s => s.type === 'cover_letter' && s.id === cl.id)}
                      onChange={() => toggleArtifactSelection('cover_letter', cl.id)}
                      disabled={deletingArtifacts}
                    />
                    <div>
                      <div className="font-extrabold text-black text-sm flex items-center">
                        <FileText className="h-4 w-4 mr-2 text-blue-600" /> Cover Letter
                      </div>
                      <div className="text-xs text-slate-500 font-medium mt-1">Ref: {cl.id.slice(0, 8)}</div>
                    </div>
                  </label>
                ))}
              </div>
            </div>
            
            <div className="p-6 border-t-2 border-slate-200 bg-slate-50 flex justify-end gap-3 shrink-0">
              <button 
                onClick={() => setArtifactModal(null)}
                disabled={deletingArtifacts}
                className="px-4 py-2 font-bold text-slate-700 bg-white border-2 border-slate-300 rounded-xl hover:bg-slate-100 transition-colors disabled:opacity-50"
              >
                Keep All
              </button>
              <button 
                onClick={handleDeleteSelectedArtifacts}
                disabled={deletingArtifacts || selectedArtifacts.length === 0}
                className="px-4 py-2 font-bold text-white bg-red-600 border-2 border-red-700 rounded-xl hover:bg-red-700 transition-colors flex items-center disabled:opacity-50 disabled:bg-red-400 disabled:border-red-400"
              >
                {deletingArtifacts ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <Trash2 className="h-4 w-4 mr-2" />}
                Delete Selected
              </button>
            </div>
          </div>
        </div>
      )}

      {viewingJob && <JobDetailModal jobId={viewingJob} onClose={() => setViewingJob(null)} />}
    </div>
  );
}
