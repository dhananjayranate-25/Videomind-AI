export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface UserPreferences {
  id: string;
  user_id: string;
  theme: "dark" | "light";
  preferred_language: string;
  audio_chunk_seconds: number;
  frame_interval_seconds: number;
  auto_extract_frames: boolean;
  notifications_enabled: boolean;
  updated_at: string;
}

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  description: string | null;
  default_language: string;
  video_count: number;
  created_at: string;
  updated_at: string;
}

export interface CaptionTrack {
  language_code: string;
  language_name: string;
  is_auto_generated: boolean;
}

export interface YouTubeValidationResult {
  valid: boolean;
  video_id?: string | null;
  canonical_url?: string | null;
  error_code?: string | null;
  error_message?: string | null;
  title?: string | null;
  channel_name?: string | null;
  channel_id?: string | null;
  thumbnail_url?: string | null;
  duration_seconds: number;
  duration_formatted: string;
  original_language?: string | null;
  available_captions: CaptionTrack[];
  media_access_status: string;
  access_restriction_reason?: string | null;
  requires_authorized_upload: boolean;
}

export interface ProcessingJob {
  id: string;
  video_id: string;
  celery_task_id: string | null;
  queue_name: string;
  status: string;
  current_stage: string;
  progress_percent: number;
  total_segments: number;
  completed_segments: number;
  failed_segments: number;
  estimated_remaining_seconds: number | null;
  retry_count: number;
  max_retries: number;
  last_checkpoint_stage: string | null;
  last_checkpoint_segment_index: number;
  audio_chunk_seconds: number;
  frame_interval_seconds: number;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface VideoSegment {
  id: string;
  segment_index: number;
  segment_type: string;
  start_time_seconds: number;
  end_time_seconds: number;
  duration_seconds: number;
  start_timestamp: string;
  end_timestamp: string;
  status: string;
  retry_count: number;
  audio_storage_key: string | null;
  frame_storage_keys: string[];
  frame_timestamps: Array<{
    timestamp_seconds: number;
    timestamp_formatted: string;
    storage_key: string;
  }>;
  caption_excerpt: string | null;
  error_message: string | null;
  processed_at: string | null;
}

export interface GeneratedFile {
  id: string;
  video_id: string;
  job_id: string | null;
  file_type: string;
  file_name: string;
  mime_type: string;
  size_bytes: number;
  checksum_sha256: string | null;
  metadata_json: Record<string, unknown>;
  download_url: string | null;
  created_at: string;
}

export interface Video {
  id: string;
  owner_id: string;
  project_id: string | null;
  source_type: "youtube" | "upload";
  youtube_url: string | null;
  youtube_video_id: string | null;
  title: string;
  channel_name: string | null;
  channel_id: string | null;
  thumbnail_url: string | null;
  duration_seconds: number;
  duration_formatted: string;
  original_language: string | null;
  target_language: string;
  available_captions: CaptionTrack[];
  authorization_confirmed: boolean;
  media_access_status: string;
  access_restriction_reason: string | null;
  status: string;
  latest_job: ProcessingJob | null;
  created_at: string;
  updated_at: string;
}

export interface VideoDetail extends Video {
  segments: VideoSegment[];
  generated_files: GeneratedFile[];
}

export const SUPPORTED_LANGUAGES = [
  { code: "en", label: "English" },
  { code: "mr", label: "Marathi (मराठी)" },
  { code: "hi", label: "Hindi (हिन्दी)" },
  { code: "gu", label: "Gujarati (ગુજરાતી)" },
  { code: "ta", label: "Tamil (தமிழ்)" },
  { code: "te", label: "Telugu (తెలుగు)" },
  { code: "bn", label: "Bengali (বাংলা)" },
  { code: "kn", label: "Kannada (ಕನ್ನಡ)" },
  { code: "ml", label: "Malayalam (മലയാളം)" },
  { code: "pa", label: "Punjabi (ਪੰਜਾਬੀ)" },
  { code: "es", label: "Spanish" },
  { code: "fr", label: "French" },
  { code: "de", label: "German" },
  { code: "ja", label: "Japanese" },
  { code: "ko", label: "Korean" },
  { code: "zh", label: "Chinese (Mandarin)" },
  { code: "ar", label: "Arabic" },
  { code: "pt", label: "Portuguese" },
];

export interface TranscriptSegmentItem {
  id: string;
  segment_index: number;
  utterance_index: number;
  start_seconds: number;
  end_seconds: number;
  start_timestamp: string;
  end_timestamp: string;
  speaker_label: string;
  original_language: string;
  original_text: string;
  translated_text: string | null;
  is_unclear: boolean;
  confidence: number;
  technical_terms: string[];
}

export interface TranscriptData {
  video_id: string;
  original_language: string;
  target_language: string;
  total_utterances: number;
  coverage_percent: number;
  unclear_count: number;
  segments: TranscriptSegmentItem[];
  full_original_transcript: string;
  full_translated_transcript: string;
}

export interface VideoChapterItem {
  id: string;
  chapter_index: number;
  title: string;
  chapter_type: string;
  start_seconds: number;
  end_seconds: number;
  start_timestamp: string;
  end_timestamp: string;
  detailed_explanation: string;
  important_points: string[];
  related_questions: Array<{ question: string; answer: string }>;
  related_artifacts: Record<string, unknown>;
}

export interface TeachingTopicItem {
  topic_index: number;
  topic_title: string;
  start_timestamp: string;
  end_timestamp: string;
  what_teacher_introduced: string;
  why_teacher_introduced: string;
  teachers_definition: string;
  teachers_explanation: string;
  teachers_examples: string;
  teachers_practical_demo: string;
  teachers_questions: string;
  teachers_answers: string;
  connection_to_next_topic: string;
  instructor_original_explanation: string;
  ai_additional_explanation: string;
  ai_simplified_example: string;
}

export interface VideoAnalysisData {
  id: string;
  video_id: string;
  detected_language: string;
  language_settings: Record<string, string>;
  completeness_status: string;
  is_complete: boolean;
  total_expected_segments: number;
  covered_segments: number;
  coverage_percent: number;
  coverage_report: Record<string, unknown>;
  summaries: {
    quick_summary?: string;
    detailed_summary?: string;
    complete_summary?: string;
    chapter_wise_summary?: Array<{
      chapter_index: number;
      title: string;
      chapter_type: string;
      start_timestamp: string;
      end_timestamp: string;
      summary: string;
      key_points: string[];
    }>;
    topic_wise_summary?: Array<{
      topic_group: string;
      items: Array<{ title: string; timestamp: string; summary: string }>;
    }>;
    study_notes?: string[];
    important_points?: {
      definitions: string[];
      facts: string[];
      examples: string[];
      conclusions: string[];
    };
    interview_preparation?: Array<{
      question: string;
      answer: string;
      timestamp: string;
      topic: string;
    }>;
    completeness_verified?: boolean;
  };
  teaching: {
    available_styles?: Record<string, string>;
    topics?: TeachingTopicItem[];
    style_views?: Record<string, { label: string; narrative: string }>;
  };
  chapters: VideoChapterItem[];
  preserved_technical_terms: string[];
  active_summary_language: string;
  active_chapter_language: string;
  updated_at: string;
}

export interface ImageExtractionOptions {
  extract_important_images: boolean;
  extract_all_visual_scenes: boolean;
  extract_ppt_slides: boolean;
  extract_diagrams: boolean;
  extract_programming_screenshots: boolean;
  extract_charts_graphs: boolean;
  enable_image_explanation: boolean;
}

export interface ExtractedCodeBlockItem {
  id: string;
  block_index: number;
  programming_language: string;
  topic_name: string;
  source_method: string;
  start_seconds: number;
  video_timestamp: string;
  chapter_index: number | null;
  screenshot_storage_key: string | null;
  screenshot_download_url: string | null;
  is_ocr_uncertain: boolean;
  original_code: string;
  ai_reconstructed_code: string | null;
  ai_corrected_code: string | null;
  code_diff: string | null;
  final_working_code: string | null;
  explanation: Record<string, unknown>;
  active_language: string;
  created_at: string;
}

export interface ExtractedVisualItem {
  id: string;
  figure_number: number;
  title: string;
  visual_category: string;
  timestamp_seconds: number;
  timestamp_formatted: string;
  chapter_index: number | null;
  topic_name: string | null;
  image_storage_key: string;
  image_download_url: string | null;
  ocr_text: string | null;
  explanation_enabled: boolean;
  explanation: Record<string, unknown>;
  active_language: string;
  created_at: string;
}

export interface CodeAndVisualsData {
  video_id: string;
  code_blocks: ExtractedCodeBlockItem[];
  visuals: ExtractedVisualItem[];
  active_code_language: string;
  active_image_language: string;
}

export type ChatMode =
  | "ask_anything"
  | "simple_language"
  | "detailed"
  | "with_examples"
  | "interview_questions"
  | "mcqs"
  | "coding_questions"
  | "revision_notes"
  | "flashcards"
  | "compare_concepts";

export interface ChatSourceRef {
  chunk_type: string;
  timestamp_label: string;
  title: string;
  snippet: string;
  score: number;
}

export interface ChatMessageItem {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  mode: ChatMode;
  language: string;
  content: string;
  video_based_answer: string | null;
  additional_ai_knowledge: string | null;
  sources: ChatSourceRef[];
  not_found_in_video: boolean;
  created_at: string;
}

export interface ChatSessionItem {
  id: string;
  video_id: string;
  title: string;
  messages: ChatMessageItem[];
  created_at: string;
  updated_at: string;
}

export interface SavedNoteItem {
  id: string;
  video_id: string;
  title: string;
  content: string;
  timestamp_label: string | null;
  created_at: string;
}

export interface APIProviderUsage {
  provider: string;
  configured: boolean;
  requests_used_today: number;
  requests_limit_daily: number;
  requests_remaining_today: number;
  input_tokens_today: number;
  output_tokens_today: number;
  tokens_used_today: number;
  tokens_limit_daily: number;
  tokens_remaining_today: number | null;
  total_requests_all_time: number;
  total_tokens_all_time: number;
  errors_today: number;
}

export interface APIUsageLogItem {
  id: string;
  provider: string;
  model_name: string;
  operation: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  status: string;
  error_detail: string | null;
  created_at: string;
}

export interface AdminAPIUsageResponse {
  note: string;
  providers: APIProviderUsage[];
  recent_logs: APIUsageLogItem[];
}
