# Extraction evaluation: rules vs Claude

Run: 2026-12-18 13:17 | Emails: 150 (synthetic, ground truth known by construction)

## Baselines (route accuracy to beat)
- Always predict the most common route (STANDARD_REVIEW): 32.7%
- Uniform random guess over 5 routes: 20.0% expected

## Results

### Rules (regex + keywords)

| Field | Accuracy | 95% CI |
|---|---:|---|
| insured | 100.0% | 100.0% to 100.0% |
| state | 100.0% | 100.0% to 100.0% |
| revenue | 100.0% | 100.0% to 100.0% |
| employees | 100.0% | 100.0% to 100.0% |
| mfa | 88.7% | 83.3% to 93.3% |
| edr | 100.0% | 100.0% to 100.0% |
| backups | 100.0% | 100.0% to 100.0% |
| incidents | 100.0% | 100.0% to 100.0% |
| limit | 94.0% | 90.0% to 97.3% |
| **macro average** | **98.1%** | |

**End-to-end route accuracy:** 98.7% (95% CI 96.7% to 100.0%)

| Route | Precision | Recall | F1 | True count |
|---|---:|---:|---:|---:|
| FAST_TRACK | 1.00 | 1.00 | 1.00 | 2 |
| STANDARD_REVIEW | 1.00 | 0.98 | 0.99 | 49 |
| NEEDS_INFO | 1.00 | 0.98 | 0.99 | 44 |
| REFER_UNDERWRITER | 1.00 | 1.00 | 1.00 | 41 |
| DECLINE | 0.88 | 1.00 | 0.93 | 14 |
| **macro-F1** | | | **0.98** | |

## Claude arm: NOT RUN
No cached Claude predictions found. Run `python evaluate.py --live` with ANTHROPIC_API_KEY set (this costs a small amount of money per email). Until then, only the rules arm is reported. No Claude numbers are invented.

## Where the rules arm fails (sample)
| Email | Field | Truth | Rules said |
|---|---|---|---|
| E-010 | mfa | True | False |
| E-016 | mfa | True | False |
| E-016 | limit | 2000000 | None |
| E-018 | mfa | True | False |
| E-018 | limit | 2000000 | None |
| E-022 | mfa | True | False |
| E-034 | mfa | True | False |
| E-034 | limit | 5000000 | None |
| E-042 | mfa | True | False |
| E-042 | limit | 500000 | None |
| E-048 | mfa | True | False |
| E-053 | mfa | True | False |

## Limits of this test (read these)
- The emails and the truth come from the same generator, so scores measure agreement with my assumptions, not real-world accuracy.
- The rules extractor was written by me after seeing the phrasings, which flatters it. The Claude prompt was not tuned on this set.
- n = 150. Confidence intervals are wide for rare cases. Per-route F1 for small classes is unstable.
- Next step that matters most: score both arms on emails written by real brokers, labeled by a person who did not build the tool.
