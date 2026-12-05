import type {
  AdminAPIUsageResponse,
  ChatMessageItem,
  ChatMode,
  ChatSessionItem,
  CodeAndVisualsData,
  ImageExtractionOptions,
  ProcessingJob,
  Project,
  SavedNoteItem,
  TokenResponse,
  TranscriptData,
  User,
  UserPreferences,
  Video,
  VideoAnalysisData,
  VideoDetail,
  YouTubeValidationResult,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export function getApiOrigin(): string {
  return API_BASE.replace(/\/api\/v1\/?$/, "");
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("videomind_token");
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem("videomind_token", token);
  } else {
    localStorage.removeItem("videomind_token");
  }
}

export class ApiError extends Error {
  code: string;
  status: number;

  constructor(message: string, code = "API_ERROR", status = 400) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  isMultipart = false
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (!isMultipart && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const errObj = data?.error || {};
    const pydanticMsg = Array.isArray(data?.detail)
      ? data.detail
          .map((d: { msg?: string; loc?: unknown[] }) => d.msg)
          .filter(Boolean)
          .join("; ")
      : null;
    const msg =
      errObj.message ||
      pydanticMsg ||
      (typeof data?.detail === "string" ? data.detail : null) ||
      `Request failed with status ${response.status}`;
    throw new ApiError(msg, errObj.code || "HTTP_ERROR", response.status);
  }
  return data as T;
}

