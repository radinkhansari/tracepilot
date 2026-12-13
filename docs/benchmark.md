# Local CPU retrieval baseline

Measured on December 13, 2026 using the four bundled synthetic replay
fixtures, cutoff 8, Python 3.12, PyTorch 2.15.0+cpu, Sentence Transformers
5.7.0, and Transformers 5.27.1.

| Retrieval | Macro Precision@8 | Macro Recall@8 | MRR | NDCG | Median time per four-case run |
| --- | ---: | ---: | ---: | ---: | ---: |
| Keyword | 0.1875 | 1.0000 | 0.7500 | 0.9732 | 0.79 ms |
| Keyword + MiniLM embeddings | 0.1875 | 1.0000 | 0.7500 | 1.0000 | 74.92 ms |
| Keyword + MiniLM embeddings + cross-encoder | 0.1875 | 1.0000 | 0.7500 | 1.0000 | 149.90 ms |

Both neural configurations moved the labeled evidence higher in the network
fixture. The cross-encoder produced the same aggregate ranking scores as the
embedding run. Recall excludes the case with no relevant labels. Timings are
the median of ten full benchmark calls after one warm-up per configuration,
with models already loaded and `OMP_NUM_THREADS=2` and `MKL_NUM_THREADS=2`.
They describe one machine and four small cases. They exclude API handling and
model loading and should not be used to estimate production latency or quality.

## Reproduce the rankings

Download the public model snapshots, including model weights, tokenizer files,
and model configuration, into local directories. The measured revisions were
[sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41)
and [cross-encoder/ms-marco-MiniLM-L6-v2](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a).
Install the `ml` extra with a CPU build of PyTorch in your local environment.

```bash
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
PYTHONPATH=src python -m tracepilot.benchmark examples > /tmp/tracepilot-keyword.json
PYTHONPATH=src python -m tracepilot.benchmark examples \
  --embedding-model-dir /path/to/encoder --baseline /tmp/tracepilot-keyword.json
PYTHONPATH=src python -m tracepilot.benchmark examples \
  --embedding-model-dir /path/to/encoder --reranker-model-dir /path/to/reranker \
  --baseline /tmp/tracepilot-keyword.json
```

The benchmark identifies the fixtures by SHA-256 and outputs ranked evidence
IDs. These measurements used downloaded weights and local CPU inference.
