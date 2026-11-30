export type ScriptPreference = "arabic" | "latin" | "both";

export interface Me {
  id: string;
  email: string;
  role: "student" | "content_editor" | "language_reviewer" | "admin";
  is_staff: boolean;
  profile: { display_name: string; bio: string | null; country: string | null; timezone: string };
  preferences: {
    native_language: string | null;
    interface_language: string;
    explanation_language: string;
    prior_arabic: string | null;
    self_reported_level: string | null;
    motivation: string | null;
    script_preference: ScriptPreference;
    daily_goal_minutes: number;
    placement_level: string | null;
    onboarding_completed: boolean;
  };
  plan: "free" | "premium" | "institutional";
  subscription: {
    plan: string;
    status: string;
    provider: string;
    is_development: boolean;
    current_period_end: string | null;
  } | null;
  created_at: string;
}

export interface Review {
  status: string;
  verified: boolean;
}

export interface Audio {
  id: number;
  url: string;
  native_speaker: boolean;
  speaker_label?: string | null;
}

export interface Vocab {
  id: number;
  arabic: string;
  transliteration: string;
  transliteration_variants: string[];
  arabic_variants: string[];
  meaning: string;
  part_of_speech: string | null;
  msa_equivalent: string | null;
  notes: string;
  register: string | null;
  gender_form: string | null;
  tags: string[];
  audio: Audio | null;
  review: Review;
}

export interface Example {
  id: number;
  arabic: string;
  transliteration: string;
  translation: string;
  speaker: string | null;
  notes: string;
  audio: Audio | null;
  review: Review;
}

export interface GrammarTopic {
  id: number;
  slug: string;
  title: string;
  explanation: string;
  examples: { arabic: string; transliteration: string; translations: Record<string, string> }[];
  level: string | null;
  review: Review;
}

export interface Option {
  id: string;
  text: string;
  latn?: string;
}

export interface ExercisePayload {
  question?: string;
  options?: Option[];
  answer_format?: "choice" | "text";
  source?: { text: string; script: "ar" | "latn" | "en"; latn?: string };
  target?: "en" | "emirati";
  sentence?: { ar: string; latn: string };
  translation?: string;
  tiles?: string[];
  script?: string;
  left?: Option[];
  right?: Option[];
  prompt?: { ar?: string; latn?: string; en?: string };
  audio_text?: string;
  task?: string;
  suggested_words?: string[];
  context?: { speaker: string; ar: string; latn: string; en: string }[];
  generated?: boolean;
  vocab_id?: number;
}

export interface Exercise {
  id: number;
  type: string;
  instruction: string;
  payload: ExercisePayload;
  hint_count: number;
  skill_tags: string[];
  difficulty: number;
  points: number;
  audio: Audio | null;
  review: Review;
}

export interface DiffToken {
  token: string;
  status: "ok" | "missing" | "extra" | "wrong" | "misspelled";
  expected?: string;
}

export interface GradeResult {
  verdict: "correct" | "accepted_variant" | "spelling_variant" | "partial" | "incorrect";
  passed: boolean;
  score: number;
  message: string;
  expected: { text: string; script: string }[];
  explanation: string;
  diff: DiffToken[];
  notes: string[];
  details: {
    criteria?: { id: string; description: string; met: boolean; required: boolean }[];
    analysis?: Analysis | null;
    wrong?: string[];
    correct_pairs?: Record<string, string>;
    word_count?: number;
    min_words?: number;
    known_error?: boolean;
  };
  xp?: number;
  first_attempt?: boolean;
}

export interface LexCard {
  id: number;
  kind: string;
  arabic: string;
  transliteration: string;
  meaning: string;
  msa_equivalent: string | null;
  status: string;
  verified: boolean;
}

export interface AnalysisIssue {
  type: "spelling_variant" | "msa" | "spelling" | "unverified";
  severity: "info" | "suggestion" | "error" | "unverified";
  text: string;
  suggestion: string | null;
  message: string;
}

