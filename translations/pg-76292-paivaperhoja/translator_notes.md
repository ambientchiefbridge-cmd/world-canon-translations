# Translator Notes: *Day-Butterflies* (Eino Leino, 1903)

Eino Leino published *Päiväperhoja: Pieniä tarinoita* (*Day-Butterflies: Little Tales*) in Helsinki in 1903 with Eero Erkko at the *Päivälehti* Printing House. The collection gathers thirty short works arranged across four Roman-numeral parts: seven historical and folkloric vignettes (Part I), eleven terse allegories and prose poems (Part II), seven Young Finn satires and essays alongside the verse cycle *Frost* (Part III), and four mythic and philosophical fables (Part IV). The title echoes both diurnal butterflies (*päiväperho*) and the fleeting newspaper pieces of the daily *Päivälehti*. This unabridged English translation renders the complete Project Gutenberg edition (#76292, SHA-256 pinned in `manifest.json`), setting the book title as `# Day-Butterflies`, the contents and Roman-numeral divisions as `##`, and all thirty individual pieces as `###` headings (`36` headings total; the Gutenberg metadata line `language: Finnish` is omitted).

## Voice Contract

### Register and era

The English tracks turn-of-the-century Finnish feuilleton prose across four distinct modes without flattening them into uniform essay style: stark narrative economy in Part I, aphoristic lyricism in Part II, pointed academic and journalistic satire in Part III, and biblical or Kalevala-inflected fable in Part IV. Mock-scriptural cadence appears where Leino parodies the Beatitudes (*In Praise of Stupidity*) or retells Jonah (*Child of Nineveh*), while everyday dialogue stays plain and crisp.

### Syntax and pacing

Sentence length shifts with each piece: clipped parataxis in *The Sorcerer*, *Erkki Persson*, and *Lemminkäinen and the Maid of Pohja*; balanced anaphoras in *In Praise of Stupidity* and *Peractum Est*; and sprawling ironic periods in *The Professor's Afternoon Nap* and *Public Opinion*. Paragraph boundaries match the source one-for-one across chunks `003` through `007` (with two Finnish inline dialogue dashes broken into separate paragraphs inside *The Sorcerer* for English clarity). The poem *Frost* (*Halla*) keeps all thirty stanza breaks and indented verse rhythm without forced doggerel rhyme.

### Social distance and T/V address

Finnish `sinä`/`te` boundaries and social hierarchy come through titles, surnames, and tone rather than archaic pronouns: `"Mr. Homer"` and `"Dear Mr. Homer"` against `"the professor"`, the pastor's patronizing `"my son"` to the dying sorcerer, the formal `"Sir"`-less stiffness of the Helsinki acquaintance in *Public Opinion*, and the blunt commands of the forest crofter and Simo the Hound.

### Proper nouns, titles, and realia

Finnish names, places, and cultural institutions keep their original forms (`Erkki Persson`, `Sipo Nevalainen`, `Simo Affleck` / `Simo the Hound`, `Pielinen`, `Kajaani`, `Kuopio`, `Kaivopuisto`, `Otava`, *Valvoja*, *Iris*, `the Finnish Club`, `Antti`, `Lemminkäinen`, `Kaukomieli`, `Pohjola`, `Tuonela`, `Louhi`, `Ilmarinen`, `Väinämöinen`, `Kave`, `Sukkamieli`, `Kivi`, `Juhani Aho`). Academic Latin tags stay italicized (*pro exercitio*, *pro gradu*, *laudatur*, *pro forma*, *ars poetica*, *Peractum est*). Classical and biblical names use standard English forms (`Homer`, `Aeschylus`, `Sophocles`, `Pindar`, `Euripides`, `Sappho`, `Horace`, `Martial`, `Ovid`, `Virgil`, `Ferdowsi`, `Alcibiades`, `Theano`, `Jonah`, `Nineveh`).

### Tone floor

Leino's bitterness, anticlerical sting, political contempt, and abrupt brutality remain unsoftened: the old sorcerer's unconfessed unbelief, the murderer's dual "salvation," Sipo Nevalainen's shooting of his own son, the forest crofter's ax murders, the Muse's forced makeover in *The Muse's Suitors*, the period-masked oath `"H—l take it!"` in *Public Opinion*, and the closing voice of *Song on the Mountain Tarn* extinguishing God, Science, and Art alike. Low voice, silence, and stillness (`hiljaa`, `hiljaisesti`, `tyynesti`) render concretely as `softly`, `silently`, `in a low voice`, `calmly`, `still`, and `hush`.

## Key Choices and Revision Pass

Finnish double-hyphen speech markers convert to straight English quotation marks. Living idioms retain their physical imagery: `wolves of the parish road` (`mieron sudet`), `bitten the head clean off shame` (`puraissut pään hävyltään`), `touched in the head, as if struck by sauna steam` (`löylyn lyömä`), `national spring` (`kansallinen kevät`, carried from Part I into Part III), `late return of winter` (`takatalvi`), `brass` against `gold` (`vaskipala` vs. `kultapala`), `bread and relish` (`leivässä ja särpimessä`), and `Suometar Mattis` (`Suomettaren Matit`). The recurring `säilä` (`blade`) links *The Old Marquis*, *Frost*, and *Song on the Mountain Tarn*.

Minor source typos and archaic spellings are normalized silently: `raukeus` read as `raukeana` (*Soul*), `niinä` to `minä` (*In Praise of Stupidity*), `pro excercition` to *pro exercitio*, `Divina Comediansa` to *Divina Commedia*, and `kasvitupajasta` read as `kasvitupasta` (`clump of wild plants`, Part III), stray opening quote on `"Vaan ne vastaa` (*Frost*), `velvolsuuteen` to `velvollisuuteen` (*Public Opinion*), `vanhojen runoilijani` to `runoilijain`, missing periods and stray commas (`kalleinta kalliimmaksi, Mutta`; `sinun omani, Tahdotko`; `ajatukseen, Eikä`), `hän hän` deduplicated (*Perpetual Motion*), and archaic `kauvan`, `lauvantai`, and `venhe` modernized. The Contents lists `Frost (a poem)` to match `Halla (runo)` in the source table of contents while the poem heading itself is `### Frost`.

Assembly of chunks `001` through `007` produced `17,165` English words from `13,315` Finnish words (ratio `1.29`, `36` Markdown headings, `40` glossary entries). During the seam and punctuation pass, one interrupted quotation in *The Professor's Afternoon Nap* was corrected so the narrator's aside sits outside the double quotes. Automated checks verified zero CRLF bytes, zero curly quotes, zero unpaired asterisks, zero Finnish stopword leaks, zero repeated 40-word paragraphs, zero truncation markers, and zero banned AI-tell or figurative `"quiet"`/`"quietly"` hits.
