// Site facts that only Janaagraha can supply. Fill these in; the About page,
// the beta banner and the footer read them. Until a value is set, About shows
// a visible "Not yet published" note for it, so a gap is never hidden.
export const SITE = {
  // Tally form for corrections and feedback. The page address is passed as
  // the hidden field "page" (add a hidden field named "page" in Tally).
  reportForm: 'https://tally.so/r/NqDG10',
  owner: 'Janaagraha',           // who publishes the site
  contact: 'publicexpenditure2026@gmail.com', // shown on About
  licence: null,                 // e.g. { name: 'CC BY 4.0', url: 'https://creativecommons.org/licenses/by/4.0/' }
  // People outside the owner who contributed, named on About.
  credits: ['Ayush', 'Sriram', 'Vivek Matthew'],
  terms: null,                   // Terms of use, as agreed with Janaagraha: an HTML string of <p> paragraphs
};

// Link to the correction form, carrying the page the reader is on.
export const reportHref = () => SITE.reportForm
  ? `${SITE.reportForm}${SITE.reportForm.includes('?') ? '&' : '?'}page=${encodeURIComponent(location.href)}`
  : '#/about#corrections';
