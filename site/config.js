// Site facts that only Janaagraha can supply. Fill these in; the About page,
// the beta banner and the footer read them. Until a value is set, About shows
// a visible "Not yet published" note for it, so a gap is never hidden.
export const SITE = {
  // Tally form for corrections and feedback. The page address is passed as
  // the hidden field "page" (add a hidden field named "page" in Tally).
  reportForm: 'https://tally.so/r/NqDG10',
  // Work page: "Report on Sahaaya (1533)", for problems with the work
  // itself (poor quality, damage). Separate from reportForm, which is for
  // mistakes on this site. CHECK this address against the official GBA
  // site before publishing: a web search found it, no official page confirmed it.
  sahaaya: 'https://support.bbmpgov.in/ehelpline',
  // Work page: "Add a photo". A form with a file upload (e.g. Tally) where a
  // person on site sends a photo of the work. Photos go to the team and are
  // reviewed before any appear on the site. The page address and the job
  // number are passed as hidden fields "page" and "job". Until set, the
  // button shows but does nothing.
  photoForm: null,
  owner: 'Janaagraha',           // who publishes the site
  contact: 'publicexpenditure2026@gmail.com', // shown on About
  licence: null,                 // e.g. { name: 'CC BY 4.0', url: 'https://creativecommons.org/licenses/by/4.0/' }
  // People outside the owner who contributed, named on About.
  credits: ['Ayush', 'Sriram', 'Vivek Matthew'],
  terms: null,                   // Terms of use, as agreed with Janaagraha: an HTML string of <p> paragraphs. Hidden until set.
  // Corrections log, shown on About when not empty: [{ date: 'YYYY-MM-DD', what: 'plain words' }]
  corrections: [],
};

// Link to the correction form, carrying the page the reader is on.
export const reportHref = () => SITE.reportForm
  ? `${SITE.reportForm}${SITE.reportForm.includes('?') ? '&' : '?'}page=${encodeURIComponent(location.href)}`
  : '#/about#corrections';
