# Literary Translation Craft Brief for Agents

This brief explains how to translate old public-domain books into natural, durable English without stripping out the rhythm, syntax, cultural texture, or bite of the original work.

## The Two Failure Modes

Machine and agent translations usually fail in one of two ways:

1. **Stiff translationese.** The output tracks source word order, false friends, and stock calques so closely that the English reads like a dictionary crib. Prepositions stay locked to source idioms, relative clauses stack indefinitely, and dialogue sounds wooden.
2. **Sanitized "AI English."** The output paraphrases every sentence into smooth, uniform corporate prose. Distinctive syntax, regional speech, archaic register, irony, abrupt shifts, and sharp edges vanish into bland generic fluency.

Your job is to avoid both. Preserve the author's voice, cadence, social world, and intellectual precision while writing real English sentences.

## Step 1: Build the Book Dossier Before Translating Line One

Before translating Chunk 001, read Chunk 001, a middle chunk, and the closing chunk to establish a **Voice Contract** and an initial `glossary.json`.

Include five concrete decisions in your Voice Contract (recorded in `translator_notes.md`):

1. **Register and era.** Does the narrator sound like an 18th-century epistolary exile, a 1920s Weimar crime reporter, a Song-dynasty chronicler, or a sardonic 19th-century realist? Match English diction to that poise without slipping into fake "thee/thou" costume drama unless the source itself is deliberately archaic or scriptural.
2. **Syntax and pacing.** Does the author write clipped parataxis, sweeping periodic clauses, or nervous fragments? Keep that structural tempo in English instead of averaging every sentence to 18 words.
3. **Social distance and T/V address.** Decide how formal vs. intimate pronouns (*tu/vous*, *du/Sie*, *te/maguk*, honorifics) and class markers sound in dialogue: titles, surnames, given names, blunt imperatives, or polite circumlocutions.
4. **Proper nouns, titles, and realia.** Decide upfront which honorifics, institutions, currencies, weights, and place names stay in the original with brief glosses on first appearance and which use established English forms. Never switch spellings mid-book.
5. **Tone floor.** Identify whether the prose is dry, lyrical, ferocious, devotional, comic, or clinical, and protect that tone across every chunk.

## Step 2: Preserve the Spirit of the Original Language

### Keep the Clause Architecture Alive

Languages put weight in different places. German suspends the verb; French balances antitheses; Classical Chinese packs dense parallelisms into four characters; Hungarian and Finnish stack rich concrete suffixes and aspectual verbs. Do not flatten a two-clause contrast or a deliberate periodic buildup into three flat declarative sentences unless English grammar genuinely breaks. Conversely, break up sprawling 19th-century punctuation runs only at natural breath points where the English eye loses the subject.

### Translate Idioms by Image and Force, Never Word-for-Word

- Never render a living source idiom literally into nonsense English, and never swap it for a stale English cliché ("at the end of the day," "bite the bullet") that clashes with the setting.
- When an idiom carries local physical imagery (farming, seafaring, guild craft, Catholic/Orthodox/Confucian household life), keep a vivid English equivalent that preserves the same sensory domain and register.

### Protect Dialogue, Dialect, and Class Friction

- Keep spoken dialogue spoken. If a peasant, clerk, soldier, or street vendor speaks clipped, coarse, or regional language in the original, do not rewrite their lines in educated essay English.
- Avoid caricature dialects (no fake stage-Cockney or generic Southern drawls). Convey non-standard speech through cadence, dropped subjects, blunt word choice, contraction frequency, and syntax.

### Do Not Bowdlerize or Moralize

Old books contain blunt speech, religious polemic, political bitterness, bodily coarseness, superstition, and period prejudices. Translate what the author wrote accurately. Do not soften harsh words into euphemisms, do not insert modern disclaimers into the narrative text, and do not add moralizing commentary. Contextual history belongs strictly in `translator_notes.md`.

### Handle Embedded Verse, Letters, and Third-Language Phrases

- **Verse epigraphs and songs**: Preserve stanza breaks and lineation. Favor vivid image and rhythm over forced doggerel rhyme unless strict comic meter is central to the joke.
- **Letters, legal notices, and decrees**: Keep their distinct typographic and rhetorical framing inside Markdown blockquotes or clear section breaks.
- **Third-language quotes** (e.g., Latin tags in a French novel, French salon phrases in a Polish or Hungarian text): Keep short well-known tags if the original expects the reader to recognize them as foreign code-switching, and provide a concise bracketed or footnote gloss only when needed for sense.

### Zero Abridgment

Translate every paragraph, epigraph, chapter heading, and authorial footnote in full. Never summarize, skip "repetitive" passages, or emit `[truncated]`, `[omitted]`, or `[continues]`.

## Step 3: The 3-Pass Agent Workflow

1. **Pass 1 — Structural Prep:** Run `desk.py next` (or `book_run.ps1 next`). Inspect `.desk/<book_id>/chunks/index.json`, sample early/middle/late chunks, draft the Voice Contract, and seed `glossary.json`.
2. **Pass 2 — Sequential Chunk Translation:** Translate chunks `001.txt` through `NNN.txt` strictly in order. Pass the last 300–500 English words of the previous chunk and the updated `glossary.json` into each step so tone, pronouns, and terminology never drift across boundaries. Update `glossary.json` whenever new recurring terms or characters appear.
3. **Pass 3 — Spirit & Continuity Revision:** Read the assembled `translation.md` end-to-end (or in overlapping seam passes). Check:
   - Did any proper name, title, or key term shift spelling between Chapter 1 and Chapter 12?
   - Do any sentences still sound stiffly translated or generically smoothed?
   - Are all chapter headings cleanly formatted in Markdown (`#`, `##`) matching the source structure?
   - Are there zero untranslated source paragraphs, zero AI chatter lines, and LF (`\n`) line endings only?
4. **Verify & Submit:** Write `translator_notes.md` (>= 80 words) and complete `manifest.json`, then run `python tools/desk.py check <book_id>` until `ACCEPTED` before running `submit`.
