'use client';

import { useState, useEffect, useRef } from 'react';
import { UploadCloud, FileText, CheckCircle2, AlertCircle, Download, Loader2, BadgeCheck, Trash2, Files } from 'lucide-react';
import api from '@/lib/api';
import { useReactToPrint } from 'react-to-print';

function formatSize(bytes?: number | null) {
  if (!bytes) return '';
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function CVPage() {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<{ type: 'success' | 'error', text: string } | null>(null);
  const [parsedData, setParsedData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [cvs, setCvs] = useState<any[]>([]);
  const [busyCvId, setBusyCvId] = useState<string | null>(null);

  const printRef = useRef<HTMLDivElement>(null);

  const handlePrint = useReactToPrint({
    contentRef: printRef,
    documentTitle: 'My_Resume',
  });

  const fetchCV = async () => {
    try {
      const res = await api.get('/cv/my-cv');
      setParsedData(res.data);
    } catch (err) {
      setParsedData(null);
    } finally {
      setLoading(false);
    }
  };

  const fetchCVList = async () => {
    try {
      const res = await api.get('/cv/list');
      setCvs(res.data);
    } catch (err) {
      console.error('Failed to fetch CV list', err);
    }
  };

  useEffect(() => {
    fetchCV();
    fetchCVList();
  }, []);

  const selectCV = async (id: string) => {
    setBusyCvId(id);
    try {
      await api.post(`/cv/${id}/select`);
      await Promise.all([fetchCV(), fetchCVList()]);
    } catch (err) {
      console.error('Failed to switch CV', err);
      alert('Failed to switch current CV');
    } finally {
      setBusyCvId(null);
    }
  };

  const downloadCV = async (id: string) => {
    setBusyCvId(id);
    try {
      const res = await api.get(`/cv/${id}/download`);
      window.open(res.data.url, '_blank', 'noopener,noreferrer');
    } catch (err: any) {
      alert(err.response?.data?.detail || 'No stored file for this CV');
    } finally {
      setBusyCvId(null);
    }
  };

  const deleteCV = async (id: string) => {
    if (!window.confirm('Permanently delete this CV (including the stored file)?')) return;
    setBusyCvId(id);
    try {
      await api.delete(`/cv/${id}`);
      await Promise.all([fetchCV(), fetchCVList()]);
    } catch (err) {
      console.error('Failed to delete CV', err);
      alert('Failed to delete CV');
    } finally {
      setBusyCvId(null);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setFile(e.target.files[0]);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setMessage(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await api.post('/cv/upload-cv', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      setMessage({ type: 'success', text: 'CV uploaded and parsed successfully!' });
      setFile(null);
      // The new upload becomes the current CV — refresh both views from the server.
      await Promise.all([fetchCV(), fetchCVList()]);
    } catch (err: any) {
      setMessage({ type: 'error', text: err.response?.data?.detail || 'Failed to upload CV.' });
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="p-8 bg-white border-2 border-slate-200 shadow-md">
        <h1 className="text-2xl font-extrabold text-black">Resume & Background</h1>
        <p className="mt-1 text-sm font-bold text-slate-700">Upload your latest resume to get AI-powered job matching and analysis.</p>

        <div className="mt-8 border-2 border-dashed border-slate-400 rounded-xl p-8 text-center bg-slate-50">
          <UploadCloud className="mx-auto h-12 w-12 text-slate-600" />
          <div className="mt-4 flex text-sm leading-6 font-bold text-slate-800 justify-center">
            <label
              htmlFor="file-upload"
              className="relative cursor-pointer rounded-md bg-transparent font-extrabold text-blue-700 focus-within:outline-none focus-within:ring-2 focus-within:ring-blue-600 focus-within:ring-offset-2 hover:text-blue-600"
            >
              <span>Upload a file</span>
              <input id="file-upload" name="file-upload" type="file" className="sr-only" accept=".pdf,.docx" onChange={handleFileChange} />
            </label>
            <p className="pl-1">or drag and drop</p>
          </div>
          <p className="text-xs leading-5 font-bold text-slate-700">PDF or DOCX up to 5MB</p>
          
          {file && (
            <div className="mt-4 flex items-center justify-center text-sm font-extrabold text-black">
              <FileText className="mr-2 h-4 w-4 text-blue-600" />
              {file.name}
            </div>
          )}

          <div className="mt-6">
            <button
              onClick={handleUpload}
              disabled={!file || uploading}
              className="inline-flex items-center justify-center rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-extrabold text-white shadow-md transition hover:bg-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:opacity-50"
            >
              {uploading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
              {uploading ? 'Analyzing...' : 'Analyze CV'}
            </button>
          </div>
        </div>

        {message && (
          <div className={`mt-4 rounded-md p-4 flex items-center border-2 ${message.type === 'success' ? 'bg-green-50 text-green-900 border-green-200' : 'bg-red-50 text-red-900 border-red-200'}`}>
            {message.type === 'success' ? <CheckCircle2 className="mr-3 h-5 w-5 text-green-600" /> : <AlertCircle className="mr-3 h-5 w-5 text-red-600" />}
            <span className="text-sm font-bold">{message.text}</span>
          </div>
        )}
      </div>

      {cvs.length > 0 && (
        <div className="p-8 bg-white border-2 border-slate-200 shadow-md">
          <h2 className="text-xl font-extrabold text-black flex items-center">
            <Files className="mr-3 h-6 w-6 text-blue-700" /> Your CVs
          </h2>
          <p className="mt-1 text-sm font-bold text-slate-700">
            Choose which CV powers job matching, roadmaps, and cover letters.
          </p>
          <ul className="mt-6 space-y-3">
            {cvs.map((cv) => (
              <li
                key={cv.id}
                className={`flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border-2 px-5 py-4 transition-colors ${
                  cv.is_current ? 'border-blue-400 bg-blue-50' : 'border-slate-200 bg-slate-50'
                }`}
              >
                <div className="flex items-center flex-1 min-w-0">
                  <FileText className={`mr-3 h-6 w-6 shrink-0 ${cv.is_current ? 'text-blue-700' : 'text-slate-500'}`} />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-extrabold text-black truncate">
                        {cv.original_filename || cv.name || 'Untitled CV'}
                      </span>
                      {cv.is_current && (
                        <span className="inline-flex items-center rounded-full bg-blue-700 px-2.5 py-0.5 text-xs font-extrabold text-white shrink-0">
                          <BadgeCheck className="mr-1 h-3.5 w-3.5" /> Current
                        </span>
                      )}
                    </div>
                    <p className="text-xs font-bold text-slate-600 mt-0.5">
                      {cv.created_at ? new Date(cv.created_at).toLocaleDateString() : ''}
                      {cv.file_size ? ` · ${formatSize(cv.file_size)}` : ''}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {busyCvId === cv.id ? (
                    <Loader2 className="h-5 w-5 animate-spin text-blue-700" />
                  ) : (
                    <>
                      {!cv.is_current && (
                        <button
                          onClick={() => selectCV(cv.id)}
                          className="inline-flex items-center rounded-lg bg-blue-700 px-3 py-1.5 text-xs font-extrabold text-white shadow-sm hover:bg-blue-600 transition"
                        >
                          <BadgeCheck className="mr-1.5 h-4 w-4" /> Set Current
                        </button>
                      )}
                      <button
                        onClick={() => downloadCV(cv.id)}
                        className="inline-flex items-center rounded-lg border-2 border-slate-300 bg-white px-3 py-1.5 text-xs font-extrabold text-black hover:bg-slate-100 transition"
                        title="Download original file"
                      >
                        <Download className="mr-1.5 h-4 w-4" /> Download
                      </button>
                      <button
                        onClick={() => deleteCV(cv.id)}
                        className="inline-flex items-center rounded-lg border-2 border-red-200 bg-red-50 px-3 py-1.5 text-xs font-extrabold text-red-700 hover:bg-red-100 transition"
                        title="Delete CV"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {loading ? (
        <div className="flex justify-center p-8 text-slate-600">
          <Loader2 className="h-8 w-8 animate-spin" />
        </div>
      ) : parsedData ? (
        <div className="p-8 bg-white border-2 border-slate-200 shadow-md relative">
          <button 
            onClick={() => handlePrint()}
            className="absolute top-8 right-8 inline-flex items-center justify-center rounded-lg border-2 border-slate-300 bg-slate-100 px-4 py-2 text-sm font-extrabold text-black shadow-sm transition hover:bg-slate-200"
          >
            <Download className="mr-2 h-4 w-4" /> Download PDF
          </button>
          
          <h2 className="text-xl font-extrabold text-black mb-6">Parsed Profile</h2>

          {/* This wrapper is what gets printed */}
          <div ref={printRef} className="bg-white p-8 border-2 border-slate-300 rounded-xl max-w-4xl mx-auto shadow-sm print:shadow-none print:border-none print:p-0">
            
            {/* Header */}
            <div className="border-b-2 border-slate-300 pb-6 mb-6">
              <h1 className="text-4xl font-extrabold text-black tracking-tight">{parsedData.name || 'Your Resume'}</h1>
              <div className="text-slate-800 mt-3 text-sm max-w-2xl font-bold flex flex-wrap gap-4">
                {parsedData.email && <span>{parsedData.email}</span>}
                {parsedData.phone && <span>{parsedData.phone}</span>}
                {parsedData.location && <span>{parsedData.location}</span>}
              </div>
            </div>

            {/* Content sections */}
            <div className="space-y-8">
              
              {/* Skills */}
              {parsedData.skills && parsedData.skills.length > 0 && (
                <section>
                  <h3 className="text-sm font-extrabold text-black uppercase tracking-widest border-b-2 border-slate-200 pb-2 mb-4">Skills</h3>
                  <div className="flex flex-wrap gap-2">
                    {parsedData.skills.map((skill: string, idx: number) => (
                      <span key={idx} className="inline-flex items-center rounded-md bg-slate-200 px-3 py-1 text-sm font-bold text-black border border-slate-300 print:border print:border-slate-400">
                        {skill}
                      </span>
                    ))}
                  </div>
                </section>
              )}

              {/* Experience */}
              {parsedData.experience && parsedData.experience.length > 0 && (
                <section>
                  <h3 className="text-sm font-extrabold text-black uppercase tracking-widest border-b-2 border-slate-200 pb-2 mb-4">Experience</h3>
                  <div className="space-y-6">
                    {parsedData.experience.map((exp: any, idx: number) => (
                      <div key={idx} className="group">
                        <div className="flex justify-between items-baseline mb-1">
                          <h4 className="text-xl font-extrabold text-black">{exp.role}</h4>
                        </div>
                        <p className="text-blue-700 font-extrabold mb-2">{exp.organization}</p>
                        {exp.description && (
                          <p className="text-slate-800 font-medium text-sm leading-relaxed whitespace-pre-wrap">{exp.description}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}
              
              {/* Education */}
              {parsedData.education && parsedData.education.length > 0 && (
                <section>
                  <h3 className="text-sm font-extrabold text-black uppercase tracking-widest border-b-2 border-slate-200 pb-2 mb-4">Education</h3>
                  <div className="space-y-6">
                    {parsedData.education.map((edu: any, idx: number) => (
                      <div key={idx} className="group">
                        <div className="flex justify-between items-baseline mb-1">
                          <h4 className="text-lg font-extrabold text-black">{edu.degree}</h4>
                          <span className="text-sm font-bold text-slate-700">{edu.year}</span>
                        </div>
                        <p className="text-slate-800 font-bold mb-1">{edu.institution}</p>
                        {edu.gpa && (
                          <p className="text-slate-700 font-medium text-sm">GPA: {edu.gpa}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {/* Projects */}
              {parsedData.projects && parsedData.projects.length > 0 && (
                <section>
                  <h3 className="text-sm font-extrabold text-black uppercase tracking-widest border-b-2 border-slate-200 pb-2 mb-4">Projects</h3>
                  <div className="space-y-6">
                    {parsedData.projects.map((proj: any, idx: number) => (
                      <div key={idx} className="group">
                        <h4 className="text-lg font-extrabold text-black mb-1">{proj.name}</h4>
                        {proj.technology && (
                          <p className="text-blue-700 font-bold text-sm mb-2">{proj.technology}</p>
                        )}
                        {proj.description && (
                          <p className="text-slate-800 font-medium text-sm leading-relaxed whitespace-pre-wrap">{proj.description}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}

            </div>
          </div>
        </div>
      ) : (
        <div className="p-12 bg-white border-2 border-slate-200 shadow-md text-center flex flex-col items-center justify-center">
          <FileText className="h-12 w-12 text-slate-400 mb-4" />
          <p className="text-slate-700 font-bold text-lg">No CV uploaded yet.</p>
        </div>
      )}
    </div>
  );
}
