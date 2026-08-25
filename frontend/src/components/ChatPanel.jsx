import React, { useState, useRef, useEffect } from 'react';
import { TOOL_ICONS } from '../api.js';

export default function ChatPanel({ messages, onSend, loading }) {
  const [input, setInput] = useState('');
  const endRef = useRef(null);
  const fileRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;
    onSend(input);
    setInput('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const renderMarkdown = (text) => {
    let html = text
      .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre class="code-block"><code>$2</code></pre>')
      .replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>')
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/^### (.+)$/gm, '<h4 class="msg-heading">$1</h4>')
      .replace(/^## (.+)$/gm, '<h3 class="msg-heading">$1</h3>')
      .replace(/^# (.+)$/gm, '<h2 class="msg-heading">$1</h2>')
      .replace(/^- (.+)$/gm, '<li class="msg-list-item">$1</li>')
      .replace(/\n\n/g, '<br/><br/>')
      .replace(/\n/g, '<br/>');
    return html;
  };

  return (
    <div className="chat-panel">
      <div className="chat-messages">
        {messages.map((msg, i) => {
          if (msg.type === 'agent_steps') {
            return (
              <div key={i} className="agent-steps-container">
                {(msg.toolCalls || []).map((tc, j) => (
                  <div key={j} className="agent-tool-card">
                    <div className="tool-header">
                      <span className="tool-icon">{TOOL_ICONS[tc.tool] || '🔧'}</span>
                      <span className="tool-name">{tc.tool}</span>
                      <span className="tool-step">Step {tc.step}</span>
                    </div>
                    {tc.arguments && Object.keys(tc.arguments).length > 0 && (
                      <div className="tool-args">
                        <span className="tool-label">Input:</span>
                        <pre className="tool-code">
                          {JSON.stringify(tc.arguments, null, 2).slice(0, 500)}
                        </pre>
                      </div>
                    )}
                    {tc.result && (
                      <div className={`tool-result ${tc.result.success !== false ? 'success' : 'error'}`}>
                        <span className="tool-label">
                          Result: {tc.result.success !== false ? '✓ Success' : '✗ Error'}
                        </span>
                        {tc.result.issues && (
                          <span className="tool-finding">
                            Found {tc.result.issues.length} issues
                          </span>
                        )}
                        {tc.result.error && (
                          <span className="tool-error-msg">{tc.result.error}</span>
                        )}
                        {tc.result.stdout && (
                          <pre className="tool-code">{tc.result.stdout.slice(0, 300)}</pre>
                        )}
                      </div>
                    )}
                    {!tc.result && (
                      <div className="tool-pending">
                        <span className="dot-pulse"></span> Executing...
                      </div>
                    )}
                  </div>
                ))}
              </div>
            );
          }

          return (
            <div key={i} className={`chat-message ${msg.role}`}>
              <div className="message-avatar">
                {msg.role === 'user' ? '👤' : '🤖'}
              </div>
              <div className="message-body">
                <div
                  className="message-content"
                  dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.content) }}
                />
                {msg.metadata && (
                  <div className="message-meta">
                    {msg.metadata.steps > 0 && <span className="meta-pill">🔧 {msg.metadata.steps} tool calls</span>}
                    {msg.metadata.totalIssues > 0 && <span className="meta-pill">🐛 {msg.metadata.totalIssues} issues</span>}
                    {msg.metadata.fixesApplied > 0 && <span className="meta-pill">✅ {msg.metadata.fixesApplied} fixes</span>}
                  </div>
                )}
              </div>
            </div>
          );
        })}
        {loading && (
          <div className="chat-message assistant">
            <div className="message-avatar">🤖</div>
            <div className="message-content thinking">
              <span className="dot-pulse"></span>
              <span>Agent is thinking...</span>
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>
      <form className="chat-input-form" onSubmit={handleSubmit}>
        <input
          type="file"
          ref={fileRef}
          style={{ display: 'none' }}
          onChange={(e) => {
            if (e.target.files[0]) {
              const file = e.target.files[0];
              const reader = new FileReader();
              reader.onload = () => {
                setCode?.(reader.result);
                onSend(`Debug this file: ${file.name}\n\`\`\`\n${reader.result}\n\`\`\``);
              };
              reader.readAsText(file);
              e.target.value = '';
            }
          }}
        />
        <button type="button" className="chat-attach-btn" onClick={() => fileRef.current?.click()} title="Upload file">
          📎
        </button>
        <textarea
          className="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Describe your bug or paste code..."
          rows={2}
          disabled={loading}
        />
        <button type="submit" className="chat-send-btn" disabled={!input.trim() || loading}>
          {loading ? '⏳' : '▶'}
        </button>
      </form>
    </div>
  );
}
