'use client';

import { useState, useRef, useEffect, Suspense } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import api from '@/lib/api';
import { Send, Loader2, Bot, Plus, MessageSquare, Briefcase } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import clsx from 'clsx';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
}

interface Conversation {
  id: string;
  title: string;
  job_id?: string;
  updated_at: string;
}

function AgentChatContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  
  const initialJobId = searchParams?.get('job_id') || null;

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);
  
  const [activeJobId, setActiveJobId] = useState<string | null>(initialJobId);
  const [conversationId, setConversationId] = useState<string | null>(null);
  
  const endOfMessagesRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    endOfMessagesRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const fetchConversations = async () => {
    try {
      const res = await api.get('/agent/conversations');
      setConversations(res.data);
    } catch (err) {
      console.error('Failed to load conversations', err);
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    fetchConversations();
  }, []);

  // When clicking a past conversation
  const loadConversation = async (id: string, jobId?: string) => {
    setLoading(true);
    try {
      const res = await api.get(`/agent/conversations/${id}`);
      setConversationId(id);
      setActiveJobId(jobId || null);
      
      const loadedMessages = res.data.map((m: any) => ({
        id: m.id,
        role: m.role,
        content: m.content
      }));
      setMessages(loadedMessages);
      
      // Update URL without reloading to clear the old job_id if necessary
      router.replace('/dashboard/agent', { scroll: false });
    } catch (err) {
      console.error('Failed to load conversation messages', err);
    } finally {
      setLoading(false);
    }
  };

  const startNewChat = () => {
    setConversationId(null);
    setMessages([]);
    setActiveJobId(initialJobId);
    if (initialJobId) {
      router.replace(`/dashboard/agent?job_id=${initialJobId}`, { scroll: false });
    } else {
      router.replace('/dashboard/agent', { scroll: false });
    }
  };

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMessage: Message = { id: Date.now().toString(), role: 'user', content: input };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setLoading(true);

    try {
      const payload: any = {
        message: userMessage.content,
        new_conversation: !conversationId
      };
      
      if (conversationId) {
        payload.conversation_id = conversationId;
      }
      if (activeJobId) {
        payload.job_id = activeJobId;
      }
      
      const res = await api.post('/agent/chat', payload);
      
      let isNew = false;
      if (!conversationId && res.data.conversation_id) {
        setConversationId(res.data.conversation_id);
        isNew = true;
      }

      const agentMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: res.data.reply
      };

      setMessages((prev) => [...prev, agentMessage]);
      
      if (isNew) {
        fetchConversations(); // refresh the sidebar list
      }
    } catch (err: any) {
      console.error(err);
      setMessages((prev) => [
        ...prev,
        { id: Date.now().toString(), role: 'assistant', content: 'Sorry, I encountered an error. Please try again.' }
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] rounded-2xl bg-white shadow-xl border-2 border-slate-200 overflow-hidden">
      
      {/* Sidebar: Chat History */}
      <div className="w-80 flex flex-col border-r-2 border-slate-200 bg-slate-50 shrink-0">
        <div className="p-4 border-b-2 border-slate-200 bg-white">
          <button
            onClick={startNewChat}
            className="w-full flex items-center justify-center rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-extrabold text-white shadow-sm transition hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <Plus className="mr-2 h-5 w-5" /> New Chat
          </button>
        </div>
        
        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          <div className="px-3 py-2 text-xs font-extrabold text-slate-500 uppercase tracking-widest">
            Recent Conversations
          </div>
          
          {loadingHistory ? (
            <div className="flex justify-center p-4"><Loader2 className="h-5 w-5 animate-spin text-slate-400" /></div>
          ) : conversations.length === 0 ? (
            <p className="px-3 py-4 text-sm font-medium text-slate-500 text-center">No history yet.</p>
          ) : (
            conversations.map((conv) => (
              <button
                key={conv.id}
                onClick={() => loadConversation(conv.id, conv.job_id)}
                className={clsx(
                  "w-full flex flex-col text-left rounded-xl px-4 py-3 transition-colors duration-200 border-2",
                  conversationId === conv.id 
                    ? "bg-blue-50 border-blue-400 shadow-sm" 
                    : "bg-white border-transparent hover:border-slate-300 hover:bg-slate-100 shadow-sm"
                )}
              >
                <span className="text-sm font-bold text-black truncate w-full flex items-center">
                  <MessageSquare className="mr-2 h-4 w-4 text-blue-500 shrink-0" />
                  {conv.title || "New Conversation"}
                </span>
                {conv.job_id && (
                  <span className="mt-1 flex items-center text-xs font-bold text-slate-600">
                    <Briefcase className="mr-1 h-3 w-3" /> Job: {conv.job_id.slice(0,6).toUpperCase()}
                  </span>
                )}
              </button>
            ))
          )}
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col relative bg-white">
        
        {/* Header */}
        <div className="flex shrink-0 items-center justify-between border-b-2 border-slate-200 bg-white px-6 py-4 shadow-sm z-10">
          <div className="flex items-center">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100 text-blue-600 mr-4 border border-blue-200">
              <Bot className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-extrabold text-black">Career AI Agent</h2>
              <p className="text-xs font-bold text-slate-700 mt-0.5">Your personal career coach and strategist</p>
            </div>
          </div>
          
          {/* Active Job Context Badge */}
          {activeJobId && (
            <div className="flex items-center bg-indigo-50 border border-indigo-200 px-3 py-1.5 rounded-lg">
              <Briefcase className="mr-2 h-4 w-4 text-indigo-600" />
              <span className="text-xs font-extrabold text-indigo-900">
                Job Ref: {activeJobId.slice(0,8).toUpperCase()}
              </span>
            </div>
          )}
        </div>

        {/* Chat Messages */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-slate-600 animate-in fade-in duration-500">
              <Bot className="h-16 w-16 mb-6 text-slate-300" />
              <p className="font-extrabold text-lg text-black">How can I help your career today?</p>
              <p className="font-medium text-slate-700 mt-2 max-w-sm text-center">
                I can analyze your gap against a job, generate learning roadmaps, or draft cover letters.
              </p>
              {activeJobId && (
                <div className="mt-6 inline-flex items-center px-4 py-2 bg-indigo-50 border border-indigo-200 text-indigo-700 font-bold rounded-full text-sm">
                  <Briefcase className="mr-2 h-4 w-4" /> Ready to analyze Job {activeJobId.slice(0,6).toUpperCase()}
                </div>
              )}
            </div>
          ) : (
            messages.map((msg) => (
              <div key={msg.id} className={clsx("flex", msg.role === 'user' ? "justify-end" : "justify-start")}>
                <div className={clsx(
                  "flex max-w-[85%] rounded-2xl px-6 py-4 shadow-sm border-2",
                  msg.role === 'user' 
                    ? "bg-blue-600 text-white border-blue-600 rounded-tr-sm" 
                    : "bg-slate-50 text-black border-slate-200 rounded-tl-sm"
                )}>
                  {msg.role === 'assistant' && <Bot className="mr-3 h-6 w-6 shrink-0 mt-0.5 text-blue-500" />}
                  <div className="prose prose-sm max-w-none text-current marker:text-current prose-p:leading-relaxed prose-a:text-blue-500 font-medium">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {msg.content}
                    </ReactMarkdown>
                  </div>
                </div>
              </div>
            ))
          )}
          {loading && (
            <div className="flex justify-start">
              <div className="flex items-center space-x-2 bg-slate-50 rounded-2xl rounded-tl-sm px-6 py-5 border-2 border-slate-200 shadow-sm">
                <div className="h-2.5 w-2.5 rounded-full bg-blue-500 animate-bounce [animation-delay:-0.3s]"></div>
                <div className="h-2.5 w-2.5 rounded-full bg-blue-500 animate-bounce [animation-delay:-0.15s]"></div>
                <div className="h-2.5 w-2.5 rounded-full bg-blue-500 animate-bounce"></div>
              </div>
            </div>
          )}
          <div ref={endOfMessagesRef} />
        </div>

        {/* Input Area */}
        <div className="border-t-2 border-slate-200 bg-slate-50 p-6 z-10">
          <form onSubmit={sendMessage} className="flex gap-4 max-w-4xl mx-auto">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask anything..."
              disabled={loading}
              className="flex-1 rounded-xl border-2 border-slate-400 bg-white text-black placeholder-slate-500 px-6 py-4 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 disabled:opacity-50 font-bold"
            />
            <button
              type="submit"
              disabled={!input.trim() || loading}
              className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-md transition hover:bg-blue-700 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2 hover:-translate-y-0.5"
            >
              {loading ? <Loader2 className="h-6 w-6 animate-spin" /> : <Send className="h-6 w-6 ml-0.5" />}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

export default function AgentChatPage() {
  return (
    <Suspense fallback={<div className="flex h-full items-center justify-center"><Loader2 className="h-10 w-10 animate-spin text-blue-600" /></div>}>
      <AgentChatContent />
    </Suspense>
  );
}
