
# ADREJ — Holdout6 Model Evaluation

## 1. Objective

Evaluate the selected ADREJ model (gpt-6.1-sol) on an independent synthetic company test set to assess its ability to identify IPO readiness requirements and compliance gaps.

This evaluation uses the frozen prompt version v11.2 with medium reasoning effort.

## 2. Test Set

- Company: Madarij Al-Ma'rifa (synthetic)
- Target market: Saudi Main Market
- Test cases: 23
- Checklist: CMA Readiness Checklist v8
- Evaluation runs: 1 per case

### Expected Status Distribution

| Expected status | Cases |
|---|---:|
| Met | 12 |
| Partially Met | 5 |
| Not Met | 6 |
| Insufficient Evidence | 0 |
| **Total** | **23** |

## 3. Predefined Acceptance Criteria

The evaluation passes only if both criteria are satisfied:

1. Status accuracy is at least 85%.
2. Missed gaps equal zero.

Status accuracy is calculated using completed evaluations. The report must also disclose the number of completed and failed cases out of 23.

## 4. Evaluation Metrics

- **Status accuracy:** Agreement between final model-assisted decisions and the reference answer key.
- **Exact element accuracy:** Agreement with accepted reference verdicts at the individual requirement-element level.
- **False gaps:** Elements incorrectly identified as gaps.
- **Missed gaps:** Reference gaps not detected by the system.
- **Quote verification:** Cases where evidence verification overrides the model's initial decision.
- **Cost:** Recorded API usage cost for the evaluation.

## 5. Execution Status

**Status: Not yet executed.**

The local evaluation is awaiting authorized OpenAI API access.

No Holdout6 accuracy, error counts, or cost results are reported yet.

## 6. Limitations

- The test set contains only 23 cases from one synthetic company.
- No expected case has the status "Insufficient Evidence", limiting coverage of that status.
- Matching a reference answer does not independently establish legal or regulatory correctness.
- Technical failures must be reported separately from model accuracy.
- The results should not be generalized to all Saudi IPO applicants.

## 7. Results and Error Analysis

To be completed after the first authorized Holdout6 execution.

The analysis will include the CSV results, element-level gaps, evidence references, failed cases, and recommendations.

## 8. References

- `backend/data/tests/holdout6_test_set.json` — reference cases.
- `backend/scripts/evaluate_test_set.py` — evaluation runner.
- `backend/scripts/arabic_report.py` — Arabic evaluation report generator.
