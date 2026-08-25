import React, { useRef } from 'react';
import { LANG_COLORS } from '../api.js';

const LANGUAGES = [
  'auto', 'python', 'javascript', 'typescript', 'java', 'cpp', 'c',
  'go', 'rust', 'ruby', 'php', 'shell', 'sql', 'html', 'css', 'json', 'yaml',
];

export default function CodeEditor({
  code, setCode, language, setLanguage,
  fileName, setFileName, onAnalyze, onFileUpload, loading,
}) {
  const fileInputRef = useRef(null);
  const textareaRef = useRef(null);

  const handleDrop = (e) => {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (file) onFileUpload(file);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
  };

  const lineCount = code ? code.split('\n').length : 1;

  return (
    <div className="code-editor">
      <div className="editor-toolbar">
        <div className="editor-toolbar-left">
          <select
            className="lang-select"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
          >
            {LANGUAGES.map((l) => (
              <option key={l} value={l}>
                {l === 'auto' ? '🔍 Auto-detect' : l.charAt(0).toUpperCase() + l.slice(1)}
              </option>
            ))}
          </select>
          <input
            className="filename-input"
            value={fileName}
            onChange={(e) => setFileName(e.target.value)}
            placeholder="filename.ext"
          />
        </div>
        <div className="editor-toolbar-right">
          <button
            className="editor-btn upload-btn"
            onClick={() => fileInputRef.current?.click()}
          >
            📁 Upload
          </button>
          <input
            ref={fileInputRef}
            type="file"
            style={{ display: 'none' }}
            accept=".py,.js,.jsx,.ts,.tsx,.java,.cpp,.cc,.c,.h,.hpp,.go,.rs,.rb,.php,.sh,.sql,.html,.css,.json,.yaml,.yml,.md"
            onChange={(e) => {
              if (e.target.files[0]) {
                onFileUpload(e.target.files[0]);
                e.target.value = '';
              }
            }}
          />
          <button
            className="editor-btn analyze-btn"
            onClick={onAnalyze}
            disabled={!code.trim() || loading}
          >
            {loading ? '⏳ Analyzing...' : '▶ Analyze'}
          </button>
        </div>
      </div>
      <div
        className="editor-body"
        onDrop={handleDrop}
        onDragOver={handleDragOver}
      >
        <div className="line-numbers">
          {Array.from({ length: lineCount }, (_, i) => (
            <div key={i + 1} className="line-number">{i + 1}</div>
          ))}
        </div>
        <textarea
          ref={textareaRef}
          className="code-textarea"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          placeholder="Paste your code here, or drag & drop a file..."
          spellCheck={false}
        />
      </div>
      <div className="editor-statusbar">
        <span className="status-item">Lines: {lineCount}</span>
        <span className="status-item">Chars: {code.length}</span>
        <span className="status-item" style={{ color: language !== 'auto' ? (LANG_COLORS[language] || '#999') : '#999' }}>
          {language === 'auto' ? 'Auto-detect' : language.toUpperCase()}
        </span>
      </div>
    </div>
  );
}
