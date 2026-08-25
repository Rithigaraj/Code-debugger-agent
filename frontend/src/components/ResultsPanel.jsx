import React, { useState } from 'react';
import { SEVERITY_COLORS, TOOL_ICONS } from '../api.js';

export default function ResultsPanel({ analysis, agentSteps, code }) {
  const [activeTab, setActiveTab] = useState('steps');

  const tabs = [
    { id: 'steps', label: `Agent Steps (${agentSteps.length})` },
    { id: 'issues', label: `Issues (${analysis?.issues?.length || 0})` },
    { id: 'tools', label: 'Tools' },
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
        {activeTab === 'steps' && (
          <div className="agent-steps-list">
            {agentSteps.length === 0 ? (
              <div className="no-issues">
                <span className="no-issues-icon">🤖</span>
                <p>Agent steps will appear here as the agent works</p>
                <p className="hint">Send a message with code to see the agent think, plan, and act</p>
              </div>
            ) : (
              agentSteps.map((step, i) => (
                <div key={i} className="agent-step-card">
                  <div className="step-header">
                    <span className="step-number">Step {step.step}</span>
                    <span className="step-tool">{TOOL_ICONS[step.tool] || '🔧'} {step.tool}</span>
                  </div>
                  <div className="step-args">
                    <pre>{JSON.stringify(step.arguments, null, 2).slice(0, 400)}</pre>
                  </div>
                  {step.result && (
                    <div className={`step-result ${step.result.success !== false ? 'success' : 'error'}`}>
                      {step.result.issues && (
                        <div>
                          <strong>{step.result.issues.length} issues found</strong>
                          {step.result.issues.slice(0, 3).map((issue, j) => (
                            <div key={j} className="step-finding">
                              <span style={{ color: SEVERITY_COLORS[issue.severity] }}>
                                [{issue.severity?.toUpperCase()}]
                              </span>
                              {' '}Line {issue.line}: {issue.message}
                            </div>
                          ))}
                          {step.result.issues.length > 3 && (
                            <div className="step-finding">...and {step.result.issues.length - 3} more</div>
                          )}
                        </div>
                      )}
                      {step.result.stdout && <pre className="tool-code">{step.result.stdout.slice(0, 300)}</pre>}
                      {step.result.stderr && <pre className="tool-code error">{step.result.stderr.slice(0, 300)}</pre>}
                      {step.result.error && <div className="step-error">{step.result.error}</div>}
                      {!step.result.issues && !step.result.stdout && !step.result.stderr && !step.result.error && (
                        <pre>{JSON.stringify(step.result, null, 2).slice(0, 300)}</pre>
                      )}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {activeTab === 'issues' && (
          <div className="issues-list">
            {!analysis || !analysis.issues || analysis.issues.length === 0 ? (
              <div className="no-issues">
                <span className="no-issues-icon">🔍</span>
                <p>No issues detected yet</p>
              </div>
            ) : (
              analysis.issues.map((issue, i) => (
                <div
                  key={issue.id || i}
                  className="issue-card"
                  style={{ borderLeftColor: SEVERITY_COLORS[issue.severity] || '#999' }}
                >
                  <div className="issue-header">
                    <span className="severity-badge" style={{ backgroundColor: SEVERITY_COLORS[issue.severity] }}>
                      {issue.severity?.toUpperCase()}
                    </span>
                    <span className="issue-code">{issue.code}</span>
                    <span className="issue-location">Line {issue.line}</span>
                  </div>
                  <p className="issue-message">{issue.message}</p>
                  {issue.suggestion && <p className="issue-suggestion">💡 {issue.suggestion}</p>}
                </div>
              ))
            )}
          </div>
        )}

        {activeTab === 'tools' && (
          <div className="tools-list">
            <div className="tools-grid">
              {[
                { name: 'analyze_code', desc: 'Static analysis for bugs & security', icon: '🔍' },
                { name: 'run_pylint', desc: 'Deep Python linting', icon: '🐍' },
                { name: 'run_command', desc: 'Execute shell commands', icon: '⚡' },
                { name: 'run_python', desc: 'Execute Python snippets', icon: '🐍' },
                { name: 'run_node', desc: 'Execute JavaScript snippets', icon: '📦' },
                { name: 'execute_code', desc: 'Sandboxed code execution', icon: '▶️' },
                { name: 'read_file', desc: 'Read source files', icon: '📖' },
                { name: 'write_file', desc: 'Write/apply fixes to files', icon: '✏️' },
                { name: 'list_directory', desc: 'Explore project structure', icon: '📁' },
                { name: 'search_code', desc: 'Search across codebase', icon: '🔎' },
                { name: 'get_runtime_error_info', desc: 'Analyze error messages', icon: '🐛' },
              ].map(tool => (
                <div key={tool.name} className="tool-card">
                  <span className="tool-icon-lg">{tool.icon}</span>
                  <span className="tool-name-sm">{tool.name}</span>
                  <span className="tool-desc">{tool.desc}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
