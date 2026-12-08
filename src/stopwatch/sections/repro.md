## 6. Reproduce it

```
pip install -e ".[dev]"
python -m stopwatch plan    --symbol BTCUSDT --sizes     # what will be downloaded, in GB
python -m stopwatch collect --symbol BTCUSDT             # checksum-verified, then cut windows
python -m stopwatch analyze --symbol BTCUSDT             # curves + figures
python -m stopwatch paper                                # rebuild this paper from results.json
```

Every downloaded file is listed with its sha256 in `data/raw/manifest.jsonl`. All numbers in
this paper come from `results/results.json`. Versions are pinned in `requirements.lock`.
