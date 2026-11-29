# Haversine Py Benchmark Results

## Methodology
- **Iterations**: 1,000,000 calls to haversine()
- **Input**: Fixed coordinates (NYC -> London)
- **Timing**: time.perf_counter()
- **Target**: <= 2.5s

## Results
- **Time**: 0.7016s
- **Rate**: 1,425,323 calls/sec
- **Avg distance**: 5570.22 km
- **Verdict**: PASS
