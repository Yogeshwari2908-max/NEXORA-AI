export interface User {
  id: string;
  name: string;
  email: string;
  bio?: string | null;
  preferences: Record<string, unknown>;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Tag {
  id: string;
  name: string;
  is_ai_suggested: boolean;
}

export interface Collection {
  id: string;
  name: string;
  description?: string | null;
  color: string;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export type ProcessingStatus = "uploaded" | "processing" | "indexed" | "failed";

export interface DocumentItem {
  id: string;
  title: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  file_hash: string;
  processing_status: ProcessingStatus;
  error_message?: string | null;
  summary?: string | null;
  word_count: number;
  page_count: number;
  chunk_count: number;
  access_count: number;
  collection_id?: string | null;
  collection_name?: string | null;
  tags: Tag[];
  is_bookmarked: boolean;
  metadata_json: Record<string, unknown>;
  last_accessed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentChunk {
  id: string;
  chunk_index: number;
  page_number?: number | null;
  token_count: number;
  chunk_text: string;
}

export interface DocumentDetail extends DocumentItem {
  extracted_text?: string | null;
  chunks: DocumentChunk[];
}

export interface DocumentListResponse {
  items: DocumentItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface BookmarkItem {
  id: string;
  document_id: string;
  note?: string | null;
  created_at: string;
  document: DocumentItem;
}

export interface Citation {
  document_id: string;
  document_title: string;
  chunk_id: string;
  page_number?: number | null;
  score: number;
  excerpt: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  created_at: string;
}

export interface ChatResponse {
  conversation_id: string;
  conversation_title: string;
  message: ChatMessage;
  follow_up_questions: string[];
  grounded: boolean;
}

export interface ConversationSummary {
  id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  messages: ChatMessage[];
  created_at: string;
  updated_at: string;
}

export interface SearchResultItem {
  chunk_id: string;
  document_id: string;
  document_title: string;
  file_type: string;
  collection_name?: string | null;
  tags: string[];
  page_number?: number | null;
  score: number;
  semantic_score: number;
  lexical_score: number;
  excerpt: string;
  highlighted_excerpt: string;
  created_at: string;
}

export interface SearchResponse {
  query: string;
  mode: string;
  total: number;
  results: SearchResultItem[];
}

export interface SearchHistoryItem {
  id: string;
  query: string;
  search_mode: string;
  results_count: number;
  created_at: string;
}

export interface GraphNode {
  id: string;
  label: string;
  entity_type: "document" | "topic" | "concept" | "keyword" | string;
  document_id?: string | null;
  description?: string | null;
  is_ai_generated: boolean;
  connection_count: number;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship_type: string;
  confidence: number;
  is_ai_generated: boolean;
  evidence?: string | null;
}

export interface KnowledgeGraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface RelatedDocumentItem {
  document_id: string;
  title: string;
  file_type: string;
  similarity_score: number;
  shared_topics: string[];
  reason: string;
}

export interface SummarizeResponse {
  document_id: string;
  document_title: string;
  mode: string;
  summary: string;
  key_takeaways: string[];
}

export interface NotesResponse {
  document_id: string;
  document_title: string;
  sections: { heading: string; bullets: string[] }[];
  definitions: { term: string; definition: string }[];
  highlighted_concepts: string[];
}

export interface Flashcard {
  id: string;
  document_id: string;
  document_title?: string | null;
  deck_name: string;
  question: string;
  answer: string;
  difficulty: "easy" | "medium" | "hard";
  review_count: number;
  mastery_score: number;
  created_at: string;
}

export interface QuizQuestion {
  id: string;
  question_type: "mcq" | "short_answer";
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
  source_excerpt?: string | null;
}

export interface Quiz {
  id: string;
  document_id?: string | null;
  title: string;
  questions: QuizQuestion[];
  score?: number | null;
  total_questions: number;
  completed_at?: string | null;
  created_at: string;
}

export interface QuizSubmitResponse {
  quiz_id: string;
  score: number;
  correct_count: number;
  total_questions: number;
  results: {
    question_id: string;
    user_answer: string;
    correct_answer: string;
    is_correct: boolean;
    explanation: string;
  }[];
}

export interface CompareDocumentsResponse {
  document_a_id: string;
  document_a_title: string;
  document_b_id: string;
  document_b_title: string;
  semantic_similarity: number;
  shared_concepts: string[];
  similarities: string[];
  differences: string[];
  potential_conflicts: string[];
  synthesis: string;
}

export interface AnalyticsOverview {
  total_documents: number;
  indexed_documents: number;
  total_chunks: number;
  total_words: number;
  total_collections: number;
  total_bookmarks: number;
  total_flashcards: number;
  total_quizzes: number;
  total_ai_messages: number;
  total_searches: number;
  documents_by_type: Record<string, number>;
  most_used_collections: {
    id: string;
    name: string;
    color: string;
    document_count: number;
    word_count: number;
  }[];
  frequently_searched_topics: { topic: string; count: number }[];
  top_concepts: { topic: string; count: number }[];
  growth_timeline: {
    date: string;
    documents: number;
    chunks: number;
    words: number;
    queries: number;
  }[];
  most_accessed_documents: {
    id: string;
    title: string;
    file_type: string;
    processing_status: string;
    word_count: number;
    access_count: number;
    created_at: string;
  }[];
  recent_documents: {
    id: string;
    title: string;
    file_type: string;
    processing_status: string;
    word_count: number;
    access_count: number;
    created_at: string;
  }[];
  insights: { title: string; description: string; category: string }[];
}

export interface ActivityItem {
  id: string;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  details: Record<string, unknown>;
  created_at: string;
}
