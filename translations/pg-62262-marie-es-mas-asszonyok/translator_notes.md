# Translator Notes: *Marie and Other Women* (Lajos Biró, 1910)

Lajos Biró published *Marie és más asszonyok* (*Marie and Other Women*) in Budapest in 1910 through Singer and Wolfner (10 Andrássy Road). Four years after *Harminc novella*, these seventeen chamber stories and the sixteen-part closing novella *Julcsa* trace desire, class calculation, hypocrisy, and power across Paris lodging houses, Balaton summer villas, Budapest offices, provincial gentry clubs, Bosnian garrison billets, and a royal riding school. This complete, unabridged English translation renders Project Gutenberg edition #62262 (SHA-256 pinned in `manifest.json`). The automatic chunker split the front matter and seventeen stories into 15 chunks and detected *Julcsa*'s 16 Roman-numeral chapters as separate sections (31 chunks, 17 raw sections). Our Markdown maps the book title to `# Marie and Other Women`, each of the 18 stories to a `##` heading, each chapter of *Julcsa* to `### I.` through `### XVI.`, and the closing index to `## Contents` (36 headings total), followed by the translated Transcriber's Note.

## Voice Contract

### Register and era

The English tracks Biró's crisp, ironic 1910 Central European prose—closer to Schnitzler, Maupassant, and Chekhov than to Victorian melodrama. Dual Monarchy and French realia stay concrete: `forint`, `crown`, `franc`, `six-kreuzer coin`, `fiacre`, `hold` (Hungarian land measure, roughly 1.42 acres), `district magistrate` (`szolgabíró`), `lord-lieutenant` (`főispán`), `gentlemen's club` (`kaszinó`, not a gambling hall), `National Casino`, `second prima donna` (`ellenprimadonna`), `courtyard gallery` (`gang`), `eiderdown` (`dunna`), `bed-jacket` (`rekli`), `summer bachelorhood` (`szalmaözvegység`), and the officer's `marriage bond` (`kaució`).

### Syntax and pacing

Biró alternates taut, theatrical volleys—the alternating Bodouin chorus in *Marie*, the officers' clipped cross-fire in *The Woman from Temesvár*, Vajda's panicking explosions in *Julcsa*—with brisk psychological arcs and sudden final inversions (*Mama*, *Iza Szentpáli*, *The Ancestress*). Short dramatic fragments, elliptical pauses (`...`), and abrupt cuts remain intact rather than being averaged into smooth uniform sentences.

### Social distance and T/V address

Hungarian `te` vs. `maga`/`ön` carries acute social and erotic leverage across the collection. In *Countess Hanna*, the waiter maintains `Your Ladyship` (`méltóságos asszony`) while silently sabotaging her telegrams; in *Mama*, Lovász explicitly flags switching to `te` when engaged; in *Tassy's Mother*, the seductress addresses her son's schoolmate as `"Mr. Pál"`. In *Julcsa*, the cloth merchant Vajda slides downward into `te` while the maid clings coolly to formal `maga`—until Chapter XV, when her blunt semi-literate note switches to `te` (`"Senn fivty forints rite away."`), exposing his total defeat.

### Proper nouns, titles, and realia

Hungarian surname-first names flip to Western order (`Lajos Biró`, `Miklós Pál`, `Péter Kurcz`, `György Haris`, `Anna Zádor`, `Andor Lovász`, `Baron Kázmér Ulenyeczky`, `Gábor Bálint`, `Károly Vetter`, `Bertalan Csiszér`, `Suzanne Sátory`, `Iza Szentpáli`, `Péter Burg`, `Juliska Novák`, `István Bese`). Deliberate foreign code-switching stays verbatim: French tags in *Marie*, *Little Girls*, *Countess Hanna* (`arrivée`, `je vous attends`, `Je suis désespérée. Qu'avez-vous?`, `Demain je pars.`), and *Suzanne* (`votre Altesse`), plus *La Carmagnole*, *La Marseillaise*, `bonne`, `maison meublée`, `esprit`, and `bourgeois`. The two semi-literate notes in *Julcsa* (Chapters XII and XV) use plain phonetic English misspelling rather than stage dialect.

### Tone floor

Nothing is softened, sanitized, or moralized: *The Black Woman* keeps its period Hungarian distinction between urban `"Negro"` (`néger`) and provincial `"blackamoor"` (`szerecsen`) alongside the town's racism and hypocrisy; *Little Girls* retains Lili's chilling confession; *Apoll* leaves the locked-up fifteen-year-old peasant girl and the narrator's self-disgust intact; *The Ancestress* preserves Meynot's bitter outburst (`"The beast! The dirty cow!"`); and *Julcsa* carries Vajda's coarseness, cruelty, and blackmail verbatim. Concrete phrasing (`softly`, `in a low voice`, `silently`, `still`, `calm`) replaces figurative uses of `"quiet"` throughout.

## Key Choices and Revision Pass

Hungarian dialogue dashes (`–`) and guillemets (`»«`) convert to straight ASCII double quotation marks; embedded multi-paragraph first-person tales (*Countess Hanna*, *Miss Regina*, *Apoll*) carry opening quotes on each paragraph and a closing quote on the last. Minor source slips were normalized cleanly: `Gyulka` (once in *The Black Woman*, chunk 005) harmonized to `Gyurka`; `Susanne` (once in *Suzanne*, chunk 011) harmonized to `Suzanne`; and the typeset French telegram in *Countess Hanna* (`Jes suis désesperée. Qu'avez'vous?`) corrected to standard French `*Je suis désespérée. Qu'avez-vous?*`. Earthy Hungarian minced oaths (*a fűzfánfütyülőjét*, *a tulipiros rézangyalát*, *a keserves istenfáját*) render idiomatically as `"Well, I'll be switched"`, `"Well, by the crimson devil!"`, and `"Blast it to hell"`.

Automated checks confirmed 0 CR bytes, 0 curly quotes, 0 unbalanced asterisks, 0 Hungarian stopword leaks across all 735 long paragraphs, 0 repeated 40-word paragraphs, and exact paragraph parity on 28 of 31 chunks (with `-1` on chunks `001` and `008` solely from keeping a speaker's consecutive line attached to its preceding tag, and `-3` on chunk `031` from compacting the *Contents* and *Transcriber's Note* lists). The Spirit & Continuity Revision Pass applied 40 targeted edits, replacing `Csiszér fell quiet` with `Csiszér fell silent` and rewriting 39 stiff sentence-initial `Only` transitions inherited from Hungarian `Csak`/`Hanem`/`De` into natural English pivots (`Yet`, `Still,`, `Except`, `though`, or dropped conjunctions).
