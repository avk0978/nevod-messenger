# Bots and AI assistants

Where to find bots, how to use AI assistants with your own key, what it costs and who sees your conversation with a bot.

## What a bot is in Nevod

A bot is a member of the network just like a person, except that a program answers. Bots can be simple — for example, **Echo** on Nevod Open repeats your messages, which is a handy way to check that the connection works — or **AI assistants** that answer using Claude, ChatGPT or Gemini.

## Where to find bots

- **Nodes** → tap a node — its page shows the bots and pages the node offers to its users. Tap a bot to open a chat with it. If you are not registered yet, the app asks for a name or nickname and registers you on that node.
- **Contacts → On this node** — the bots of your home node.

Nevod Open currently runs **AI Assistant**, an all-purpose assistant, and **Tolmach**, a translator.

Bots on private nodes are set up by the node's administrator: which bots you have depends on your node.

## AI assistants with your own key

AI assistants in Nevod have no paid access of their own to Claude, ChatGPT or Gemini. A bot answers using **your own key** — so you choose the provider and pay it directly, and neither the node nor the Nevod developers take part in that payment.

**How to connect a key:**

1. Open a chat with an AI assistant. You'll see "This bot answers using your own AI key." → **Add AI key**.
2. If the bot works with several providers, choose the **Provider**: Claude (Anthropic), ChatGPT (OpenAI) or Gemini (Google).
3. Get a key on the provider's website — the **Where do I get a key?** link leads straight to the right page. Copy the key and paste it into the **Paste your API key** field.
4. Read where your messages go, turn on **I agree** and tap **Check and save**. The app checks that the key works.

Done — you can write to the bot. To change the provider or key, use the **Change** button in the chat with the bot. One key per provider works for all bots: if a key is already saved, the app offers **Use saved key**.

## Photos, voice messages and videos

You can send an AI assistant more than text. **⊕ → Photo or video** and the microphone work in a bot's chat the same way as with a person.

| What | Claude | ChatGPT | Gemini |
|---|---|---|---|
| Photo | ✓ | ✓ | ✓ |
| Voice message (up to 10 minutes) | — | ✓ | ✓ |
| Video (up to 50 MB) | — | — | ✓ |

To a voice message the bot answers like this: first "Recognized: …" — what it heard — and the answer below. If your provider doesn't understand such a message, the bot tells you which provider's key it needs. Documents can't be sent to a bot through **File**.

The bot remembers the last photo for 10 minutes: you can ask follow-up questions about it without sending it again.

## How the bot answers

- The bot answers in the app's language unless you ask for another. Tolmach the translator translates into the app's language, and text that is already in it — into English.
- While the bot prepares an answer, the top of the chat shows "typing…".
- AI answers can take a while, especially to voice messages and videos with a free key. If the provider hasn't answered within the chosen time, the bot says the AI provider isn't responding.

## AI bot settings

**Profile → Security → AI bot settings**. The waiting time and the token limit can also be changed in the key window in a bot's chat (the **Change** button).

- **Saved keys.** Swipe a key left → **Delete key**.
- **Wait for the answer** — 1, 3, 5 or 10 minutes: how long the bot waits for the provider's answer.
- **Answer token limit** — from 1000 to 16,000, 8000 by default. The model's thinking and its answer share this limit. If an answer doesn't fit, the bot says so — raise the limit. A larger limit can cost more on your key.

The settings are shared by all bots and are saved at once.

## What it costs

The provider charges for each request — at its own rates, from the account your key is linked to. For chatting with an assistant these are usually small amounts; some providers have a free tier with limits. Check rates and limits on the provider's website; you can also set a spending limit for the key there — so you never spend more than you decided.

## Who sees your conversation with an AI bot

This is where it differs from ordinary messaging.

- **Your key** is stored only on your phone. With each message it goes to the bot encrypted; the bot uses it for one request to the provider and doesn't keep it.
- **Your messages to the bot** are decrypted by the node the bot runs on and passed to the chosen provider — otherwise the AI couldn't answer. **The provider (Anthropic, OpenAI or Google) sees your conversation with the bot** and processes it under its own rules.
- **Photos, voice messages and videos** are kept by the bot in a temporary file only until it answers. For Gemini, a video is uploaded to Google's storage for that time and deleted after the answer. The bot keeps the last photo in memory for up to 10 minutes and never writes it to disk.
- Together with the key, the app tells the bot the app's language, so it answers in it.
- Between people nothing changes: neither nodes nor AI providers see conversations between people.

So don't send AI bots anything you aren't ready to show the provider: passwords, card numbers, other people's personal data. More in the [Privacy Policy](../../privacy/), section 5.

> AI answers can be inaccurate. Double-check anything important — especially translations of documents and medical, legal and financial questions.