export interface AnalysisToken {
  text: string;
  status: "ok" | "spelling_variant" | "msa" | "misspelled" | "unverified" | "clitic";
  entry?: LexCard;
  issue?: AnalysisIssue;
  suggestions?: LexCard[];
}

export interface Analysis {
  script: "ar" | "latn" | "none";
  tokens: AnalysisToken[];
  issues: AnalysisIssue[];
  natural_alternative: (LexCard & { similarity: number }) | null;
  known_ratio: number;
}

export interface SessionData {
  session_id: string;
  kind: "lesson" | "review";
  lesson_id: number | null;
  title: string;
  exercises: Exercise[];
}

export interface Stats {
  total_xp: number;
  today_xp: number;
  daily_goal_xp: number;
  daily_goal_met: boolean;
  streak: number;
  longest_streak: number;
  practised_today: boolean;
  week: { date: string; weekday: string; xp: number }[];
  week_xp: number;
  lessons_completed: number;
  exercises_answered: number;
  first_try_accuracy: number;
  due_reviews: number;
}

export interface AchievementT {
  code: string;
  title: string;
  description: string;
  icon: string;
  earned?: boolean;
  earned_at?: string | null;
}

export interface CompletionResult {
  session_id: string;
  kind: string;
  lesson_title: string | null;
  score: number;
  xp_earned: number;
  completion_bonus: number;
  mistakes: { exercise: Exercise | null; your_answer: unknown; feedback: GradeResult }[];
  new_achievements: AchievementT[];
  stats: Stats;
}

export interface PathLesson {
  id: number;
  slug: string;
  title: string;
  description: string;
  estimated_minutes: number;
  xp_reward: number;
  difficulty: number;
  status: "not_started" | "in_progress" | "completed";
  best_score: number;
  unlocked: boolean;
  requires_premium: boolean;
  review: Review;
}

export interface CoursePath {
  course: { id: number; slug: string; title: string; description: string };
  plan: string;
  next_lesson_id: number | null;
  preview_unreviewed_content: boolean;
  levels: {
    id: number;
    code: string;
    title: string;
    description: string;
    outcomes: string[];
    cefr_inspired: string | null;
    lesson_count: number;
    completed_count: number;
    in_development: boolean;
    units: { id: number; slug: string; title: string; description: string; lessons: PathLesson[] }[];
  }[];
}

export type TutorBlock =
  | { type: "text"; text: string }
  | { type: "notice"; level: "unverified" | "info" | "culture"; text: string }
  | { type: "arabic"; arabic: string; transliteration: string | null; translation: string | null; label: string | null; verified: boolean | null }
  | { type: "lexicon"; entries: LexCard[] }
  | { type: "grammar"; slug: string; title: string; markdown: string; verified: boolean }
  | { type: "corrections"; script: string; tokens: AnalysisToken[]; items: AnalysisIssue[] }
  | { type: "scenario"; title: string; setting: string; role: string; goal: string; cultural_notes: string; steps: number; verified: boolean }
  | { type: "scenario_suggestions"; items: { id: number; title: string }[] }
  | { type: "weaknesses"; items: { skill: string; label: string; errors: number; successes: number }[] }
  | { type: "exercise"; index: number; total: number; exercise: Exercise }
  | { type: "grade"; exercise_id: number; result: GradeResult }
  | { type: "llm"; text: string; model: string; unverified_arabic: string[] };

export interface TutorMessageT {
  id: number;
  role: "user" | "tutor";
  content: string;
  data: {
    blocks?: TutorBlock[];
    provider?: string;
    grounding?: { kind: string; id: number }[];
    validation?: { unverified: string[]; accepted: boolean } | null;
    events?: { type: string; xp?: number }[];
    response?: unknown;
    action?: string;
  };
  created_at: string;
}

export interface Conversation {
  id: string;
  mode: string;
  title: string;
  scenario_id: number | null;
  state: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  completed: boolean;
  messages?: TutorMessageT[];
}
