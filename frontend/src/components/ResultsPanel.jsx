import React, { useState } from 'react';
import { SEVERITY_COLORS, SEVERITY_BG } from '../api.js';

export default function ResultsPanel({ analysis, fixes, code, onApplyFix }) {
  const [activeTab, setActiveTab] = useState('issues');

  if (!analysis) {
    return (
      <div className="results-panel empty">
        <div className="results-placeholder">
          <div className="placeholder-icon">🔍</div>
          <p>Paste code and click <strong>Analyze</strong> to see results</p>
        </div>
      </div>
    );
  }

  const tabs = [
    { id: 'issues', label: `Issues (${analysis.total_issues})` },
    { id: 'fixes', label: `Fixes (${fixes.length})` },
    { id: 'stats', label: 'Stats' },
  ];

  return (
    <div className="results-panel">
      <div className="results-tabs">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="results-content">
        {activeTab === 'issues' && (
          <div className="issues-list">
            {analysis.issues.length === 0 ? (
              <div className="no-issues">
                <span className="no-issues-icon">✅</span>
                <p>No issues found! Code looks clean.</p>
              </div>
            ) : (
              analysis.issues.map((issue, i) => (
                <div
                  key={issue.id || i}
                  className="issue-card"
                  style={{
                    borderLeftColor: SEVERITY_COLORS[issue.severity] || '#999',
                    backgroundColor: SEVERITY_BG[issue.severity] || '#fafafa',
                  }}
                >
                  <div className="issue-header">
                    <span
                      className="severity-badge"
                      style={{ backgroundColor: SEVERITY_COLORS[issue.severity] || '#999' }}
                    >
                      {issue.severity.toUpperCase()}
                    </span>
                    <span className="issue-code">{issue.code}</span>
                    <span className="issue-location">
                      Line {issue.line}{issue.column ? `:${issue.column}` : ''}
                    </span>
                  </div>
                  <p className="issue-message">{issue.message}</p>
                  {issue.suggestion && (
                    <p className="issue-suggestion">💡 {issue.suggestion}</p>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {activeTab === 'fixes' && (
          <div className="fixes-list">
            {fixes.length === 0 ? (
              <div className="no-issues">
                <span className="no-issues-icon">🔧</span>
                <p>No auto-fixable issues found.</p>
              </div>
            ) : (
              fixes.map((fix, i) => (
                <div key={i} className="fix-card">
                  <div className="fix-header">
                    <span className="fix-line">Line {fix.line}</span>
                    <span
                      className="severity-badge"
                      style={{ backgroundColor: SEVERITY_COLORS[fix.severity] || '#999' }}
                    >
                      {fix.severity}
                    </span>
                  </div>
                  <p className="fix-message">{fix.message}</p>
                  <pre className="fix-diff">{fix.diff}</pre>
                  <button
                    className="fix-apply-btn"
                    onClick={() => onApplyFix(fix)}
                  >
                    Apply Fix
                  </button>
                </div>
              ))
            )}
          </div>
        )}

        {activeTab === 'stats' && (
          <div className="stats-panel">
            <div className="stat-grid">
              <div className="stat-card">
                <div className="stat-value" style={{ color: SEVERITY_COLORS.error }}>
                  {analysis.error_count}
                </div>
                <div className="stat-label">Errors</div>
              </div>
              <div className="stat-card">
                <div className="stat-value" style={{ color: SEVERITY_COLORS.warning }}>
                  {analysis.warning_count}
                </div>
                <div className="stat-label">Warnings</div>
              </div>
              <div className="stat-card">
                <div className="stat-value" style={{ color: SEVERITY_COLORS.info }}>
                  {analysis.info_count}
                </div>
                <div className="stat-label">Info</div>
              </div>
              <div className="stat-card">
                <div className="stat-value" style={{ color: analysis.style_score >= 70 ? '#22c55e' : '#ef4444' }}>
                  {analysis.style_score.toFixed(0)}
                </div>
                <div className="stat-label">Style Score</div>
              </div>
            </div>
            <div className="stat-detail">
              <div className="stat-row">
                <span className="stat-key">Language</span>
                <span className="stat-val">{analysis.language}</span>
              </div>
              <div className="stat-row">
                <span className="stat-key">Analyzer</span>
                <span className="stat-val">{analysis.analyzer_used}</span>
              </div>
              <div className="stat-row">
                <span className="stat-key">Complexity</span>
                <span className="stat-val">{analysis.complexity_score}</span>
              </div>
              <div className="stat-row">
                <span className="stat-key">Analysis Time</span>
                <span className="stat-val">{analysis.execution_time_ms}ms</span>
              </div>
            </div>
            {analysis.suggestions && analysis.suggestions.length > 0 && (
              <div className="suggestions-section">
                <h4>Recommendations</h4>
                {analysis.suggestions.map((s, i) => (
                  <div key={i} className="suggestion-item">• {s}</div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
