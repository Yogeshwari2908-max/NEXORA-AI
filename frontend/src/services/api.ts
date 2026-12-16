import type {
  ActivityItem,
  AnalyticsOverview,
  AuthTokenResponse,
  BookmarkItem,
  ChatResponse,
  Citation,
  Collection,
  CompareDocumentsResponse,
  ConversationDetail,
  ConversationSummary,
  DocumentDetail,
  DocumentItem,
  DocumentListResponse,
  Flashcard,
  KnowledgeGraphResponse,
  NotesResponse,
  Quiz,
  QuizSubmitResponse,
  RelatedDocumentItem,
  SearchHistoryItem,
  SearchResponse,
  SummarizeResponse,
  User,
} from "@/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

const TOKEN_KEY = "mindvault_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : Array.isArray(data?.detail)
          ? data.detail.map((d: { msg?: string }) => d.msg).join(", ")
          : `Request failed (${res.status})`;
    throw new ApiError(detail, res.status);
  }
  return data as T;
}

export const api = {
  // Auth
  register: (body: { name: string; email: string; password: string }) =>
    request<AuthTokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  login: (body: { email: string; password: string }) =>
    request<AuthTokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  logout: () => request<{ message: string }>("/api/auth/logout", { method: "POST" }),

  getMe: () => request<User>("/api/auth/me"),

  updateMe: (body: { name?: string; bio?: string; preferences?: Record<string, unknown> }) =>
    request<User>("/api/auth/me", {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  requestPasswordReset: (email: string) =>
    request<{ message: string; reset_token_preview?: string | null }>("/api/auth/password-reset/request", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),

  confirmPasswordReset: (token: string, new_password: string) =>
    request<{ message: string }>("/api/auth/password-reset/confirm", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
    }),

  // Documents
  uploadDocuments: (
    files: File[],
    options?: { collectionId?: string; title?: string; onProgress?: (pct: number) => void }
  ): Promise<DocumentItem[]> => {
    return new Promise((resolve, reject) => {
      const formData = new FormData();
      files.forEach((f) => formData.append("files", f));
      if (options?.collectionId) formData.append("collection_id", options.collectionId);
      if (options?.title) formData.append("title", options.title);

      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/api/documents/upload`);
      const token = getStoredToken();
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);

      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable && options?.onProgress) {
          options.onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };

      xhr.onload = () => {
        try {
          const json = JSON.parse(xhr.responseText || "{}");
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(json as DocumentItem[]);
          } else {
            reject(new ApiError(json?.detail || "Upload failed", xhr.status));
          }
        } catch {
          reject(new ApiError("Invalid server response during upload", xhr.status));
        }
      };
      xhr.onerror = () => reject(new ApiError("Network error during upload", 0));
      xhr.send(formData);
    });
  },

  listDocuments: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    file_type?: string;
    collection_id?: string;
    tag?: string;
    q?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
      });
    }
    const qstr = qs.toString();
    return request<DocumentListResponse>(`/api/documents${qstr ? `?${qstr}` : ""}`);
  },

  getDocument: (id: string) => request<DocumentDetail>(`/api/documents/${id}`),

  updateDocument: (
    id: string,
    body: { title?: string; summary?: string; collection_id?: string; tags?: string[] }
  ) =>
    request<DocumentItem>(`/api/documents/${id}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  retryDocument: (id: string) =>
    request<DocumentItem>(`/api/documents/${id}/retry`, { method: "POST" }),

  deleteDocument: (id: string) =>
    request<void>(`/api/documents/${id}`, { method: "DELETE" }),

  downloadDocumentUrl: (id: string) => `${API_BASE}/api/documents/${id}/download`,

  // Collections
  listCollections: () => request<Collection[]>("/api/collections"),
  createCollection: (body: { name: string; description?: string; color?: string }) =>
    request<Collection>("/api/collections", { method: "POST", body: JSON.stringify(body) }),
  updateCollection: (id: string, body: { name?: string; description?: string; color?: string }) =>
    request<Collection>(`/api/collections/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteCollection: (id: string) =>
    request<void>(`/api/collections/${id}`, { method: "DELETE" }),

  // Bookmarks
  listBookmarks: () => request<BookmarkItem[]>("/api/bookmarks"),
  addBookmark: (document_id: string, note?: string) =>
    request<BookmarkItem>("/api/bookmarks", {
      method: "POST",
      body: JSON.stringify({ document_id, note }),
    }),
  removeBookmark: (documentId: string) =>
    request<void>(`/api/bookmarks/${documentId}`, { method: "DELETE" }),

  // Search
  hybridSearch: (body: {
    query: string;
    mode?: "semantic" | "hybrid" | "fulltext";
    file_type?: string;
    collection_id?: string;
    tags?: string[];
    min_score?: number;
    limit?: number;
  }) =>
    request<SearchResponse>("/api/search/hybrid", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  getSearchHistory: () => request<SearchHistoryItem[]>("/api/search/history"),
  clearSearchHistory: () => request<void>("/api/search/history", { method: "DELETE" }),

  // Knowledge Graph
  getKnowledgeGraph: (params?: { collection_id?: string; entity_type?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
    }
    const qstr = qs.toString();
    return request<KnowledgeGraphResponse>(`/api/knowledge/graph${qstr ? `?${qstr}` : ""}`);
  },

  getRelatedDocuments: (documentId: string) =>
    request<RelatedDocumentItem[]>(`/api/knowledge/related/${documentId}`),

  // AI Assistant
  chat: (body: {
    query: string;
    conversation_id?: string;
    collection_id?: string;
    document_ids?: string[];
    top_k?: number;
  }) =>
    request<ChatResponse>("/api/ai/chat", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  streamChat: async (
    body: {
      query: string;
      conversation_id?: string;
      collection_id?: string;
      document_ids?: string[];
      top_k?: number;
    },
    handlers: {
      onToken: (token: string) => void;
      onDone: (meta: {
        conversation_id: string;
        conversation_title: string;
        message_id: string;
        citations: Citation[];
        follow_up_questions: string[];
        grounded: boolean;
      }) => void;
    }
  ) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/api/ai/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body),
    });

    if (!res.ok || !res.body) {
      throw new ApiError("Streaming chat failed", res.status);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n\n");
      buffer = lines.pop() || "";
      for (const block of lines) {
        const line = block.trim();
        if (!line.startsWith("data: ")) continue;
        try {
          const parsed = JSON.parse(line.slice(6));
          if (parsed.type === "token" && parsed.token) {
            handlers.onToken(parsed.token);
          } else if (parsed.type === "done") {
            handlers.onDone(parsed);
          }
        } catch {
          // ignore partial event
        }
      }
    }
  },

  listConversations: () => request<ConversationSummary[]>("/api/ai/conversations"),
  getConversation: (id: string) => request<ConversationDetail>(`/api/ai/conversations/${id}`),
  deleteConversation: (id: string) =>
    request<void>(`/api/ai/conversations/${id}`, { method: "DELETE" }),

  // AI Study Tools
  summarizeDocument: (document_id: string, mode: "short" | "detailed" | "takeaways") =>
    request<SummarizeResponse>("/api/ai/summarize", {
      method: "POST",
      body: JSON.stringify({ document_id, mode }),
    }),

  generateNotes: (document_id: string, focus_topic?: string) =>
    request<NotesResponse>("/api/ai/generate-notes", {
      method: "POST",
      body: JSON.stringify({ document_id, focus_topic }),
    }),

  generateFlashcards: (document_id: string, count = 6, deck_name?: string) =>
    request<Flashcard[]>("/api/ai/generate-flashcards", {
      method: "POST",
      body: JSON.stringify({ document_id, count, deck_name }),
    }),

  listFlashcards: (document_id?: string) =>
    request<Flashcard[]>(`/api/ai/flashcards${document_id ? `?document_id=${document_id}` : ""}`),

  updateFlashcard: (
    id: string,
    body: {
      question?: string;
      answer?: string;
      difficulty?: "easy" | "medium" | "hard";
      mastery_score?: number;
      increment_review?: boolean;
    }
  ) =>
    request<Flashcard>(`/api/ai/flashcards/${id}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  deleteFlashcard: (id: string) =>
    request<void>(`/api/ai/flashcards/${id}`, { method: "DELETE" }),

  generateQuiz: (document_id: string, num_questions = 5, include_short_answer = true) =>
    request<Quiz>("/api/ai/generate-quiz", {
      method: "POST",
      body: JSON.stringify({ document_id, num_questions, include_short_answer }),
    }),

  listQuizzes: () => request<Quiz[]>("/api/ai/quizzes"),

  submitQuiz: (quizId: string, answers: Record<string, string>) =>
    request<QuizSubmitResponse>(`/api/ai/quizzes/${quizId}/submit`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    }),

  compareDocuments: (document_a_id: string, document_b_id: string) =>
    request<CompareDocumentsResponse>("/api/ai/compare", {
      method: "POST",
      body: JSON.stringify({ document_a_id, document_b_id }),
    }),

  // Analytics
  getAnalyticsOverview: () => request<AnalyticsOverview>("/api/analytics/overview"),
  getAnalyticsActivity: (limit = 25) =>
    request<{ items: ActivityItem[]; total: number }>(`/api/analytics/activity?limit=${limit}`),
};