export const api = {
  // Auth
  register(payload: { email: string; full_name: string; password: string }) {
    return request<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  login(payload: { email: string; password: string }) {
    return request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  me() {
    return request<User>("/auth/me");
  },

  // Preferences
  getPreferences() {
    return request<UserPreferences>("/preferences");
  },
  updatePreferences(payload: Partial<UserPreferences>) {
    return request<UserPreferences>("/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  // Projects
  listProjects() {
    return request<Project[]>("/projects");
  },
  createProject(payload: {
    name: string;
    description?: string;
    default_language?: string;
  }) {
    return request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deleteProject(projectId: string) {
    return request<void>(`/projects/${projectId}`, { method: "DELETE" });
  },

  // Videos
  validateYouTube(youtube_url: string) {
    return request<YouTubeValidationResult>("/videos/validate-youtube", {
      method: "POST",
      body: JSON.stringify({ youtube_url }),
    });
  },
  analyzeYouTube(payload: {
    youtube_url: string;
    target_language: string;
    project_id?: string | null;
    audio_chunk_seconds?: number;
    frame_interval_seconds?: number;
    authorization_confirmed?: boolean;
  }) {
    return request<Video>("/videos/analyze-youtube", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  uploadMedia(formData: FormData) {
    return request<Video>(
      "/videos/upload",
      {
        method: "POST",
        body: formData,
      },
      true
    );
  },
  attachMediaToVideo(videoId: string, formData: FormData) {
    return request<Video>(
      `/videos/${videoId}/upload-media`,
      {
        method: "POST",
        body: formData,
      },
      true
    );
  },
  listVideos(params?: { search?: string; status?: string; project_id?: string }) {
    const query = new URLSearchParams();
    if (params?.search) query.set("search", params.search);
    if (params?.status) query.set("status", params.status);
    if (params?.project_id) query.set("project_id", params.project_id);
    const qs = query.toString();
    return request<Video[]>(`/videos${qs ? `?${qs}` : ""}`);
  },
  getVideoDetail(videoId: string) {
    return request<VideoDetail>(`/videos/${videoId}`);
  },
  deleteVideo(videoId: string) {
    return request<void>(`/videos/${videoId}`, { method: "DELETE" });
  },

  // Jobs
  listJobs() {
    return request<ProcessingJob[]>("/jobs");
  },
  getJob(jobId: string) {
    return request<ProcessingJob>(`/jobs/${jobId}`);
  },
  retryJob(jobId: string) {
    return request<ProcessingJob>(`/jobs/${jobId}/retry`, { method: "POST" });
  },

  // Section 2: AI Understanding, Transcript & Multilingual Translation
  runAiAnalysis(
    videoId: string,
    payload: { target_language: string; force_reprocess?: boolean }
  ) {
    return request<VideoAnalysisData>(`/videos/${videoId}/ai-analyze`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  getVideoAnalysis(
    videoId: string,
    params?: { summary_lang?: string; chapter_lang?: string }
  ) {
    const query = new URLSearchParams();
    if (params?.summary_lang) query.set("summary_lang", params.summary_lang);
    if (params?.chapter_lang) query.set("chapter_lang", params.chapter_lang);
    const qs = query.toString();
    return request<VideoAnalysisData>(
      `/videos/${videoId}/analysis${qs ? `?${qs}` : ""}`
    );
  },
  getVideoTranscript(videoId: string, lang?: string) {
    const qs = lang ? `?lang=${encodeURIComponent(lang)}` : "";
    return request<TranscriptData>(`/videos/${videoId}/transcript${qs}`);
  },
  translateVideoSection(
    videoId: string,
    section:
      | "summary"
      | "transcript"
      | "chapter_notes"
      | "code_explanation"
      | "image_explanation"
      | "chat_answers"
      | "all",
    targetLanguage: string
  ) {
    return request<VideoAnalysisData>(`/videos/${videoId}/translate`, {
      method: "POST",
      body: JSON.stringify({ section, target_language: targetLanguage }),
    });
  },

  // Section 3: Code Extraction, Visual Extraction & DOCX Export
  analyzeCodeAndVisuals(
    videoId: string,
    payload: {
      target_language: string;
      source_code_snippet?: string;
      image_options?: ImageExtractionOptions;
      force_reprocess?: boolean;
    }
  ) {
    return request<CodeAndVisualsData>(
      `/videos/${videoId}/code-visuals/analyze`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },
  getCodeAndVisuals(
    videoId: string,
    params?: { code_lang?: string; image_lang?: string }
  ) {
    const query = new URLSearchParams();
    if (params?.code_lang) query.set("code_lang", params.code_lang);
    if (params?.image_lang) query.set("image_lang", params.image_lang);
    const qs = query.toString();
    return request<CodeAndVisualsData>(
      `/videos/${videoId}/code-visuals${qs ? `?${qs}` : ""}`
    );
  },
  getExportDocxUrl(videoId: string, lang: string, sections?: string[]) {
    const token = getStoredToken();
    const origin = getApiOrigin();
    const secParam = sections && sections.length > 0 ? `&sections=${encodeURIComponent(sections.join(","))}` : "";
    return `${origin}/api/v1/videos/${videoId}/export/docx?lang=${encodeURIComponent(lang)}${secParam}${
      token ? `&token=${encodeURIComponent(token)}` : ""
    }`;
  },
  getExportUrl(
    videoId: string,
    kind: "docx" | "pdf" | "transcript" | "code" | "summary" | "chapters" | "visuals",
    lang: string,
    sections?: string[]
  ) {
    const token = getStoredToken();
    const origin = getApiOrigin();
    const secParam =
      sections && sections.length > 0 && (kind === "docx" || kind === "pdf")
        ? `&sections=${encodeURIComponent(sections.join(","))}`
        : "";
    return `${origin}/api/v1/videos/${videoId}/export/${kind}?lang=${encodeURIComponent(lang)}${secParam}${
      token ? `&token=${encodeURIComponent(token)}` : ""
    }`;
  },

  // Section 4: RAG AI Chat & Saved Notes
  askVideoChat(
    videoId: string,
    payload: {
      question: string;
      session_id?: string | null;
      language: string;
      mode: ChatMode;
    }
  ) {
    return request<ChatMessageItem>(`/videos/${videoId}/chat`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  listChatSessions(videoId: string) {
    return request<ChatSessionItem[]>(`/videos/${videoId}/chat/sessions`);
  },
  listSavedNotes(videoId: string) {
    return request<SavedNoteItem[]>(`/videos/${videoId}/notes`);
  },
  createSavedNote(
    videoId: string,
    payload: { title: string; content: string; timestamp_label?: string }
  ) {
    return request<SavedNoteItem>(`/videos/${videoId}/notes`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deleteSavedNote(videoId: string, noteId: string) {
    return request<void>(`/videos/${videoId}/notes/${noteId}`, {
      method: "DELETE",
    });
  },

  // Admin: API Usage & Quota Monitoring
  getAdminApiUsage() {
    return request<AdminAPIUsageResponse>("/admin/api-usage");
  },
  updateAdminApiLimits(payload: {
    provider: string;
    requests_limit_daily: number;
    tokens_limit_daily: number;
  }) {
    return request<{
      provider: string;
      requests_limit_daily: number;
      tokens_limit_daily: number;
    }>("/admin/api-limits", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },
  getAdminAIRouting() {
    return request<{
      primary_provider: string;
      gemini_model: string;
      openai_model: string;
      gemini_configured: boolean;
      openai_configured: boolean;
    }>("/admin/ai-routing");
  },
  updateAdminAIRouting(payload: {
    primary_provider?: string;
    gemini_model?: string;
    openai_model?: string;
  }) {
    return request<{
      primary_provider: string;
      gemini_model: string;
      openai_model: string;
      gemini_configured: boolean;
      openai_configured: boolean;
    }>("/admin/ai-routing", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },
  testAdminAPIs() {
    return request<{
      gemini: {
        configured: boolean;
        working: boolean;
        model: string;
        latency_ms: number | null;
        detail: string;
      };
      openai: {
        configured: boolean;
        working: boolean;
        model: string;
        latency_ms: number | null;
        detail: string;
      };
    }>("/admin/test-apis", {
      method: "POST",
    });
  },

  getStreamSourceUrl(videoId: string) {
    const token = getStoredToken();
    const origin = getApiOrigin();
    return `${origin}/api/v1/videos/${videoId}/stream-source${token ? `?token=${encodeURIComponent(token)}` : ""}`;
  },

  // Files
  getDownloadUrl(fileDownloadPath: string) {
    const token = getStoredToken();
    const origin = getApiOrigin();
    const sep = fileDownloadPath.includes("?") ? "&" : "?";
    return `${origin}${fileDownloadPath}${token ? `${sep}token=${encodeURIComponent(token)}` : ""}`;
  },
};
