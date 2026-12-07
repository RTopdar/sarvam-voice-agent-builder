# Voice manual QA checklist

This checklist covers what automated tests cannot prove: real microphones, real speakers, real browsers and real speech. A person with a microphone and headphones runs it. Automated tests do not replace it.

## Who runs this and what it costs

- **Run it on your own computer, with headphones and a working microphone.** Use Chrome or Firefox.
- **Most steps cost nothing.** Making a voice call uses the live Sarvam speech and language services, so each call costs a little real money (paid in rupees). Keep calls short.
- **The optional script `scripts/live/check_ws_call.py` costs real money.** It makes one real call of up to 30 seconds and is capped at INR 1. It runs only when you set `VAP_LIVE=1`. See the last section.

## Results table

Fill in one row per item. Write **Pass**, **Fail** or **N/A** in the Result column. If an item fails, write what you saw in Notes and report it (see "If something fails").

| # | Item | Result | Tester | Date | Notes |
|---|------|--------|--------|------|-------|
| 1 | Microphone permission prompt and the denied path (Chrome) | | | | |
| 2 | Microphone permission prompt and the denied path (Firefox) | | | | |
| 3 | Production build loads the audio worklet | | | | |
| 4 | Greeting heard within 2 seconds of Start | | | | |
| 5 | First words are not clipped ("four five seven") | | | | |
| 6 | Partial transcript updates in place | | | | |
| 7 | Interrupting stops audio within about 300 ms; bubble marked interrupted | | | | |
| 8 | Laptop speakers without headphones: self-interruption check | | | | |
| 9 | Handoff: announcement, then the new agent's check-in, and the banner | | | | |
| 10 | Digit read-back happens before any action | | | | |
| 11 | Hindi caller: Devanagari transcript and Hindi speech | | | | |
| 12 | Bengali agent: Bengali transcript and speech | | | | |
| 13 | Turn chips show ₹ and gap; conversation detail matches; latency page gap card appears | | | | |
| 14 | Call longer than 15 minutes (or short token TTL) keeps working | | | | |
| 15 | Network unplugged mid-call ends the call cleanly with a message | | | | |
| 16 | Two tabs plus a sixth concurrent call shows "too many calls" | | | | |
| 17 | Langfuse: one session per conversation, one trace per turn, a handoff event, no caller name | | | | |

**Tester:** ______________________  **Date:** ______________________  **Build / commit:** ______________________

## Before you start: start the app

You need Docker, Node.js 22 or newer, and `uv` installed. The README has the full list.

1. Open a terminal in the project folder (`/home/rounak/Desktop/Projects/sarvam-voice-usecase`).
2. Run:

   ```bash
   bash scripts/dev.sh
   ```

   (`make dev` does the same.) The first run takes a few minutes.
3. Wait for these lines in the terminal:
   - `UI:       http://localhost:5173`
   - `API docs: http://localhost:8000/docs`
4. If the script prints a generated admin password, copy it now. It is shown only once. If you set `ADMIN_EMAIL` and `ADMIN_PASSWORD` yourself, use those.
5. Set your Sarvam API key before the call tests. The app runs without it, but voice calls need it. Put it in the `.env` file as `SARVAM_API_KEY=...` (the setup creates `.env` for you). Then stop the script (Ctrl-C) and start it again.
6. Open **http://localhost:5173** in Chrome. Sign in with the admin email (default `admin@example.com`) and the password.

**If the script stops with an error:**
- "port 8000 is already in use" or "port 5173 is already in use": another program is using that port. Close it, then run the script again.
- "'docker' not found" or Postgres not healthy: start Docker Desktop, then run the script again.
- "node >= 22 required": install Node.js 22 or newer.
- Other errors: read the last lines of `.run/api.log` in the project folder.

**Seeded data:** the script loads a demo app called **Demo Bank Support**. It has an English and Hindi (hi-IN) front desk and department agents. A **Bengali** agent is seeded with it. You can also find the Bengali agent under the **Bangla Support** app. If the app list is empty, run `uv run python -m vap.cli seed-demo` in the project folder.

## Where to click

The left sidebar has three groups:

- **Build:** Apps, Templates.
- **Try:** **Talk to an agent** (this is where you make calls).
- **Monitor:** **Conversations** (past calls), **Latency** (timing numbers), Prices.

On the **Talk to an agent** page:
- Step 1: pick an **App** from the drop-down.
- Step 2: allow the microphone when the browser asks.
- Step 3: press **Start call**. Press **End call** to hang up.
- A **Use headphones** note is shown on the page. Read it before you test interruptions.

## Preparation for every item

- Use headphones unless the item says otherwise.
- Use a quiet room.
- Keep one Chrome window with the app open. Write your results in the table as you go.
- Each call starts with **Start call** and ends with **End call** (or the agent or network ends it).

---

## 1 and 2. Microphone permission (Chrome, then Firefox)

**Steps (allowed path):**
1. Sign out of the app's microphone permission for this site if you already allowed it (click the lock icon in the address bar, then reset the microphone setting for localhost).
2. Open **Talk to an agent**, pick an app, and press **Start call**.
3. The browser asks for microphone access. Click **Allow**.

