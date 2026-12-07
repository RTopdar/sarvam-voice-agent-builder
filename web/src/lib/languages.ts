// Mirrors src/vap/core/sarvam_langs.py
/** Display names keyed by language code. */
export const LANGUAGES: Record<string, string> = {
  "en-IN": "English", "hi-IN": "Hindi", "bn-IN": "Bengali", "ta-IN": "Tamil", "te-IN": "Telugu", "kn-IN": "Kannada",
  "ml-IN": "Malayalam", "mr-IN": "Marathi", "gu-IN": "Gujarati", "pa-IN": "Punjabi", "od-IN": "Odia", "as-IN": "Assamese",
};
/** The codes of LANGUAGES, in the same order. */
export const LANGUAGE_CODES = Object.keys(LANGUAGES);
