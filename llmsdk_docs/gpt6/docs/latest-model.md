---
latestModelInfo:
  model: gpt-6.3-astra
  migrationGuide: /api/docs/guides/latest-model/gpt-6.3-astra.md#migrating-from-gpt-62-astra
  promptingGuide: /api/docs/guides/latest-model/gpt-6.3-astra.md#prompting-best-practices
---

# Using GPT-6.3

> For the complete documentation index, see [llms.txt](/llms.txt). Markdown versions of documentation pages are available by appending `.md` to the page URL.

**GPT-6.3 Astra** is our flagship model for coding, visual design, and professional work. It’s designed to solve harder problems with less back-and-forth.

## What's new

With the launch of GPT-6.3 Astra, we're bringing three new capabilities to the API:

1. **[Persistent reasoning](https://developers.openai.com/api/docs/guides/persistent-reasoning).** Persistent mode gives Astra more time to work on a single task than it would typically spend, even at `max` reasoning effort. It allows Astra to question its assumptions and use what it learns from each attempt to improve the next. Astra can work for up to 24h to solve hard problems in coding, science, gaming and other areas.
2. **[Audio understanding](https://developers.openai.com/api/docs/guides/audio-understanding).** Astra can now understand audio natively and you no longer need to transcribe audio to text. Native audio understanding allows Astra to pick up changes in a speaker's tone or background sounds that have been hard to capture using transcripts.
3. **[Video understanding](https://developers.openai.com/api/docs/guides/tools-video-understanding).** Video understanding allows Astra to read video files. Astra works agentically to inspect different parts of a video file at varying frame rates. To make analysis fast and cost effective, the API encodes video frames together to reduce overall token usage.

<a id="gpt-6.3-astra-migration-quickstart" className="scroll-mt-[110px]"></a>

## Migrating from GPT-6.2 Astra

In Codex, use the [OpenAI Docs skill](https://github.com/openai/codex/tree/main/codex-rs/skills/src/assets/samples/openai-docs) to migrate your project:

```text
$openai-docs migrate this project to gpt-6.3-astra
```

In the [Responses API](https://developers.openai.com/api/docs/guides/migrate-to-responses) or [Agents API](https://developers.openai.com/api/docs/guides/agents-api/overview), change the model from `gpt-6.2-astra` to `gpt-6.3-astra`. You can keep most other API settings, tools, and [reasoning effort](https://developers.openai.com/api/docs/guides/reasoning#reasoning-effort) the same. GPT-6.3 Astra doesn't support Pro mode or Ultrafast mode.

- **Pro mode.** If you set `mode` to `"pro"` in the `reasoning` object, remove `mode`. The Responses API defaults to [standard mode](https://developers.openai.com/api/docs/guides/reasoning#reasoning-mode).
- **Ultrafast mode in the Responses API.** Change `service_tier` from `"ultrafast"` to `"fast"` for [Fast mode](https://developers.openai.com/api/docs/guides/fast-mode) or omit it to use your project's default service tier.
- **Ultrafast mode in the Agents API.** If a saved agent or session uses `"ultrafast"`, change the tier in the same request as the model. Omitting the tier preserves `"ultrafast"` and the update fails.
  - For a [saved agent](https://developers.openai.com/api/docs/guides/agents-api/configuration#update-a-saved-agent), set `service_tier` to `"fast"` or `"auto"` alongside `model`. This change applies only to new sessions.
  - For an [existing session](https://developers.openai.com/api/docs/guides/agents-api/configuration#update-settings-for-an-existing-session), set `agent.service_tier` to `"fast"` or `null` alongside `agent.model`. Use `null` to restore automatic tier selection.

As always, we advise leaning on [robust evals](https://developers.openai.com/api/docs/guides/promptfoo-codex) in your application to test the performance of new models on a set of representative inputs.

<a id="prompting-best-practices" className="scroll-mt-[110px]"></a>

## Prompting best practices

Start with your existing prompt. Try removing broad instructions about formatting, coding style, and frontend design one at a time. For example, if your app needs a one-line status update, remove any instruction to always include a summary and next steps. Keep the conventions, design requirements, and output formats your application relies on.

Compare each change on the same tasks with the reasoning settings you use in production. If you need to tune a particular behavior, use the following excerpts from the Codex system prompt as a starting point.

### Independent judgment

A user’s suggestion may introduce new information or overlook something important. Give the model room to reconsider its recommendation and challenge assumptions that conflict with the available evidence.

```text
When the user challenges your work, evaluate the feedback on its merits. If your reasoning still holds, defend it. If you’re unsure, investigate further. If you were wrong, acknowledge the specific mistake and correct it.
```

### Task completion

For tasks that run without supervision, define how to verify the result and give the model room to try different approaches. Ask it to check with the user before substituting a different result. If a blocker affects only part of the task, have the model finish the rest and explain what it couldn’t complete and why.

```text
If your chosen approach creates an obstacle causing you to stop or pause work, change your approach within the task scope and continue unless the user's instructions, an applicable policy, or a genuine technical dependency independently requires that condition.
```

### Progress updates

If your application displays progress updates, tell the model how often to send them and what to report. For example, ask it to outline its plan up front and flag key findings or changes in direction while the user can still weigh in. If nothing changes while the model waits, it can skip routine updates.

```text
During ongoing work, aim to send a brief commentary update roughly every 60 seconds. Send the update at a natural time after the step you are working on. Then carry on with the task.
```

### Writing for others

When your application turns internal notes into a message, include the intended audience and purpose with the request. For a customer email about an outage, ask the model to explain which features are affected and when to expect an update, keeping internal troubleshooting notes out of the email.

```text
Distinguish between context that helps you write and information that belongs in the communication. Leave out irrelevant background, internal deliberations, and information the user would not reasonably intend to share with this audience.
```

### Code-driven animation

Describe how the animation should move. Specify that technologies like WebGL and Blender are examples, not requirements. If the model can inspect the rendered sequence, ask it to check the motion between frames. For example, a character’s foot should stay planted until the next step.

```text
For code-driven 2D and 3D animations in WebGL, Blender, and similar software, high quality generations combine realistic physics, accurate anatomy, and compositional scenes, avoiding flat 2D warping or morphing of ImageGen-generated images.
```