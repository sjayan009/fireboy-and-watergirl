/**
 * Contribute: say yes (or stop) to recording how you play, for training the
 * AI partner. The rules live in `contribute.ts` and the migration
 * `20261205000000_play_contributions.sql`; this screen is the consent itself,
 * so it says plainly what is kept, what is not, what it is for and how to
 * take it back, before anything is recorded.
 *
 * Signed out is fine: a guest's recordings go through an anonymous user that
 * only this feature can use, so testers need no account.
 */
import { auth } from "../auth.js";
import { captcha } from "../captcha.js";
import { card, el, form, link, note } from "../ui/dom.js";
import { consent, giveConsent, sentCount, waiting, withdraw } from "../contribute.js";

const WHAT = [
  "The level, and which keys each character had held down on every frame",
  "Whether the level was won, lost or left",
  "For Local Play, whether one person or two are at the keyboard",
];
const NOT = "No names, emails, chat, voice or video are kept with a recording.";

export function contributeScreen(host: HTMLElement): () => void {
  let check: ReturnType<typeof captcha> | null = null;
  const render = () => {
    check?.remove();
    check = null;
    host.replaceChildren(consent() ? onCard() : askCard());
  };

  const askCard = () => {
    const guest = auth().stage !== "in";
    if (guest) check = captcha();
    const players = el("select", { class: "pick", required: true },
      el("option", { value: "2" }, "Two people, one on each character"),
      el("option", { value: "1" }, "One person playing both characters"));
    const age = el("input", { type: "checkbox", required: true });
    return card("Help Train the AI Partner",
      note("Turn this on and the games you play here are recorded so an AI partner can learn how people " +
           "actually play together. It's off until you turn it on, and you can stop it any time."),
      el("p", { class: "note" }, el("strong", {}, "What a recording holds")),
      el("ul", { class: "note" }, ...WHAT.map((w) => el("li", {}, w))),
      note(NOT),
      note("Recorded: Local Play (Two Players) and online games. An online game is kept only if both players " +
           "turned this on, because it holds both players' keys."),
      note("Used to train and test the AI partner on this site, and possibly in research based on it, " +
           "including a published, anonymous dataset of recordings."),
      form({
        submit: "Start Contributing",
        captcha: check?.node,
        children: [
          el("label", { class: "field" }, el("span", {}, "Who plays Local Play on this device?"), players),
          el("label", { class: "check" }, age, el("span", {}, "I am 13 or older")),
        ],
        footer: note("Stopping deletes every recording you sent. See the ",
                     link("Privacy Policy", "legal/privacy.html"), "."),
        onSubmit: async () => {
          await giveConsent(players.value === "1" ? 1 : 2, () => check ? check.token() : Promise.resolve(undefined));
          render();
        },
      }),
    );
  };

  const onCard = () => {
    const c = consent()!;
    const count = note("Checking how many recordings you've sent…");
    void sentCount().then((n) => {
      const queued = waiting();
      count.textContent = (n === null ? "Couldn't reach the server just now." : `${n} sent`) +
        (queued ? ` · ${queued} waiting to send` : "");
    });
    const stop = el("button", { class: "ghost", type: "button" }, "Stop and Delete My Recordings");
    const error = el("p", { class: "error", role: "alert" });
    error.hidden = true;
    stop.onclick = async () => {
      // Irreversible, so it asks: this is the one place a slip would lose something.
      if (!confirm("Stop contributing and delete every recording you sent? This can't be undone.")) return;
      stop.disabled = true;
      try {
        await withdraw();
        render();
      } catch (e) {
        error.textContent = (e as Error).message;
        error.hidden = false;
        stop.disabled = false;
      }
    };
    return card("Contributing Is On",
      note(`Thank you. Your games are being recorded ${auth().stage === "in" ? "for this account" : "on this device, as a guest"}` +
           `; Local Play counts as ${c.players === 2 ? "two people" : "one person playing both"}.`),
      count,
      el("div", { class: "contribute-actions" }, el("a", { class: "primary button-link", href: "#/play" }, "Play"), stop),
      error,
      note("Stopping deletes everything you sent, right away. See the ",
           link("Privacy Policy", "legal/privacy.html"), "."));
  };

  render();
  return () => check?.remove();
}
