import React from 'react';
import { TOOL_ICONS } from '../api.js';

export default function Header({ connected, llmAvailable, sidebarOpen, onToggleSidebar, analysis, agentSteps }) {
  return (
    <header className="app-header">
      <div className="header-left">
        <button className="sidebar-toggle" onClick={onToggleSidebar}>
          {sidebarOpen ? '◀' : '▶'}
        </button>
        <div className="logo">
          <span className="logo-icon">🤖</span>
          <span className="logo-text">CodeDebug Agent</span>
          <span className="version-badge">v2</span>
        </div>
      </div>
      <div className="header-center">
        {agentSteps.length > 0 && (
          <div className="agent-progress">
            {agentSteps.slice(-3).map((step, i) => (
              <span key={i} className="agent-step-pill">
                {TOOL_ICONS[step.tool] || '🔧'} {step.tool}
                {step.result && (step.result.success !== false ? ' ✓' : ' ✗')}
              </span>
            ))}
          </div>
        )}
      </div>
      <div className="header-right">
        <span className={`llm-indicator ${llmAvailable ? 'available' : ''}`}>
          {llmAvailable ? '🧠 LLM' : '⚙️ Rules'}
        </span>
        <span className={`connection-dot ${connected ? 'connected' : ''}`} />
      </div>
    </header>
  );
}
