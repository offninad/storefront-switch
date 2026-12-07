# Search evaluation (small, synthetic)

10 hand-labeled queries written before tuning; catalog of 24 purchasable India-storefront items; metric = at least one labeled-relevant item in the top 3. Model: `sentence-transformers/all-MiniLM-L6-v2`.

| ranker | hit@3 (mechanical) | hit@3 with a non-zero score |
|---|---|---|
| semantic | 9/10 | 9/10 |
| keyword | 8/10 | 7/10 |

| query | relevant | semantic top 3 | hit | keyword top 3 | hit |
|---|---|---|---|---|---|
| edit photos and use maps without internet | in-photo-lumen, in-maps-atlas, in-photo-filters | in-maps-atlas, in-translate, in-photo-lumen | Y | in-maps-atlas, in-photo-lumen, in-noise | Y |
| make my pictures look nicer | in-photo-lumen, in-photo-filters | in-photo-lumen, in-video, in-photo-filters | Y | in-noise, in-sleep, in-photo-filters | Y* |
| find my way around a new city with no data plan | in-maps-atlas, in-metro | in-maps-atlas, in-metro, in-translate | Y | in-maps-atlas, in-budget, in-noise | Y |
| learn to play guitar | in-guitar | in-guitar, in-fishing, in-daw | Y | in-guitar, in-noise, in-sleep | Y |
| something to help me fall asleep | in-sleep | in-sleep, in-focus, in-album | Y | in-sleep, in-noise, in-photo-filters | Y |
| stop procrastinating while studying | in-focus, in-flashcards | in-flashcards, in-budget, in-focus | Y | in-noise, in-sleep, in-photo-filters | N |
| what is in the night sky tonight | in-stars | in-album, in-weather, in-sleep | N | in-album, in-stars, in-noise | Y |
| keep track of money with roommates | in-budget | in-budget, in-journal, in-daw | Y | in-budget, in-noise, in-sleep | Y |
| get fit at home without equipment | in-workout | in-workout, in-cycling, in-translate | Y | in-recipes, in-noise, in-sleep | N |
| mark up lecture slides for class | in-pdf | in-pdf, in-flashcards, in-stars | Y | in-pdf, in-noise, in-sleep | Y |

Example where the rankers differ: **stop procrastinating while studying** (relevant: in-focus, in-flashcards). Semantic top 3: in-flashcards, in-budget, in-focus; keyword top 3: in-noise, in-sleep, in-photo-filters.

Y* = the only relevant item in the top 3 had a score of 0, so it is there by the price tie-break, not because the ranker found it. This is a 10-query synthetic check on an invented catalog, not a benchmark.
