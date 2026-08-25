import React from 'react';

export default function Header({ connected, sidebarOpen, onToggleSidebar, analysis }) {
  const issueCount = analysis ? analysis.total_issues : 0;
  const errorCount = analysis ? analysis.error_count : 0;

  return (
    <header className="app-header">
      <div className="header-left">
        <button className="sidebar-toggle" onClick={onToggleSidebar}>
          {sidebarOpen ? '◀' : '▶'}
        </button>
        <div className="logo">
          <span className="logo-icon">🐛</span>
          <span className="logo-text">CodeDebug Agent</span>
        </div>
      </div>
      <div className="header-center">
        {analysis && (
          <div className="header-stats">
            <span className="stat-pill error">{errorCount} errors</span>
            <span className="stat-pill warning">{analysis.warning_count} warnings</span>
            <span className="stat-pill info">{analysis.info_count} info</span>
            <span className="stat-pill score">Score: {analysis.style_score.toFixed(0)}/100</span>
          </div>
        )}
      </div>
      <div className="header-right">
        <span className={`connection-dot ${connected ? 'connected' : ''}`} />
        <span className="connection-text">{connected ? 'Live' : 'HTTP'}</span>
      </div>
    </header>
  );
}
