// API Service Layer for AI Video Detection

export interface DetectorResult {
  name: string;
  ai_score: number;
  confidence: number;
  reason: string;
}

export interface AnalysisResult {
  id: string;
  status: 'processing' | 'completed' | 'failed';
  ai_probability?: number;
  human_probability?: number;
  confidence?: number;
  processing_time?: number;
  model_info?: string;
  summary?: string;
  detectors?: DetectorResult[];
  timestamp: string;
}

export interface VideoHistoryItem {
  id: string;
  filename: string;
  date: string;
  status: 'completed' | 'failed' | 'processing';
  result?: 'AI Generated' | 'Likely Authentic' | 'Needs Review';
  confidence?: number;
}

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

async function parseApiResponse(response: Response): Promise<AnalysisResult> {
  if (!response.ok) {
    let message = `Error: ${response.status} ${response.statusText}`;
    try {
      const errBody = await response.json();
      if (errBody && typeof errBody.detail === 'string') {
        message = errBody.detail;
      } else if (errBody && typeof errBody.error === 'string') {
        message = errBody.error;
      }
    } catch {
      // fall back to HTTP status message
    }
    throw new Error(message);
  }
  const data: AnalysisResult = await response.json();
  if (data.status === 'failed') {
    throw new Error(data.model_info || 'Video analysis failed.');
  }
  return data;
}

/**
 * Uploads a video file for analysis.
 */
export async function analyzeVideoFile(file: File): Promise<AnalysisResult> {
  console.log(`[API] Analyzing video file: ${file.name}`);
  
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE_URL}/analyze-video`, {
    method: 'POST',
    body: formData,
  });

  return parseApiResponse(response);
}

/**
 * Submits a video URL for analysis.
 */
export async function analyzeVideoUrl(url: string): Promise<AnalysisResult> {
  console.log(`[API] Analyzing video URL: ${url}`);
  
  const response = await fetch(`${API_BASE_URL}/analyze-video-url`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ url }),
  });

  return parseApiResponse(response);
}

/**
 * Fetches analysis history.
 */
export async function getAnalysisHistory(): Promise<VideoHistoryItem[]> {
  console.log('[API] Fetching history');
  const response = await fetch(`${API_BASE_URL}/history`);
  
  if (!response.ok) {
    console.error('Failed to fetch history', response);
    return [];
  }
  
  return response.json();
}

/**
 * Fetches dashboard statistics.
 */
export async function getDashboardStats() {
  console.log('[API] Fetching stats');
  const response = await fetch(`${API_BASE_URL}/stats`);
  
  if (!response.ok) {
    console.error('Failed to fetch stats', response);
    return {
      analyzed: '--',
      aiDetected: '--',
      authentic: '--',
      pending: '--'
    };
  }
  
  return response.json();
}
