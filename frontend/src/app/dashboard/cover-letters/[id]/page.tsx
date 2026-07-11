'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import api from '@/lib/api';
import { Loader2, ArrowLeft, Save, CheckCircle2, Copy, Trash2, Briefcase } from 'lucide-react';
import Link from 'next/link';
import JobDetailModal from '@/components/jobs/JobDetailModal';

export default function CoverLetterDetailPage() {
  const { id } = useParams();
  const router = useRouter();
  
  const [letter, setLetter] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  
  const [recipient, setRecipient] = useState('');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  
  const [viewingJob, setViewingJob] = useState<string | null>(null);

  useEffect(() => {
    const fetchLetter = async () => {
      try {
        const res = await api.get(`/agent/cover-letters/${id}`);
        setLetter(res.data);
        setRecipient(res.data.recipient || '');
        setSubject(res.data.subject || '');
        setBody(res.data.body || '');
      } catch (err) {
        console.error('Failed to load cover letter', err);
        router.push('/dashboard/cover-letters');
      } finally {
        setLoading(false);
      }
    };
    if (id) fetchLetter();
  }, [id, router]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.patch(`/agent/cover-letters/${id}`, {
        recipient,
        subject,
        body
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (err) {
      console.error('Failed to save cover letter', err);
    } finally {
      setSaving(false);
    }
  };

  const handleCopy = () => {
    const textToCopy = `To: ${recipient}\nSubject: ${subject}\n\n${body}`;
    navigator.clipboard.writeText(textToCopy);
    setCopied(true);
    setTimeout(() => setCopied(false), 3000);
  };

  const deleteCoverLetter = async () => {
    if (!window.confirm('Are you sure you want to permanently delete this cover letter?')) return;
    try {
      await api.delete(`/agent/cover-letters/${id}`);
      router.push('/dashboard/cover-letters');
    } catch (err) {
      console.error(err);
      alert('Failed to delete cover letter');
    }
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="h-10 w-10 animate-spin text-blue-500" />
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <Link href="/dashboard/cover-letters" className="inline-flex items-center text-sm font-medium text-slate-700 hover:text-blue-600 transition-colors">
          <ArrowLeft className="mr-2 h-4 w-4" /> Back to Cover Letters
        </Link>
        <div className="flex items-center gap-3">
          {letter?.job_id && (
            <button 
              onClick={() => setViewingJob(letter.job_id)}
              className="inline-flex items-center text-sm font-extrabold text-blue-700 hover:text-blue-800 transition-colors bg-blue-50 hover:bg-blue-100 px-3 py-1.5 rounded-lg border border-blue-200"
            >
              <Briefcase className="mr-2 h-4 w-4" /> View Job Details
            </button>
          )}
          <button 
            onClick={deleteCoverLetter}
            className="inline-flex items-center text-sm font-extrabold text-red-600 hover:text-red-700 transition-colors bg-red-50 hover:bg-red-100 px-3 py-1.5 rounded-lg border border-red-200"
          >
            <Trash2 className="mr-2 h-4 w-4" /> Delete Cover Letter
          </button>
        </div>
      </div>
      
      <div className="rounded-2xl p-8 bg-white/80 backdrop-blur-xl border border-slate-300/60 shadow-[0_8px_30px_rgb(0,0,0,0.04)]">
        <div className="flex items-center justify-between mb-8 pb-4 border-b border-slate-200">
          <h1 className="text-3xl font-bold text-black tracking-tight">Edit Cover Letter</h1>
          <div className="flex gap-3">
            <button
              onClick={handleCopy}
              className="inline-flex items-center rounded-lg bg-slate-100 px-4 py-2.5 text-sm font-bold text-slate-700 shadow-sm transition hover:bg-slate-200"
            >
              {copied ? <CheckCircle2 className="mr-2 h-4 w-4 text-green-500" /> : <Copy className="mr-2 h-4 w-4" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button
              onClick={handleSave}
              disabled={saving}
              className="inline-flex items-center rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-50"
            >
              {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : saved ? <CheckCircle2 className="mr-2 h-4 w-4" /> : <Save className="mr-2 h-4 w-4" />}
              {saved ? 'Saved!' : 'Save Changes'}
            </button>
          </div>
        </div>

        <div className="space-y-6">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Recipient</label>
            <input
              type="text"
              value={recipient}
              onChange={(e) => setRecipient(e.target.value)}
              className="w-full rounded-lg border border-slate-400 bg-white text-black placeholder-slate-400 px-4 py-2.5 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              placeholder="Hiring Manager"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Subject</label>
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="w-full rounded-lg border border-slate-400 bg-white text-black placeholder-slate-400 px-4 py-2.5 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              placeholder="Application for..."
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Letter Body</label>
            <textarea
              value={body}
              onChange={(e) => setBody(e.target.value)}
              rows={20}
              className="w-full rounded-lg border border-slate-400 bg-white text-black placeholder-slate-400 px-4 py-3 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 resize-y"
              placeholder="Dear Hiring Manager..."
            />
          </div>
        </div>
      </div>
      
      {viewingJob && <JobDetailModal jobId={viewingJob} onClose={() => setViewingJob(null)} />}
    </div>
  );
}
