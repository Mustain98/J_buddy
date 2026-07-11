import Link from 'next/link';
import { ArrowRight, Sparkles, Target, Briefcase, FileText } from 'lucide-react';

export default function LandingPage() {
  return (
    <div className="flex min-h-screen flex-col bg-slate-50 font-sans text-black">
      
      {/* Header */}
      <header className="sticky top-0 z-50 border-b border-slate-300 bg-white/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-6">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white">
              <Briefcase className="h-5 w-5" />
            </div>
            <span className="text-xl font-bold tracking-tight text-black">J_buddy</span>
          </div>
          <div className="flex items-center gap-4">
            <Link href="/login" className="text-sm font-bold text-slate-800 hover:text-black">
              Log in
            </Link>
            <Link href="/register" className="inline-flex items-center justify-center rounded-full bg-slate-900 px-4 py-2 text-sm font-bold text-white shadow-sm hover:bg-slate-800 transition">
              Sign up
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <main className="flex-1">
        <div className="relative isolate pt-14">
          <div className="absolute inset-x-0 -top-40 -z-10 transform-gpu overflow-hidden blur-3xl sm:-top-80" aria-hidden="true">
            <div className="relative left-[calc(50%-11rem)] aspect-[1155/678] w-[36.125rem] -translate-x-1/2 rotate-[30deg] bg-gradient-to-tr from-[#ff80b5] to-[#9089fc] opacity-30 sm:left-[calc(50%-30rem)] sm:w-[72.1875rem]" style={{ clipPath: "polygon(74.1% 44.1%, 100% 61.6%, 97.5% 26.9%, 85.5% 0.1%, 80.7% 2%, 72.5% 32.5%, 60.2% 62.4%, 52.4% 68.1%, 47.5% 58.3%, 45.2% 34.5%, 27.5% 76.7%, 0.1% 64.9%, 17.9% 100%, 27.6% 76.8%, 76.1% 97.7%, 74.1% 44.1%)" }}></div>
          </div>
          
          <div className="mx-auto max-w-7xl px-6 py-24 sm:py-32 lg:px-8">
            <div className="mx-auto max-w-2xl text-center animate-in fade-in slide-in-from-bottom-8 duration-1000">
              <div className="mb-8 flex justify-center">
                <div className="relative rounded-full px-3 py-1 text-sm leading-6 text-slate-800 ring-1 ring-slate-900/10 hover:ring-slate-900/20">
                  Announcing our new AI Career Agent.{' '}
                  <Link href="/register" className="font-bold text-blue-600"><span className="absolute inset-0" aria-hidden="true" />Try it now <span aria-hidden="true">&rarr;</span></Link>
                </div>
              </div>
              <h1 className="text-4xl font-bold tracking-tight text-black sm:text-6xl">
                Land your dream job with AI-powered precision.
              </h1>
              <p className="mt-6 text-lg leading-8 text-slate-800">
                J_buddy analyzes your CV, matches you with live jobs, and generates custom roadmaps and cover letters to guarantee your success.
              </p>
              <div className="mt-10 flex items-center justify-center gap-x-6">
                <Link href="/register" className="rounded-full bg-blue-600 px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-blue-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 transition">
                  Get started
                </Link>
                <Link href="/login" className="text-sm font-bold leading-6 text-black group">
                  Login to dashboard <ArrowRight className="inline h-4 w-4 ml-1 transition-transform group-hover:translate-x-1" />
                </Link>
              </div>
            </div>
            
            <div className="mx-auto mt-20 max-w-5xl animate-in fade-in slide-in-from-bottom-12 duration-1000 delay-300 fill-mode-both">
              <div className="grid grid-cols-1 gap-8 sm:grid-cols-3">
                <div className="flex flex-col items-center p-8 bg-white rounded-3xl shadow-xl shadow-slate-200/50 border border-slate-200 text-center transition hover:-translate-y-1">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-blue-50 text-blue-600 mb-6">
                    <FileText className="h-6 w-6" />
                  </div>
                  <h3 className="text-lg font-bold text-black">Smart CV Analysis</h3>
                  <p className="mt-2 text-sm text-slate-700">Upload your resume and let our AI extract skills, experience, and tailor your profile.</p>
                </div>
                <div className="flex flex-col items-center p-8 bg-white rounded-3xl shadow-xl shadow-slate-200/50 border border-slate-200 text-center transition hover:-translate-y-1">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-purple-50 text-purple-600 mb-6">
                    <Target className="h-6 w-6" />
                  </div>
                  <h3 className="text-lg font-bold text-black">Perfect Job Matching</h3>
                  <p className="mt-2 text-sm text-slate-700">We search live job boards and calculate a Fit Score for every position based on your CV.</p>
                </div>
                <div className="flex flex-col items-center p-8 bg-white rounded-3xl shadow-xl shadow-slate-200/50 border border-slate-200 text-center transition hover:-translate-y-1">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-600 mb-6">
                    <Sparkles className="h-6 w-6" />
                  </div>
                  <h3 className="text-lg font-bold text-black">AI Career Agent</h3>
                  <p className="mt-2 text-sm text-slate-700">Chat with our agent to get gap analysis, learning roadmaps, and custom cover letters.</p>
                </div>
              </div>
            </div>
          </div>
          
          <div className="absolute inset-x-0 top-[calc(100%-13rem)] -z-10 transform-gpu overflow-hidden blur-3xl sm:top-[calc(100%-30rem)]" aria-hidden="true">
            <div className="relative left-[calc(50%+3rem)] aspect-[1155/678] w-[36.125rem] -translate-x-1/2 bg-gradient-to-tr from-[#ff80b5] to-[#9089fc] opacity-30 sm:left-[calc(50%+36rem)] sm:w-[72.1875rem]" style={{ clipPath: "polygon(74.1% 44.1%, 100% 61.6%, 97.5% 26.9%, 85.5% 0.1%, 80.7% 2%, 72.5% 32.5%, 60.2% 62.4%, 52.4% 68.1%, 47.5% 58.3%, 45.2% 34.5%, 27.5% 76.7%, 0.1% 64.9%, 17.9% 100%, 27.6% 76.8%, 76.1% 97.7%, 74.1% 44.1%)" }}></div>
          </div>
        </div>
      </main>
      
    </div>
  );
}
