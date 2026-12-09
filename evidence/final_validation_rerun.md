# Final validation rerun

December 8, 2026 (St. Louis time). [GitHub Actions run 48213087347](https://github.com/danmashi91/ed-supply-dashboard/actions/runs/48213087347), commit b29d9905140f9babb39e2cfb5b577b4e21e5c714.

Python 3.13 dependency installation, data regeneration, retraining, automated validation, baseline comparison, five sensitivity variants and artifact upload all completed successfully. Job logs report `TOTAL 139 FAIL 0`. Demand test WAPE 0.0379 versus persistence 0.0454; shortage ROC-AUC 0.9193, average precision 0.2518, precision 0.0966. Sensitivity demand WAPE: baseline 0.0379, new seed 0.0569, doubled supplier disruptions 0.0379, stronger surges 0.0472, lower volume 0.0404.

[Validation evidence artifact](https://github.com/danmashi91/ed-supply-dashboard/actions/runs/48213087347/artifacts/16241067788) expires March 9, 2027. Download for permanent retention. Results above verified against job logs; artifact contents not independently inspected.

Successful script execution does not establish robustness of shortage predictions or real-world usability. TEST-30 limitation remains; TEST-31 human testing remains pending. Workflow and evidence prepared with AI assistance for Monica's review; no claim of human testing or manual execution by Monica.
