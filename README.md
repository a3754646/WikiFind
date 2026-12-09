# WikiFind

WikiFind is a reverse Wikipedia search engine that identifies objects and concepts from descriptive queries rather than their names. It uses an inverted index and Okapi BM25 to rank relevant articles. The included dataset contains 780 Wikipedia articles.

## Team

Ian Livingston (iannl2, coordinator), Aidan Sosnowski (aidanjs7), Mohamed Kaba (kaba3), Muhammad Rafay Salman (msalman5), SJ Heo (heo11), Shreyas Khati (sskhati2).

## Contributions
1. Data Collection (SJ & Mohamed)
2. Text Preprocessing (Aidan)
3. Inverted Index and Retrieval (Shreyas)
4. BM25 Ranking (Muhammad Rafay)
5. Evaluation and Experiments (Ian)


## Installation and usage

Open a terminal in the WikiFind project folder. Python 3.10+ is recommended.

```bash
python -m pip install nltk requests
python index.py build
python demo_bm25.py
```

The build command creates `wikifind_index.json.gz` from the included dataset. Enter a description at the prompt. WikiFind returns up to ten ranked articles with their titles, BM25 scores, document IDs, categories and Wikipedia URLs. Type `exit` to quit. Rebuild the index whenever the dataset or preprocessing changes.

### Example queries

| Query | Expected article |
|---|---|
| A device that attracts flying insects using light | Bug zapper |
| A device that lets parents hear a sleeping infant from another room | Baby monitor |
| A watch that can do arithmetic | Calculator watch |

## Implementation

1. **Data collection:** Collects Wikipedia article introductions through the MediaWiki API and stores them in JSON.
2. **Preprocessing:** Cleans and tokenizes article text, removes stopwords and applies Porter stemming. Queries use the same tokenizer as the index.
3. **Indexing:** Builds an inverted index containing term postings, frequencies and document statistics. Retrieves candidates matching query terms.
4. **Ranking:** Okapi BM25 scores candidates using term frequency, inverse document frequency and document length normalization. The default ranking parameters are `k1=0.9` and `b=1.0`.
5. **Search:** Displays the highest-scoring articles and links to Wikipedia.

## Main files

| File | Purpose |
|---|---|
| `data_collection/collect_articles.py` | Collects Wikipedia articles. |
| `data_collection/sample_articles.json` | Included article dataset. |
| `wikifind/preprocessing.py`, `stopwords.txt` | Text cleaning, tokenization, stopword removal and stemming. |
| `index.py` | Builds, saves and loads the inverted index; retrieves candidates. |
| `bm25.py` | Computes BM25 scores and ranks documents. |
| `demo_bm25.py` | Interactive terminal search interface. |
| `evaluate_bm25.py` | Evaluates 15 development queries and supports parameter tuning. |
| `evaluation/ndcg.py`, `evaluation/test_cases.json` | Evaluates ranked results using relevance judgments. |

## Evaluation

After building the index, run:

```bash
python evaluate_bm25.py --k1 0.9 --b 1.0
python evaluation/ndcg.py --k 1 5 10
```

Results on the included 780-article dataset using the default tokenizer and ranking parameters:

| Metric | Value |
|---|---:|
| Hit Rate@1 | 60.00% |
| Hit Rate@5 | 80.00% |
| Hit Rate@10 | 100.00% |
| MRR@10 | 0.7280 |
| nDCG@10 | 0.653 |
| Precision@10 | 0.118 |
| Recall@10 | 0.856 |

The first four metrics use 15 development queries; the remaining metrics use 22 evaluation queries, including overlapping development queries. These results do not establish performance on unseen queries. To compare 25 parameter combinations, run `python evaluate_bm25.py --tune`.

## Limitations

Search is limited to the included Wikipedia articles. BM25 relies on matching terms and may struggle with synonyms or descriptions whose wording differs from the article text.

For further details, see [BM25 documentation](bm25_README.md) and [data collection documentation](data_collection/README.md).
