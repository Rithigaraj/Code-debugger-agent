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
      content: `# CodeDebug Agent v2

I'm an **autonomous debugging agent** powered by AI reasoning.

**What I can do:**
- Think through problems step by step
- Use tools: analyze code, run linters, execute code, read/write files
- Find root causes, not just symptoms
- Apply fixes and verify they work
- Learn patterns from past debugging sessions

**How I work:**
1. You give me code or a bug description
2. I **think** about the problem
3. I **call tools** to investigate (you'll see each step)
4. I **observe** the results
5. I **adapt** and try the next best action
6. I give you the final answer with fixed code

Paste code or describe your bug to get started!`,
      timestamp: new Date().toISOString(),
    },
  ]);
  const [code, setCode] = useState('');
  const [language, setLanguage] = useState('auto');
  const [fileName, setFileName] = useState('');
  const [analysis, setAnalysis] = useState(null);
  const [agentSteps, setAgentSteps] = useState([]);
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [connected, setConnected] = useState(false);
  const [llmAvailable, setLlmAvailable] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const wsRef = useRef(null);

  useEffect(() => {
    api.health().then(h => {
      setLlmAvailable(h.llm_available);
      setConnected(true);
    }).catch(() => {});

    let ws;
    try {
      ws = createWebSocket();
      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        setConnected(false);
        setTimeout(() => {
          try { ws = createWebSocket(); } catch(e) {}
        }, 3000);
      };
      ws.onerror = () => setConnected(false);
      ws.onmessage = (evt) => {
        const event = JSON.parse(evt.data);
        handleAgentEvent(event);
      };
      wsRef.current = ws;
    } catch (e) {
      console.log('WebSocket not available, using HTTP');
    }
    return () => { if (ws) ws.close(); };
  }, []);

  const handleAgentEvent = useCallback((event) => {
    const { type, data } = event;

    if (type === 'status') {
      setLoading(true);
    } else if (type === 'step_start') {
      setMessages(prev => {
        const last = prev[prev.length - 1];
        if (last && last.type === 'agent_steps') {
          return [...prev.slice(0, -1), {
            ...last,
            steps: [...(last.steps || []), { step: data.step, max: data.max_steps }],
          }];
        }
        return [...prev, { role: 'assistant', type: 'agent_steps', steps: [{ step: data.step, max: data.max_steps }], timestamp: new Date().toISOString() }];
      });
    } else if (type === 'tool_call') {
      setAgentSteps(prev => [...prev, { ...data, result: null }]);
      setMessages(prev => {
        const last = prev[prev.length - 1];
        if (last && last.type === 'agent_steps') {
          return [...prev.slice(0, -1), {
            ...last,
            toolCalls: [...(last.toolCalls || []), data],
          }];
        }
        return [...prev, { role: 'assistant', type: 'agent_steps', toolCalls: [data], timestamp: new Date().toISOString() }];
      });
    } else if (type === 'tool_result') {
      setAgentSteps(prev => prev.map((s, i) => i === prev.length - 1 ? { ...s, result: data.result } : s));
      setMessages(prev => {
        const last = prev[prev.length - 1];
        if (last && last.type === 'agent_steps') {
          const toolCalls = [...(last.toolCalls || [])];
          const idx = toolCalls.findIndex(t => t.tool === data.tool && t.step === data.step);
          if (idx >= 0) toolCalls[idx] = { ...toolCalls[idx], result: data.result };
          return [...prev.slice(0, -1), { ...last, toolCalls }];
        }
        return prev;
      });
    } else if (type === 'analysis_result') {
      setAnalysis(data);
    } else if (type === 'final') {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.reply,
        timestamp: new Date().toISOString(),
        metadata: {
          steps: data.steps,
          totalIssues: data.total_issues,
          fixesApplied: data.fixes_applied,
        },
      }]);
      setLoading(false);
      setAgentSteps([]);
    }
  }, []);

  const handleSend = useCallback(async (message, attachCode = false) => {
    if (!message.trim()) return;

    setMessages(prev => [...prev, { role: 'user', content: message, timestamp: new Date().toISOString() }]);
    setLoading(true);
    setAgentSteps([]);

    const sendCode = attachCode && code ? code : undefined;
    const sendLang = attachCode && language !== 'auto' ? language : undefined;

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'chat',
        message,
        code: sendCode,
        language: sendLang || 'auto',
        file_name: fileName || undefined,
        session_id: sessionId,
      }));
    } else {
      try {
        const response = await api.chat(message, sendCode, sendLang || 'auto', fileName, sessionId);
        setSessionId(response.session_id);
        if (response.steps && response.steps.length > 0) {
          setMessages(prev => [...prev, {
            role: 'assistant',
            type: 'agent_steps',
            toolCalls: response.steps.map(s => ({
              step: s.step_number,
              tool: s.tool_name,
              arguments: s.tool_args,
              result: s.tool_result ? JSON.parse(s.tool_result) : null,
            })),
            timestamp: new Date().toISOString(),
          }]);
        }
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: response.reply,
          timestamp: new Date().toISOString(),
          metadata: { steps: response.steps?.length, totalIssues: response.total_issues, fixesApplied: response.fixes_applied },
        }]);
        setLoading(false);
      } catch (err) {
        setMessages(prev => [...prev, { role: 'assistant', content: `Error: ${err.message}`, timestamp: new Date().toISOString() }]);
        setLoading(false);
      }
    }
  }, [code, language, fileName, sessionId]);

  const handleAnalyze = useCallback(async () => {
    if (!code.trim()) return;
    handleSend(`Analyze this ${language !== 'auto' ? language : ''} code for bugs, security issues, and style problems:\n\`\`\`\n${code}\n\`\`\``, false);
  }, [code, language, handleSend]);

  const handleFileUpload = useCallback(async (file) => {
    setLoading(true);
    const reader = new FileReader();
    reader.onload = () => {
      const content = reader.result;
      setCode(content);
      setFileName(file.name);
      const ext = file.name.split('.').pop();
      const langMap = { py: 'python', js: 'javascript', ts: 'typescript', java: 'java', cpp: 'cpp', c: 'c', go: 'go', rs: 'rust', rb: 'ruby', php: 'php', sh: 'shell', sql: 'sql', html: 'html', css: 'css' };
      if (langMap[ext]) setLanguage(langMap[ext]);
      handleSend(`Debug this file: ${file.name}\n\`\`\`\n${content}\n\`\`\``, false);
    };
    reader.readAsText(file);
  }, [handleSend]);

  return (
    <div className="app-container">
      <Header
        connected={connected}
        llmAvailable={llmAvailable}
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
        analysis={analysis}
        agentSteps={agentSteps}
      />
      <div className="app-body">
        <div className={`chat-section ${sidebarOpen ? 'expanded' : 'collapsed'}`}>
          <ChatPanel
            messages={messages}
            onSend={handleSend}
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
            agentSteps={agentSteps}
            code={code}
          />
        </div>
      </div>
    </div>
  );
}
