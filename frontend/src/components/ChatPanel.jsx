import React, { useState, useRef, useEffect } from 'react';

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
      .replace(/^- (.+)$/gm, '<li class="msg-list-item">$1</li>')
      .replace(/(<li[^>]*>.*<\/li>\n?)+/gs, (match) => `<ul class="msg-list">${match}</ul>`)
      .replace(/\|(.+)\|/g, (match) => {
        const cells = match.split('|').filter(c => c.trim());
        if (cells.some(c => c.trim().match(/^[-:]+$/))) return '';
        return '<tr>' + cells.map(c => `<td>${c.trim()}</td>`).join('') + '</tr>';
      })
      .replace(/(<tr>.*<\/tr>\n?)+/gs, (match) => `<table class="msg-table">${match}</table>`)
      .replace(/\n\n/g, '<br/><br/>')
      .replace(/\n/g, '<br/>');
    return html;
  };

  return (
    <div className="chat-panel">
      <div className="chat-messages">
        {messages.map((msg, i) => (
          <div key={i} className={`chat-message ${msg.role}`}>
            <div className="message-avatar">
              {msg.role === 'user' ? '👤' : '🐛'}
            </div>
            <div
              className="message-content"
              dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.content) }}
            />
          </div>
        ))}
        {loading && (
          <div className="chat-message assistant">
            <div className="message-avatar">🐛</div>
            <div className="message-content thinking">
              <span className="dot-pulse"></span>
              <span>Analyzing code...</span>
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
          accept=".py,.js,.jsx,.ts,.tsx,.java,.cpp,.cc,.cxx,.c,.h,.hpp,.go,.rs,.rb,.php,.sh,.sql,.html,.css,.json,.yaml,.yml,.md"
          onChange={(e) => {
            const file = e.target.files[0];
            if (file) {
              const reader = new FileReader();
              reader.onload = () => {
                onSend(`Analyze this ${file.name}:\n\`\`\`\n${reader.result}\n\`\`\``);
              };
              reader.readAsText(file);
              e.target.value = '';
            }
          }}
        />
        <button
          type="button"
          className="chat-attach-btn"
          onClick={() => fileRef.current?.click()}
          title="Upload file"
        >
          📎
        </button>
        <textarea
          className="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Paste code or ask a question..."
          rows={2}
          disabled={loading}
        />
        <button
          type="submit"
          className="chat-send-btn"
          disabled={!input.trim() || loading}
        >
          {loading ? '⏳' : '▶'}
        </button>
      </form>
    </div>
  );
}
