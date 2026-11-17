// "Ask about your ward" (17 Nov 2026): the 12 Nov chat prototype, back as an
// experiment linked from the footer only. Design: chat/DESIGN.md. The AI
// (api/ask.js) only names one of four questions and copies the place words;
// every answer is built from this site's ward files (site/chat.js).
import { get, setTitle } from '../ui.js';
import { mountChat } from '../chat.js';

export async function vAsk(p, main) {
  setTitle('Ask about your ward');
  main.innerHTML = `
  <article class="v2 page narrow">
    <h1>Ask about your ward</h1>
    <p class="warn">Experimental. An AI model reads your question and picks one of four questions. Every figure in the answer comes from this site’s records, not from the AI.</p>
    <div class="v2-chat" id="chat"></div>
  </article>`;
  mountChat(main.querySelector('#chat'), get);
}
