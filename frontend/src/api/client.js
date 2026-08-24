const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  const config = {
    ...options,
    headers,
  };

  try {
    const response = await fetch(url, config);
    if (!response.ok) {
      let errorMessage = `API error: ${response.status} ${response.statusText}`;
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch (e) {
        // use fallback if json parsing fails
      }
      throw new Error(errorMessage);
    }
    if (response.status === 204) return null;
    return await response.json();
  } catch (error) {
    if (error.message.includes('Failed to fetch')) {
      throw new Error('Backend server is unavailable. Please check if it is running.');
    }
    throw error;
  }
}

export const apiClient = {
  // Sources
  listSources: () => request('/sources'),
  
  getSource: (sourceId) => request(`/sources/${sourceId}`),
  
  ingestSource: (title, date, participants, consent, transcriptText) => {
    return request('/sources', {
      method: 'POST',
      body: JSON.stringify({
        metadata: {
          title,
          date,
          participants: participants ? participants.split(',').map(p => p.trim()) : [],
          consent: !!consent
        },
        transcript: transcriptText
      })
    });
  },

  ingestChat: (messages) => {
    return request('/sources/chat', {
      method: 'POST',
      body: JSON.stringify({ messages })
    });
  },

  // Extractions
  triggerExtraction: (sourceId, type) => {
    return request(`/sources/${sourceId}/extract?extraction_type=${type}`, {
      method: 'POST'
    });
  },

  getSourceExtractions: (sourceId) => request(`/sources/${sourceId}/extractions`),

  // Review Queue
  getReviewQueue: () => request('/review'),

  approveExtraction: (extractionId, reviewer = 'human_reviewer') => {
    return request(`/review/${extractionId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ reviewer })
    });
  },

  rejectExtraction: (extractionId, reviewer = 'human_reviewer', reason = null) => {
    return request(`/review/${extractionId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reviewer, reason })
    });
  },

  editAndApproveExtraction: (extractionId, payload) => {
    return request(`/review/${extractionId}/edit`, {
      method: 'POST',
      body: JSON.stringify({
        reviewer: payload.reviewer || 'human_reviewer',
        description: payload.description,
        owner: payload.owner || 'UNSPECIFIED',
        due_date: payload.due_date || 'UNSPECIFIED',
        extra_fields: payload.extra_fields || null
      })
    });
  },

  // Tracker
  getTrackerItems: () => request('/tracker'),
  sendActionToTracker: (extractionId) => {
    return request(`/tracker/send/${extractionId}`, {
      method: 'POST'
    });
  },

  // Q&A
  askQuestion: (question) => {
    return request('/qa', {
      method: 'POST',
      body: JSON.stringify({ question })
    });
  },

  // Digest
  triggerDigest: (dateOverride = null) => {
    const url = dateOverride ? `/digest/run?date_override=${dateOverride}` : '/digest/run';
    return request(url, {
      method: 'POST'
    });
  }
};
