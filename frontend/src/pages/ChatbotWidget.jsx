import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  MessageSquare, X, Send, Bot, User, 
  ArrowRight, Shield, FileText 
} from 'lucide-react';
import { useAuth } from '../App';

export default function ChatbotWidget() {
  const { accessToken } = useAuth();
  const navigate = useNavigate();

  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([
    { 
      sender: 'bot', 
      text: "Welcome to the KSP Criminological Assistant. You can ask queries like:\n- 'Show cases solved by Ramesh'\n- 'what is Officer badge 4021 working on'\n- 'active cases for Satish'", 
      cases: [] 
    }
  ]);
  const [inputValue, setInputValue] = useState('');
  const [loading, setLoading] = useState(false);

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!inputValue.trim() || loading) return;

    const userText = inputValue;
    setInputValue('');
    setMessages(prev => [...prev, { sender: 'user', text: userText }]);
    setLoading(true);

    try {
      const res = await axios.post('/chatbot/query', 
        { query: userText },
        { headers: { Authorization: `Bearer ${accessToken}` } }
      );
      
      const { summary, cases } = res.data;
      
      setMessages(prev => [...prev, { 
        sender: 'bot', 
        text: summary, 
        cases: cases || [] 
      }]);
    } catch (err) {
      console.error(err);
      setMessages(prev => [...prev, { 
        sender: 'bot', 
        text: "System Error: Failed to complete intent query search. Please ensure the backend services are running." 
      }]);
    } finally {
      setLoading(false);
    }
  };

  // Parses basic bold markers like **text** into <strong> tags
  const renderFormattedText = (text) => {
    if (!text) return '';
    const parts = text.split(/(\*\*.*?\*\*)/g);
    return parts.map((part, index) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={index} className="text-white font-extrabold">{part.slice(2, -2)}</strong>;
      }
      return part;
    });
  };

  if (!accessToken) return null; // Only show for logged in users

  return (
    <div className="fixed bottom-6 right-6 z-50 font-sans">
      
      {/* Floating Toggle Bubble */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="h-14 w-14 rounded-full bg-blue-600 hover:bg-blue-500 text-white shadow-2xl flex items-center justify-center hover:scale-105 transition-all duration-200"
          title="Open KSP Criminological Assistant"
        >
          <MessageSquare className="h-6 w-6 animate-pulse" />
        </button>
      )}

      {/* Floating Chat Window */}
      {isOpen && (
        <div className="w-[360px] sm:w-[400px] h-[500px] rounded-3xl bg-slate-900 border border-slate-800 shadow-2xl overflow-hidden flex flex-col animate-fade-in relative">
          
          {/* Header */}
          <header className="px-5 py-4 border-b border-slate-800 bg-slate-950 flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <div className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse"></div>
              <div>
                <h4 className="text-xs font-extrabold text-white uppercase tracking-wider">KSP Chat Assistant</h4>
                <p className="text-[9px] text-slate-500 uppercase tracking-widest font-semibold">Intent Extractor Layer</p>
              </div>
            </div>
            <button
              onClick={() => setIsOpen(false)}
              className="p-1 rounded-lg bg-slate-900 hover:bg-slate-850 text-slate-400 hover:text-white transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          </header>

          {/* Messages Body */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-950/20">
            {messages.map((msg, idx) => (
              <div 
                key={idx} 
                className={`flex items-start space-x-2.5 ${msg.sender === 'user' ? 'flex-row-reverse space-x-reverse' : ''}`}
              >
                {/* Avatar Icon */}
                <div className={`h-8 w-8 rounded-full flex items-center justify-center shrink-0 ${
                  msg.sender === 'user' ? 'bg-slate-850 text-slate-300' : 'bg-blue-950 text-blue-400 border border-blue-900/40'
                }`}>
                  {msg.sender === 'user' ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
                </div>

                {/* Message Bubble */}
                <div className="space-y-2 max-w-[75%]">
                  <div className={`p-3.5 rounded-2xl text-xs leading-relaxed whitespace-pre-wrap ${
                    msg.sender === 'user' 
                      ? 'bg-blue-600 text-white rounded-tr-none' 
                      : 'bg-slate-900 text-slate-300 border border-slate-850 rounded-tl-none'
                  }`}>
                    {msg.sender === 'user' ? msg.text : renderFormattedText(msg.text)}
                  </div>

                  {/* Render Clickable Case Links below chat bubble */}
                  {msg.cases && msg.cases.length > 0 && (
                    <div className="space-y-1.5 pt-1">
                      <p className="text-[9px] font-bold text-slate-500 uppercase tracking-wider px-1">Case Dossier Links:</p>
                      <div className="space-y-1.5">
                        {msg.cases.map((fir) => (
                          <div
                            key={fir.id}
                            onClick={() => {
                              setIsOpen(false);
                              navigate(`/fir/${fir.id}`);
                            }}
                            className="p-2.5 bg-slate-950 hover:bg-slate-900 border border-slate-850 hover:border-blue-500/30 rounded-xl cursor-pointer transition-colors text-left flex items-center justify-between group"
                          >
                            <div>
                              <div className="flex items-center space-x-1.5">
                                <span className="font-extrabold text-white font-mono text-[10px] group-hover:text-blue-300 transition-colors">
                                  {fir.fir_no}
                                </span>
                                <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-[8px] font-bold text-slate-400">
                                  {fir.crime_type}
                                </span>
                              </div>
                              <p className="text-[9px] text-slate-500 capitalize mt-0.5">{fir.station}</p>
                            </div>
                            <ArrowRight className="h-3.5 w-3.5 text-slate-600 group-hover:text-blue-400 transition-colors" />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))}
            
            {loading && (
              <div className="flex items-start space-x-2.5">
                <div className="h-8 w-8 rounded-full bg-blue-950 text-blue-400 border border-blue-900/40 flex items-center justify-center shrink-0">
                  <Bot className="h-4 w-4" />
                </div>
                <div className="p-3 bg-slate-900 border border-slate-850 rounded-2xl rounded-tl-none flex space-x-1 items-center h-8">
                  <span className="h-1.5 w-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></span>
                  <span className="h-1.5 w-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></span>
                  <span className="h-1.5 w-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></span>
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </div>

          {/* Form Input Footer */}
          <form onSubmit={handleSend} className="p-3 border-t border-slate-800 bg-slate-950 flex items-center space-x-2 shrink-0">
            <input
              type="text"
              placeholder="Ask about Ramesh badge 4021..."
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              className="flex-1 bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-650 focus:outline-none focus:border-blue-500 transition-colors"
            />
            <button
              type="submit"
              disabled={!inputValue.trim() || loading}
              className="p-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-40 transition-colors"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>

        </div>
      )}
    </div>
  );
}
