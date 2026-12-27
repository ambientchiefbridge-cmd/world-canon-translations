# Translator Notes: *Thirty Short Stories* (Lajos Biró, 1906)

Lajos Biró published *Harminc novella* (*Thirty Short Stories*) in 1906 in Budapest through the Athenaeum Literary and Printing Company. Written at the opening of Biró's career as a journalist, playwright, and later international screenwriter, these thirty chamber pieces and dramatic dialogues capture turn-of-the-century Central Europe: Budapest newsrooms, covered riding schools, Adriatic resorts, gentry estates, Alpine crags, music-hall winter gardens, and Jewish assimilation. This complete, unabridged English translation renders Project Gutenberg edition #62029 (SHA-256 pinned in `manifest.json`). Although the automatic chunker detected a single raw section across 13 chunks, the source closes with a Table of Contents listing thirty distinct stories; our Markdown maps the volume to `# Thirty Short Stories`, each story to a clean `##` heading in order, and the closing index to `## Contents` (32 headings total).

## Voice Contract

### Register and era

The English tracks Biró's taut, ironic, metropolitan 1906 prose—closer to Schnitzler, Chekhov, or Maupassant than Victorian melodrama. Period Hungarian institutions and Dual Monarchy realia remain concrete: `forint` and `crown` (`korona`), `district magistrate` (`szolgabiró`), `chamberlain` (`kamarás`), `liveried hussar orderly`, `chief auditor` (`számtanácsos`), `gentlemen's club` (`kaszinó`, not a gambling hall), `monthly rented room` (`hónapos szoba`), `regular table` (`törzsasztal`), `frock coat` (`redingote`), `private lecturer` (`magántanár`), `excise clerk` (`finánc`), and the Austro-Hungarian officer's `marriage bond` (`kaució`).

### Syntax and pacing

Biró cuts between clipped, theatrical beats (`"Four o'clock. Five o'clock."`, `"It is alive."`, `"Check. Checkmate."`, `"A little beef broth!"`) and swelling psychological crescendos, such as the roaring Beethoven Fifth in *The Fifth Symphony* or the collapsing laughter inside *The Prologue*. In *The Child*, the original shifts abruptly from past tense into historical present at the infant's death; that tense break is preserved intact. Dialogue-drama pieces (*Beggars of Kisses*, *The Verdict*, *The Confession*, *The Mourning Man*) keep italicized speaker cues and parenthetical stage directions.

### Social distance and T/V address

Hungarian `te`/`maga`/`ön` boundaries expose class friction across the book. In *The Card Game*, Bihar county gentry address the millionaire Fischer with familiar `te` despite the "suspicious sound of his name." In *Ibolya and Ágnes*, the lawyer greets the cabaret dancer with peer `Szervusz` (`"Hello"`) and immediately switches to `"my dear young lady"` (`nagyságos kisasszonyom`) once she accepts her uncle's millions. Honorifics (`sir`, `madame`, `Professor`, `Your Grace`) and formal restraint between engaged aristocratic couples (*The Gentleman*) preserve those distances.

### Proper nouns, titles, and realia

Hungarian surname-first order flips to Western order (`Lajos Biró`, `Zoltán Zsadányi`, `Lajos Taláry`, `Péter Torday`, `Mici Riese`, `Erzsébet Geltz`, `Jenő Forgács`, `Pál Horth`, `Géza Berg`), and the noble territorial predicate `horkai` renders as `"of Horka"`. Deliberate foreign code-switching stays verbatim: Italian tags in *Signor Sabbatto* (`Signor`, `Signora`, `Signorina`, `Mia figlia`, `Partenza`), German `"*Den Kerl da hinaus!*"` in *The Gentleman*, Latin `"*Ego te absolvo... in nomine... Amen.*"` in *The Recovery*, French `*femme incomprise*`, `*sottises*`, and `*Danse macabre*`, and the English stage name `*Sisters Flower*`. Traditional *ferbli* card terminology (`vizi`, `blind`, `"*What have you got?*"`, `"*saw straight into his gut*"`, `"*hammering*"`) keeps its gambling edge.

### Tone floor

Nothing is softened, sanitized, or moralized: Zsadányi's complicity in his brother's suicide, the narrator's anti-Jewish slur-edge about Fischer's name, Bishop Simon Gál's three-second flash into `"Hebrew gesture"` and `"Throw this trash out of here!"`, the crowd's brutal mockery of Mrs. Pándorf's ancestral singsong (`jargon`), the embezzler dropping his dead infant over the steamer rail, Tárczy's icy contempt for `"respectable women"`, and the period 1906 phrase `"Negro dance"` / `"Negro song"` in *Ibolya and Ágnes* stand as Biró wrote them. Concrete terms (`softly`, `silently`, `still`, `hushed`, `calm`, `wordlessly`) keep physical precision throughout.

## Key Choices and Revision Pass

Hungarian dialogue dashes (`–`) and guillemets (`»«`) convert to straight English double quotation marks; multi-paragraph monologues (*The Recovery* and *The Servant*) use standard English opening quotes on each paragraph and a closing quote at the end. Period spellings and minor source inconsistencies were handled consistently: `Pesarro`/`Fanno` normalized to `Pesaro`/`Fano` (*Signor Sabbatto*); `Vass` harmonized to `Vas` (*I*); `a két sister Flower` rendered `*Sisters Flower*`; and Biró's own slip switching the cabaret from *Francia Mulató* (chunk 004) to *Párisi Mulató* (chunk 005) preserved verbatim with parenthetical glosses. Apparent source typos (`mgkérdezte`, `voltan`, `tőrödöm`, `vád akarattal`, `assszony`, `elfeledhetetlen`, `híjják`, `gyülöl`) were read cleanly in context.

Automated verification confirmed exact paragraph parity across chunks `002` through `013` (`diff=+0` on all twelve, and `diff=-4` on chunk `001` solely from condensing the 8-line title page into 4 Markdown lines), zero CRLF bytes, zero curly quotes, zero unbalanced asterisks, zero Hungarian stopword leaks, zero repeated 40-word paragraphs, and zero AI or truncation markers. The Spirit & Continuity Revision Pass applied fourteen targeted edits: correcting `"Hardly."` to `"Bluntly."` for Hungarian `Keményen.` (*The Verdict*), streamlining `"So long—hello"` to `"Hello"` (*Ibolya and Ágnes*), sharpening `"Well!"` to `"So what!"` (*The Child*), fixing `"Please:"` to `"Look here:"` (*Not Needed*), relieving a repeated `"wondrous"` (*A Corpse in the Room*), and converting nine stiff `Only` sentence openers stemming from Hungarian `Csak`/`Hanem`/`De` into natural English transitions.
