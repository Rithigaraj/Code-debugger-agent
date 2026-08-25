import React, { useState, useRef, useEffect, useCallback } from 'react';
import ChatPanel from './components/ChatPanel.jsx';
import CodeEditor from './components/CodeEditor.jsx';
import ResultsPanel from './components/ResultsPanel.jsx';
import Header from './components/Header.jsx';
import { api, createWebSocket } from './api.js';

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: `# Welcome to CodeDebug Agent

I can analyze and debug code in **17+ programming languages**.

**How to use:**
1. Paste code in the editor, or upload a file
2. Click **Analyze** or send a chat message
3. Review issues, severity ratings, and suggested fixes

**Supported languages:** Python, JavaScript, TypeScript, Java, C/C++, Go, Rust, Ruby, PHP, Shell, SQL, HTML, CSS, JSON, YAML`,
      timestamp: new Date().toISOString(),
    },
  ]);
  const [code, setCode] = useState('');
  const [language, setLanguage] = useState('auto');
  const [fileName, setFileName] = useState('');
  const [analysis, setAnalysis] = useState(null);
  const [fixes, setFixes] = useState([]);
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [connected, setConnected] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const wsRef = useRef(null);

  useEffect(() => {
    let ws;
    try {
      ws = createWebSocket();
      ws.onopen = () => setConnected(true);
      ws.onclose = () => setConnected(false);
      ws.onerror = () => setConnected(false);
      ws.onmessage = (evt) => {
        const data = JSON.parse(evt.data);
        if (data.type === 'result') {
          setAnalysis(data.data.analysis);
          setFixes(data.data.fixes || []);
          setLoading(false);
        } else if (data.type === 'chat_response') {
          setSessionId(data.data.session_id);
          setMessages((prev) => [
            ...prev,
            {
              role: 'assistant',
              content: data.data.reply,
              timestamp: new Date().toISOString(),
              analysis: data.data.analysis,
            },
          ]);
          if (data.data.analysis) {
            setAnalysis(data.data.analysis);
            setFixes(data.data.suggested_fixes || []);
          }
          setLoading(false);
        } else if (data.type === 'analyzing') {
          setLoading(true);
        }
      };
      wsRef.current = ws;
    } catch (e) {
      console.log('WebSocket not available, using HTTP fallback');
    }
    return () => { if (ws) ws.close(); };
  }, []);

  const handleAnalyze = useCallback(async () => {
    if (!code.trim()) return;
    setLoading(true);
    try {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({
          type: 'analyze',
          code,
          language,
          file_name: fileName || undefined,
        }));
      } else {
        const result = await api.analyze(code, language, fileName || undefined);
        setAnalysis(result);
        const fixResult = await api.chat('analyze', code, language, fileName, sessionId);
        setFixes(fixResult.suggested_fixes || []);
        setLoading(false);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Error: ${err.message}`, timestamp: new Date().toISOString() },
      ]);
      setLoading(false);
    }
  }, [code, language, fileName, sessionId]);

  const handleChat = useCallback(async (message) => {
    if (!message.trim()) return;
    setMessages((prev) => [...prev, { role: 'user', content: message, timestamp: new Date().toISOString() }]);
    setLoading(true);
    try {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({
          type: 'chat',
          message,
          code: code || undefined,
          language,
          file_name: fileName || undefined,
          session_id: sessionId,
        }));
      } else {
        const response = await api.chat(message, code, language, fileName, sessionId);
        setSessionId(response.session_id);
        setMessages((prev) => [
          ...prev,
          { role: 'assistant', content: response.reply, timestamp: new Date().toISOString(), analysis: response.analysis },
        ]);
        if (response.analysis) {
          setAnalysis(response.analysis);
          setFixes(response.suggested_fixes || []);
        }
        setLoading(false);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Error: ${err.message}`, timestamp: new Date().toISOString() },
      ]);
      setLoading(false);
    }
  }, [code, language, fileName, sessionId]);

  const handleFileUpload = useCallback(async (file) => {
    setLoading(true);
    try {
      const result = await api.uploadAndAnalyze(file);
      setCode(result.analysis.file_path ? '' : code);
      setLanguage(result.language);
      setFileName(result.file_name);
      setAnalysis(result.analysis);
      setFixes(result.fixes || []);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `Uploaded **${result.file_name}** (${result.language}). Analysis complete.`,
          timestamp: new Date().toISOString(),
        },
      ]);
      setLoading(false);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Upload error: ${err.message}`, timestamp: new Date().toISOString() },
      ]);
      setLoading(false);
    }
  }, [code]);

  return (
    <div className="app-container">
      <Header
        connected={connected}
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
        analysis={analysis}
      />
      <div className="app-body">
        <div className={`chat-section ${sidebarOpen ? 'expanded' : 'collapsed'}`}>
          <ChatPanel
            messages={messages}
            onSend={handleChat}
            loading={loading}
          />
        </div>
        <div className="editor-section">
          <CodeEditor
            code={code}
            setCode={setCode}
            language={language}
            setLanguage={setLanguage}
            fileName={fileName}
            setFileName={setFileName}
            onAnalyze={handleAnalyze}
            onFileUpload={handleFileUpload}
            loading={loading}
          />
          <ResultsPanel
            analysis={analysis}
            fixes={fixes}
            code={code}
            onApplyFix={(fix) => {
              const lines = code.split('\n');
              if (fix.line >= 1 && fix.line <= lines.length) {
                lines[fix.line - 1] = fix.diff;
                setCode(lines.join('\n'));
              }
            }}
          />
        </div>
      </div>
    </div>
  );
}