**Expected:** The page shows the microphone level bar moving when you speak. The status text says **Listening — speak now**.

**Steps (denied path):**
1. Reset the microphone setting for `localhost` to **Block**.
2. Press **Start call** again.

**Expected:** A message appears: "Microphone blocked. Click the lock icon in the address bar and allow microphone access for this site, then press Start again." No call starts. After you allow the microphone, press **Start call** and the call works.

Do steps 1 and 2 separately in Chrome and in Firefox.

**If it fails:** if no prompt appears, check that the address is `http://localhost:5173`. If the wrong message appears, note it in the table.

## 3. Production build loads the audio worklet

**Steps:**
1. Stop the dev script (Ctrl-C).
2. In a terminal in the project folder, run:

   ```bash
   cd web && npm run build && npm run preview
   ```

3. Open the address the terminal prints (usually `http://localhost:4173`). Sign in. Go to **Talk to an agent** and start a call.

**Expected:** The build finishes with no errors. The call starts and you hear the greeting. The browser console (F12 > Console) shows no error about "audioWorklet" or failed to load a module.

**If it fails:** copy the console error into Notes. Stop `npm run preview` with Ctrl-C and run `bash scripts/dev.sh` again for the rest of the checks.

## 4. Greeting heard within 2 seconds of Start

**Steps:** Press **Start call**. Start a stopwatch when you press it.

**Expected:** The agent says hello. You hear it within 2 seconds. The **Latest timings** panel shows a **Greeting** value under 2000 ms.

**If it fails:** note the time you heard it and the Greeting number shown.

## 5. First words are not clipped

**Steps:**
1. Start a call and wait for the greeting to finish.
2. Stay silent for about 3 seconds.
3. Say clearly: **"four five seven"**.

**Expected:** The transcript shows "four five seven" (or the digits 4 5 7). The first word is not missing.

**If it fails:** note what the transcript shows, for example "five seven" without "four".

## 6. Partials update in place

**Steps:** Start a call. Speak a longer sentence, for example "I want to check my account balance please."

**Expected:** The caller's text appears and grows as you speak. It updates the same line. It does not create a new line for each word.

**If it fails:** note whether new lines appear for every word.

## 7. Interrupting mid-sentence

**Steps:**
1. Start a call. Ask a question that gets a long answer, for example "Tell me about your savings accounts."
2. While the agent is still speaking, say "stop" or "wait, stop" clearly.

**Expected:**
- The agent's voice stops within about 300 ms.
- The agent's bubble in the transcript shows the word **interrupted** in italics.
- The **Interruptions** count on the conversation goes up (see item 13 for where to see it).

**If it fails:** note whether the voice kept going, and roughly how long it took to stop.

## 8. Laptop speakers without headphones: self-interruption

**Steps:**
1. Take off the headphones. Use the laptop speakers at a normal volume.
2. Start a call. Do not speak. Let the agent talk for at least 20 seconds.

**Expected (good):** The agent finishes its sentences without cutting itself off.

**If it fails:** the agent interrupts itself because its own voice comes back through the microphone. Write in Notes that the agent interrupted itself, and how many times.

**Also record:**
- The setting `barge_in_min_speech_ms` (in `src/vap/core/config.py`, default **300** ms). This is the shortest sound that counts as you speaking. Do not change it during the test. Just note its value.
- Whether echo cancellation was on. The browser allows the microphone; echo cancellation is normally on by default. Write "on" or "unknown" in Notes.

## 9. Handoff

**Steps:**
1. Use the **Demo Bank Support** app. Start a call.
2. Say you want a department, for example "I want to talk about a loan."
3. Let the front desk transfer you.

**Expected, in order:**
1. The **outgoing** agent (the front desk) says a short announcement in its own voice.
2. The **incoming** agent speaks in its own voice (a different voice from the front desk). It asks "As per the info I received … am I correct?" or a close version of that.
4. A banner appears in the transcript that reads like **Front desk → Loan team** (names vary) with the announcement under it.

**If it fails:** note which voice spoke each part, and whether the banner appeared.

## 10. Digit read-back before any action

**Steps:**
1. Start a call on the **Demo Bank Support** app.
2. Say a number, for example "my account number is four five seven eight two."

**Expected:** The agent repeats the digits back to you and asks you to confirm **before** it does anything (such as looking up or changing an account).

**If it fails:** note whether the agent acted before repeating the digits.

## 11. Hindi caller

**Steps:**
1. Use an app that supports Hindi (the **Demo Bank Support** app has hi-IN). Start a call.
2. Speak in Hindi, for example "मेरे खाते का बैलेंस कितना है?"

**Expected:** The transcript shows Devanagari text (Hindi script). The agent answers in Hindi speech.

**If it fails:** note whether the transcript is Latin letters or wrong script, and whether the reply was in English.

## 12. Bengali agent

**Steps:**
1. Open the **Bangla Support** app (or the Bengali agent in the demo app). Start a call.
2. Speak Bengali, for example "আমার অ্যাকাউন্টের ব্যালেন্স কত?"

