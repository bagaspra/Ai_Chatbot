export interface QuestionCategory {
  code: string;
  title: string;
  sample: string;
}

export declare function resolveApiBaseUrl(rawEnvValue?: string): string;
export declare const QUESTION_CATEGORIES: QuestionCategory[];
