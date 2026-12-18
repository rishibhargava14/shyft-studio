/* Generated from Pydantic models by packages/schemas/gen.mjs. Do not edit. */

export type SessionId = string;
export type QuestionId = string;
export type Format =
  | "chips_single"
  | "chips_multi"
  | "this_or_that"
  | "slider"
  | "voice_or_text"
  | "photo_request"
  | "list_builder"
  | "confirm_card"
  | "hours_picker";
export type Title = string;
export type Help = string | null;
export type Value = string;
export type Label = string;
export type Preview = {
  [k: string]: unknown;
} | null;
export type Options = OptionOut[];
export type Slider = {
  [k: string]: string;
} | null;
export type SummaryPoints = string[];
export type ProgressText = string;
export type QuestionsAsked = number;
export type RemainingEstimate = number;
export type CanSkip = boolean;
export type Language = "en" | "hi";
export type Done = boolean;

export interface Question {
  session_id: SessionId;
  question_id: QuestionId;
  format: Format;
  title: Title;
  help?: Help;
  options?: Options;
  slider?: Slider;
  prefill?: unknown;
  summary_points?: SummaryPoints;
  progress_text: ProgressText;
  questions_asked: QuestionsAsked;
  remaining_estimate: RemainingEstimate;
  can_skip?: CanSkip;
  language?: Language;
  done?: Done;
}
export interface OptionOut {
  value: Value;
  label: Label;
  preview?: Preview;
}