**Expected:** The transcript shows Bengali script. The agent answers in Bengali speech.

**If it fails:** note what you heard and what the transcript shows.

## 13. Turn chips, conversation detail, and latency page

**Steps:**
1. After one short call with 2 or 3 turns, look at the **Turn** chips under each agent turn on the **Talk to an agent** page.
2. Each chip shows:
   - **₹ amount computed** (or "price unknown" if a price is missing on the Prices page).
   - **gap** with a time, for example `gap 850 ms`.
   - **LLM TTFT** and **tokens** (hover to read the tooltip).
3. Go to **Conversations** in the sidebar. Click the call you just made.
4. On the conversation detail page, check that:
   - The turn table's **Response gap** column matches the gap chip you saw.
   - The **Greeting** column matches the greeting time.
   - The **Interrupted turns** card matches what you saw in item 7.
5. Go to **Latency** in the sidebar. Check that the **First reply gap p90** card and the **Later replies gap p90** card show a number (not "No data yet") after your call.

**Expected:** The numbers match across the three places. The latency page shows the gap cards.

**If it fails:** note which two numbers do not match, with the values.

## 14. Long call or short token TTL: refresh keeps the call alive

Choose one of these two ways.

**Option A (real time):** Keep one call going for more than 15 minutes. The agent should keep answering normally, and the call should not drop.

**Option B (faster):**
1. Stop the dev script (Ctrl-C).
2. Open `.env` in the project folder with a text editor. Set `ACCESS_TOKEN_TTL_MIN=2`. Save.
3. Run `bash scripts/dev.sh` again. Sign in again.
4. Make a call and keep talking for 3 to 5 minutes.

**Expected:** The call keeps working after the first 2 minutes. The app refreshes your sign-in in the background, so you do not see a sign-in prompt in the middle of the call.

Afterwards, set `ACCESS_TOKEN_TTL_MIN` back to `15` and restart the script.

**If it fails:** note the time when the call stopped and any message you saw.

## 15. Network unplugged mid-call

**Steps:**
1. Start a call and talk for a few turns.
2. Turn off Wi-Fi (or unplug the network cable) for about 10 seconds.
3. Turn the network back on after you see the message.

**Expected:** The call ends cleanly. The page shows a message that says the call ended or the connection was lost. The page does not freeze with a live-looking call. You can press **Start call** again after the network is back.

**If it fails:** note what the page showed, and whether it kept saying "Listening".

## 16. Two tabs plus a sixth concurrent call

**Steps:**
1. Open the **Talk to an agent** page in two Chrome tabs. Start a call in each tab (2 calls).
2. Start three more calls, from other windows or browsers that are signed in (5 calls total).
3. Start a sixth call.

**Expected:** The sixth call does not start. It shows: "Too many calls are in progress right now. Try again in a moment."

**Note:** the limit is 5 concurrent calls (`voice_max_concurrent_calls`, default 5). If a call from an earlier test is still open, end it first.

**If it fails:** note how many calls were running when the sixth started, and what message appeared.

## 17. Langfuse traces (optional)

Langfuse is an optional tracing tool on `http://localhost:3000`. It only works if you run it yourself and set the `LANGFUSE_*` keys in `.env`. If you do not run it, mark this item **N/A**.

**Steps:**
1. Make a call with two or three turns, including one handoff.
2. Open **http://localhost:3000** and find the project's traces.

**Expected:**
- One **session** for each conversation.
- One **trace** for each turn.
- A **handoff** event in the session.
- No caller name appears anywhere (the caller's name must not be shown in traces).

**If it fails:** note what is missing, or whether the caller's name is visible.

---

## If something fails

1. Write the item number, what you did, what you expected, and what you saw in the Notes column.
2. Save a screenshot if you can.
3. Report the failure to the developer. The developer records it as an incident in the bug log (`doc/bug/`).
4. Keep going with the next items if you can.

## Optional: the live call check script (costs real money)

`scripts/live/check_ws_call.py` makes one **real** voice call over the server's WebSocket, using the real Sarvam services. It is **not** free. It is capped at about **INR 1** and about 30 seconds. It does nothing unless you set `VAP_LIVE=1`.

Run it only when you are ready to spend that small amount.

1. Make sure the dev script is running (step "Before you start").
2. Set the variables in the same terminal, then run the script:

   ```bash
   export VAP_LIVE=1
   export ADMIN_EMAIL=admin@example.com
   export ADMIN_PASSWORD='the-admin-password'
   export SARVAM_API_KEY='your-sarvam-key'
   uv run python scripts/live/check_ws_call.py
   ```

   Replace the email, password and key with your own values. `BASE_URL` is optional; it defaults to `http://localhost:8000`.
3. **Expected:** the script prints that the call worked, with the events it received. The spend guard stops it at INR 1, so the cost is at most about one rupee.
4. **If you do not set `VAP_LIVE=1`:** the script skips and exits without spending anything.

Clear the variables afterwards (`unset VAP_LIVE ADMIN_PASSWORD SARVAM_API_KEY`).
