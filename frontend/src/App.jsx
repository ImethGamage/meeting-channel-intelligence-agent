import { useState, useEffect } from 'react';
import { apiClient } from './api/client';
import './App.css';

function App() {
  const [activeTab, setActiveTab] = useState('sources');
  const [sources, setSources] = useState([]);
  const [selectedSourceId, setSelectedSourceId] = useState(null);
  const [selectedSource, setSelectedSource] = useState(null);
  const [extractions, setExtractions] = useState([]);
  const [selectedExtraction, setSelectedExtraction] = useState(null);
  const [reviewQueue, setReviewQueue] = useState([]);
  const [trackerItems, setTrackerItems] = useState([]);
  
  // Q&A state
  const [question, setQuestion] = useState('');
  const [qaResponse, setQaResponse] = useState(null);
  const [qaLoading, setQaLoading] = useState(false);
  const [qaError, setQaError] = useState(null);

  // Ingestion Form State
  const [ingestTitle, setIngestTitle] = useState('');
  const [ingestDate, setIngestDate] = useState('');
  const [ingestParticipants, setIngestParticipants] = useState('');
  const [ingestConsent, setIngestConsent] = useState(true);
  const [ingestTranscript, setIngestTranscript] = useState('');
  const [ingestFile, setIngestFile] = useState(null);

  // Edit Extraction State
  const [editingExtraction, setEditingExtraction] = useState(null);
  const [editDescription, setEditDescription] = useState('');
  const [editOwner, setEditOwner] = useState('');
  const [editDueDate, setEditDueDate] = useState('');

  // Chat Ingestion State
  const [chatJsonInput, setChatJsonInput] = useState('');
  const [chatFile, setChatFile] = useState(null);
  const [chatIngestStatus, setChatIngestStatus] = useState(null);

  // Digest State
  const [digestDateOverride, setDigestDateOverride] = useState('');
  const [digestResult, setDigestResult] = useState(null);
  const [digestLoading, setDigestLoading] = useState(false);

  // Global UI States
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [successMessage, setSuccessMessage] = useState(null);

  // Load initial data
  useEffect(() => {
    loadSources();
  }, []);

  useEffect(() => {
    if (activeTab === 'review') {
      loadReviewQueue();
    } else if (activeTab === 'tracker') {
      loadTrackerItems();
    }
  }, [activeTab]);

  useEffect(() => {
    if (selectedSourceId) {
      loadSourceDetails(selectedSourceId);
    }
  }, [selectedSourceId]);

  const loadSources = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listSources();
      setSources(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadSourceDetails = async (id) => {
    setLoading(true);
    setError(null);
    try {
      const srcDetails = await apiClient.getSource(id);
      setSelectedSource(srcDetails);
      const extList = await apiClient.getSourceExtractions(id);
      setExtractions(extList);
      setSelectedExtraction(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadReviewQueue = async () => {
    setLoading(true);
    setError(null);
    try {
      const queue = await apiClient.getReviewQueue();
      setReviewQueue(queue);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadTrackerItems = async () => {
    setLoading(true);
    setError(null);
    try {
      const items = await apiClient.getTrackerItems();
      setTrackerItems(items);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Ingest Form Handlers
  const handleFileUpload = (e) => {
    const file = e.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (event) => {
        setIngestTranscript(event.target.result);
      };
      reader.readAsText(file);
      setIngestFile(file);
    }
  };

  const handleIngestSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setSuccessMessage(null);
    if (!ingestTranscript) {
      setError('Please provide transcript text or upload a text file.');
      return;
    }
    try {
      const result = await apiClient.ingestSource(
        ingestTitle,
        ingestDate,
        ingestParticipants,
        ingestConsent,
        ingestTranscript
      );
      setSuccessMessage(`Ingested successfully! Source ID: ${result.source_id}`);
      // Reset form
      setIngestTitle('');
      setIngestDate('');
      setIngestParticipants('');
      setIngestTranscript('');
      setIngestFile(null);
      if (e.target.fileInput) {
        e.target.fileInput.value = '';
      }
      loadSources();
    } catch (err) {
      setError(err.message);
    }
  };

  // Chat Ingestion Handler
  const handleChatFileUpload = (e) => {
    const file = e.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (event) => {
        setChatJsonInput(event.target.result);
      };
      reader.readAsText(file);
      setChatFile(file);
    }
  };

  const handleChatIngest = async (e) => {
    e.preventDefault();
    setChatIngestStatus(null);
    setError(null);
    try {
      const messages = JSON.parse(chatJsonInput);
      const result = await apiClient.ingestChat(messages);
      setChatIngestStatus({
        success: true,
        message: `Chat channel successfully ingested! Extracted ${result.extracted_signals_count} signals.`,
        sourceId: result.source_id
      });
      setChatJsonInput('');
      setChatFile(null);
      loadSources();
    } catch (err) {
      setError(`Failed to parse/ingest chat JSON: ${err.message}`);
    }
  };

  // Extraction Handlers
  const handleTriggerExtraction = async (type) => {
    if (!selectedSourceId) return;
    setError(null);
    setSuccessMessage(null);
    try {
      const res = await apiClient.triggerExtraction(selectedSourceId, type);
      setSuccessMessage(res.message);
      // Reload details and extractions
      loadSourceDetails(selectedSourceId);
    } catch (err) {
      setError(err.message);
    }
  };

  // Review Flow
  const handleApprove = async (id) => {
    setError(null);
    setSuccessMessage(null);
    try {
      await apiClient.approveExtraction(id);
      setSuccessMessage(`Extraction ${id} approved and sent to Task Tracker.`);
      loadReviewQueue();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReject = async (id) => {
    setError(null);
    setSuccessMessage(null);
    try {
      await apiClient.rejectExtraction(id);
      setSuccessMessage(`Extraction ${id} rejected.`);
      loadReviewQueue();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleEditClick = (ext) => {
    setEditingExtraction(ext);
    setEditDescription(ext.description);
    setEditOwner(ext.owner || 'UNSPECIFIED');
    setEditDueDate(ext.due_date || 'UNSPECIFIED');
  };

  const handleEditSubmit = async (e) => {
    e.preventDefault();
    if (!editingExtraction) return;
    setError(null);
    setSuccessMessage(null);
    try {
      await apiClient.editAndApproveExtraction(editingExtraction.id, {
        description: editDescription,
        owner: editOwner,
        due_date: editDueDate,
        reviewer: 'human_reviewer'
      });
      setSuccessMessage(`Extraction ${editingExtraction.id} updated and approved.`);
      setEditingExtraction(null);
      loadReviewQueue();
    } catch (err) {
      setError(err.message);
    }
  };

  // QA Handler
  const handleAskQuestion = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    setQaLoading(true);
    setQaError(null);
    setQaResponse(null);
    try {
      const response = await apiClient.askQuestion(question);
      setQaResponse(response);
    } catch (err) {
      setQaError(err.message);
    } finally {
      setQaLoading(false);
    }
  };

  // Digest Handler
  const handleTriggerDigest = async (e) => {
    e.preventDefault();
    setDigestLoading(true);
    setError(null);
    setDigestResult(null);
    try {
      const result = await apiClient.triggerDigest(digestDateOverride || null);
      setDigestResult(result);
    } catch (err) {
      setError(`Digest failed: ${err.message}`);
    } finally {
      setDigestLoading(false);
    }
  };

  // Evidence Grounding Visualizer
  const isSegmentHighlighted = (segText, segId) => {
    if (!selectedExtraction) return false;
    // Highlight if extraction's segment_id matches, or if evidence quote is present in segment text
    const quote = selectedExtraction.evidence_quote || '';
    if (selectedExtraction.segment_id && selectedExtraction.segment_id === segId) {
      return true;
    }
    return quote.trim() && segText.toLowerCase().includes(quote.trim().toLowerCase());
  };

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="logo-section">
          <h1>Meeting & Channel Intelligence Agent</h1>
          <span>DigitalT3 Fullstack take-home challenge</span>
        </div>
        <nav className="nav-links">
          <button
            className={`nav-btn ${activeTab === 'sources' ? 'active' : ''}`}
            onClick={() => { setActiveTab('sources'); setSelectedSourceId(null); setSelectedSource(null); }}
          >
            Sources / Ingestion
          </button>
          <button
            className={`nav-btn ${activeTab === 'review' ? 'active' : ''}`}
            onClick={() => setActiveTab('review')}
          >
            Review Queue ({reviewQueue.length})
          </button>
          <button
            className={`nav-btn ${activeTab === 'tracker' ? 'active' : ''}`}
            onClick={() => setActiveTab('tracker')}
          >
            Mock Tracker
          </button>
          <button
            className={`nav-btn ${activeTab === 'qa' ? 'active' : ''}`}
            onClick={() => setActiveTab('qa')}
          >
            Q&A Retrieval
          </button>
          <button
            className={`nav-btn ${activeTab === 'utilities' ? 'active' : ''}`}
            onClick={() => setActiveTab('utilities')}
          >
            Utilities
          </button>
        </nav>
      </header>

      {/* Messages */}
      {error && <div className="alert alert-error">{error}</div>}
      {successMessage && <div className="alert alert-success">{successMessage}</div>}

      <main className="main-content">
        {/* TAB 1: SOURCES LIST & INGESTION FORM */}
        {activeTab === 'sources' && !selectedSourceId && (
          <div className="grid-2">
            <div>
              <h2>Ingested Sources</h2>
              {loading && <div className="loading-spinner">Loading sources...</div>}
              {!loading && sources.length === 0 && <p>No sources yet.</p>}
              {!loading && sources.length > 0 && (
                <div className="table-container">
                  <table>
                    <thead>
                      <tr>
                        <th>Title</th>
                        <th>Type</th>
                        <th>Date</th>
                        <th>Consent</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sources.map((src) => (
                        <tr
                          key={src.id}
                          className="interactive"
                          onClick={() => setSelectedSourceId(src.id)}
                        >
                          <td><strong>{src.title}</strong></td>
                          <td><span className="badge badge-secondary">{src.type.toUpperCase()}</span></td>
                          <td>{src.date}</td>
                          <td>{src.consent ? '✅ Yes' : '❌ No'}</td>
                          <td>
                            <span className={`badge badge-${src.status}`}>
                              {src.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div>
              <h2>Ingest New Meeting</h2>
              <form onSubmit={handleIngestSubmit} className="card">
                <div className="form-group">
                  <label>Meeting Title</label>
                  <input
                    type="text"
                    required
                    className="form-control"
                    placeholder="e.g. Daily Standup"
                    value={ingestTitle}
                    onChange={(e) => setIngestTitle(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label>Date</label>
                  <input
                    type="date"
                    required
                    className="form-control"
                    value={ingestDate}
                    onChange={(e) => setIngestDate(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label>Participants (comma separated)</label>
                  <input
                    type="text"
                    className="form-control"
                    placeholder="Alice, Bob, Charlie"
                    value={ingestParticipants}
                    onChange={(e) => setIngestParticipants(e.target.value)}
                  />
                </div>
                <div className="form-group" style={{ flexDirection: 'row', alignItems: 'center', gap: '0.5rem', margin: '1rem 0' }}>
                  <input
                    type="checkbox"
                    id="consent"
                    checked={ingestConsent}
                    onChange={(e) => setIngestConsent(e.target.checked)}
                  />
                  <label htmlFor="consent">Participants consented to processing</label>
                </div>
                <div className="form-group">
                  <label>Upload Transcript File (.txt)</label>
                  <input
                    type="file"
                    name="fileInput"
                    accept=".txt"
                    className="form-control"
                    onChange={handleFileUpload}
                  />
                </div>
                <div className="form-group">
                  <label>Or Paste Transcript Text</label>
                  <textarea
                    className="form-control"
                    placeholder="[00:00] Speaker: Text segment here"
                    value={ingestTranscript}
                    onChange={(e) => setIngestTranscript(e.target.value)}
                  />
                </div>
                <button type="submit" className="btn" style={{ width: '100%' }}>Ingest Transcript</button>
              </form>
            </div>
          </div>
        )}

        {/* TAB 2: MEETING DETAIL VIEW (SPLIT SCREEN) */}
        {activeTab === 'sources' && selectedSourceId && selectedSource && (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <button className="btn btn-secondary" onClick={() => { setSelectedSourceId(null); setSelectedSource(null); }}>
                ← Back to Sources
              </button>
              <h2>{selectedSource.title}</h2>
              <div>
                <span style={{ marginRight: '1rem' }}>Date: {selectedSource.date}</span>
                <span className={`badge badge-${selectedSource.status}`}>{selectedSource.status}</span>
              </div>
            </div>

            <div className="detail-layout">
              {/* Left Pane: Transcript */}
              <div className="pane">
                <h3>Transcript Segments</h3>
                {selectedSource.segments.length === 0 ? (
                  <p>No segments found (transcript was refuse or empty).</p>
                ) : (
                  selectedSource.segments.map((seg) => (
                    <div
                      key={seg.id}
                      className={`transcript-segment ${isSegmentHighlighted(seg.text, seg.id) ? 'highlighted' : ''}`}
                    >
                      <div className="segment-meta">
                        <span className="segment-speaker">{seg.speaker}</span>
                        <span>{seg.timestamp}</span>
                      </div>
                      <div className="segment-text">{seg.text}</div>
                    </div>
                  ))
                )}
              </div>

              {/* Right Pane: Extractions & Grounding */}
              <div className="pane">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                  <h3>Extracted Findings</h3>
                  <div style={{ display: 'flex', gap: '0.25rem' }}>
                    <button onClick={() => handleTriggerExtraction('action')} className="btn btn-secondary" style={{ padding: '0.25rem 0.5rem', fontSize: '0.8rem' }}>
                      + Action
                    </button>
                    <button onClick={() => handleTriggerExtraction('decision')} className="btn btn-secondary" style={{ padding: '0.25rem 0.5rem', fontSize: '0.8rem' }}>
                      + Decision
                    </button>
                    <button onClick={() => handleTriggerExtraction('risk')} className="btn btn-secondary" style={{ padding: '0.25rem 0.5rem', fontSize: '0.8rem' }}>
                      + Risk
                    </button>
                  </div>
                </div>

                {extractions.length === 0 ? (
                  <p>No extractions triggered or generated yet for this source.</p>
                ) : (
                  <div className="findings-list">
                    {extractions.map((ext) => (
                      <div
                        key={ext.id}
                        className={`finding-card ${selectedExtraction?.id === ext.id ? 'active' : ''}`}
                        onClick={() => setSelectedExtraction(ext)}
                      >
                        <div className="finding-header">
                          <span className="finding-title">{ext.description}</span>
                          <span className="badge badge-secondary">{ext.extraction_type.toUpperCase()}</span>
                        </div>
                        
                        <div style={{ fontSize: '0.8rem', color: '#94a3b8', display: 'flex', flexWrap: 'wrap', gap: '0.5rem', margin: '0.5rem 0' }}>
                          {ext.owner && <span>Owner: <strong>{ext.owner}</strong></span>}
                          {ext.due_date && <span>Due: <strong>{ext.due_date}</strong></span>}
                          <span>Confidence: {(ext.confidence * 100).toFixed(0)}%</span>
                          <span className={`badge badge-${ext.review_status.toLowerCase()}`}>{ext.review_status}</span>
                        </div>

                        {ext.evidence_quote && (
                          <div className="finding-evidence">
                            <strong>Evidence Quote:</strong> "{ext.evidence_quote}"
                          </div>
                        )}
                        <div style={{ fontSize: '0.75rem', color: '#64748b', marginTop: '0.25rem' }}>
                          Click to highlight evidence segment in transcript
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* TAB 3: REVIEW QUEUE */}
        {activeTab === 'review' && (
          <div>
            <h2>Human Review Queue</h2>
            <p>Approve, Reject, or Edit AI-extracted candidates before committing them to the task tracker.</p>
            {loading && <div className="loading-spinner">Loading queue...</div>}
            {!loading && reviewQueue.length === 0 && <p>No pending review items.</p>}
            {!loading && reviewQueue.length > 0 && (
              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>Type</th>
                      <th>Description</th>
                      <th>Owner / Due Date</th>
                      <th>Evidence Quote</th>
                      <th>Confidence</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {reviewQueue.map((ext) => (
                      <tr key={ext.id}>
                        <td>
                          <span className="badge badge-pending">{ext.extraction_type.toUpperCase()}</span>
                        </td>
                        <td>
                          <strong>{ext.description}</strong>
                          <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginTop: '0.25rem' }}>
                            Source ID: {ext.source_id} | Speaker: {ext.speaker}
                          </div>
                        </td>
                        <td>
                          <div>Owner: <code>{ext.owner || 'UNSPECIFIED'}</code></div>
                          <div>Due: <code>{ext.due_date || 'UNSPECIFIED'}</code></div>
                        </td>
                        <td style={{ fontSize: '0.85rem', fontStyle: 'italic', maxWidth: '300px' }}>
                          "{ext.evidence_quote}"
                        </td>
                        <td>{(ext.confidence * 100).toFixed(0)}%</td>
                        <td>
                          <div style={{ display: 'flex', gap: '0.25rem' }}>
                            <button
                              onClick={() => handleApprove(ext.id)}
                              className="btn btn-success"
                              style={{ padding: '0.25rem 0.5rem', fontSize: '0.8rem' }}
                            >
                              Approve
                            </button>
                            <button
                              onClick={() => handleEditClick(ext)}
                              className="btn btn-secondary"
                              style={{ padding: '0.25rem 0.5rem', fontSize: '0.8rem' }}
                            >
                              Edit
                            </button>
                            <button
                              onClick={() => handleReject(ext.id)}
                              className="btn btn-danger"
                              style={{ padding: '0.25rem 0.5rem', fontSize: '0.8rem' }}
                            >
                              Reject
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* EDIT EXTRACTION MODAL */}
            {editingExtraction && (
              <div className="modal-overlay">
                <form onSubmit={handleEditSubmit} className="modal-content">
                  <h3>Edit and Approve Finding</h3>
                  <div className="form-group">
                    <label>Description</label>
                    <input
                      type="text"
                      className="form-control"
                      value={editDescription}
                      onChange={(e) => setEditDescription(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label>Owner</label>
                    <input
                      type="text"
                      className="form-control"
                      value={editOwner}
                      onChange={(e) => setEditOwner(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label>Due Date</label>
                    <input
                      type="text"
                      className="form-control"
                      value={editDueDate}
                      onChange={(e) => setEditDueDate(e.target.value)}
                    />
                  </div>
                  <div className="modal-actions">
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => setEditingExtraction(null)}
                    >
                      Cancel
                    </button>
                    <button type="submit" className="btn btn-success">
                      Save & Approve
                    </button>
                  </div>
                </form>
              </div>
            )}
          </div>
        )}

        {/* TAB 4: MOCK TRACKER PAGE */}
        {activeTab === 'tracker' && (
          <div>
            <h2>Task Tracker items (Mock Tracker)</h2>
            <p>Task tracker records successfully generated from approved action items.</p>
            {loading && <div className="loading-spinner">Loading tracker items...</div>}
            {!loading && trackerItems.length === 0 && <p>No task tracker items yet.</p>}
            {!loading && trackerItems.length > 0 && (
              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>Tracker ID</th>
                      <th>Extraction ID</th>
                      <th>Task Description</th>
                      <th>Owner</th>
                      <th>Due Date</th>
                      <th>Status Log</th>
                    </tr>
                  </thead>
                  <tbody>
                    {trackerItems.map((item) => (
                      <tr key={item.id}>
                        <td><code>{item.id}</code></td>
                        <td><code>{item.extraction_id}</code></td>
                        <td><strong>{item.payload.description}</strong></td>
                        <td><code>{item.payload.owner}</code></td>
                        <td><code>{item.payload.due_date}</code></td>
                        <td>
                          <span className="badge badge-approved">
                            Synced at: {new Date(item.created_at).toLocaleTimeString()}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* TAB 5: Q&A RETRIEVAL */}
        {activeTab === 'qa' && (
          <div>
            <h2>Cross-source Q&A</h2>
            <p>Search across ingested meeting transcripts using SQLite FTS5 index combined with LLM grounding.</p>
            <form onSubmit={handleAskQuestion} className="card" style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-end' }}>
              <div className="form-group" style={{ flexGrow: 1, marginBottom: 0 }}>
                <label>Enter your question</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. What did Alice promise to fix?"
                  className="form-control"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                />
              </div>
              <button type="submit" className="btn" disabled={qaLoading} style={{ height: '38px' }}>
                {qaLoading ? 'Searching...' : 'Ask Question'}
              </button>
            </form>

            {qaError && <div className="alert alert-error">{qaError}</div>}

            {qaResponse && (
              <div className="card qa-result">
                <h3>Answer Status: <span className={`badge badge-${qaResponse.status.toLowerCase()}`}>{qaResponse.status}</span></h3>
                {qaResponse.status === 'ANSWERED' ? (
                  <div>
                    <p style={{ fontSize: '1.1rem', lineHeight: '1.6', color: '#f8fafc', whiteSpace: 'pre-wrap' }}>
                      {qaResponse.answer}
                    </p>
                    
                    {qaResponse.citations && qaResponse.citations.length > 0 && (
                      <div style={{ marginTop: '1.5rem' }}>
                        <strong>Citations & Evidence:</strong>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginTop: '0.5rem' }}>
                          {qaResponse.citations.map((cite, index) => (
                            <div key={index} className="qa-citation">
                              <div>Source ID: <code>{cite.source_id}</code> | Speaker: <strong>{cite.speaker}</strong> | Timestamp: {cite.timestamp}</div>
                              <div style={{ fontStyle: 'italic', marginTop: '0.25rem', color: '#cbd5e1' }}>
                                "{cite.text}"
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <p style={{ color: '#ef4444', fontWeight: 'bold' }}>
                    Not found in the available sources.
                  </p>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB 6: UTILITIES */}
        {activeTab === 'utilities' && (
          <div className="grid-2">
            <div>
              <h2>Ingest Chat Channel</h2>
              <p>Import JSON exports from Slack channels (excluding DMs automatically).</p>
              <form onSubmit={handleChatIngest} className="card">
                <div className="form-group">
                  <label>Upload JSON file</label>
                  <input
                    type="file"
                    accept=".json"
                    className="form-control"
                    onChange={handleChatFileUpload}
                  />
                </div>
                <div className="form-group">
                  <label>Or Paste Chat Export JSON</label>
                  <textarea
                    className="form-control"
                    placeholder="[ { 'timestamp': '...', 'author': '...', 'text': '...' } ]"
                    value={chatJsonInput}
                    onChange={(e) => setChatJsonInput(e.target.value)}
                  />
                </div>
                <button type="submit" className="btn" style={{ width: '100%' }}>Ingest Chat Export</button>
              </form>

              {chatIngestStatus && (
                <div className={`alert ${chatIngestStatus.success ? 'alert-success' : 'alert-error'}`}>
                  {chatIngestStatus.message}
                  {chatIngestStatus.sourceId && (
                    <div style={{ marginTop: '0.5rem' }}>
                      <button
                        onClick={() => { setSelectedSourceId(chatIngestStatus.sourceId); setActiveTab('sources'); }}
                        className="btn btn-secondary"
                        style={{ padding: '0.2rem 0.5rem', fontSize: '0.75rem' }}
                      >
                        View Channel Log
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div>
              <h2>Scheduled Digest</h2>
              <p>Generate summary digests for channel activities and approved meetings.</p>
              <form onSubmit={handleTriggerDigest} className="card">
                <div className="form-group">
                  <label>Date Override (Optional)</label>
                  <input
                    type="date"
                    className="form-control"
                    value={digestDateOverride}
                    onChange={(e) => setDigestDateOverride(e.target.value)}
                  />
                </div>
                <button type="submit" className="btn" disabled={digestLoading} style={{ width: '100%' }}>
                  {digestLoading ? 'Generating...' : 'Trigger Scheduled Digest'}
                </button>
              </form>

              {digestResult && (
                <div className="card" style={{ marginTop: '1rem', backgroundColor: '#0f172a' }}>
                  <h3>Generated Digest:</h3>
                  <div style={{ whiteSpace: 'pre-wrap', lineHeight: '1.6', fontSize: '0.95rem' }}>
                    {digestResult.content}
                  </div>
                  <div style={{ fontSize: '0.75rem', color: '#64748b', marginTop: '1rem' }}>
                    Digest ID: <code>{digestResult.id}</code> | Date: {digestResult.date}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
