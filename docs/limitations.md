# Limitations

- The bundled model and benchmarks use synthetic data. The demo has no real-world underwriting or fairness validation.
- Evidence extraction works offline on the sample formats. Optional Hugging Face extraction sends document text to an inference provider, so use synthetic documents for the hosted demo.
- Policy age is evaluated separately from the model. Removing age, name, and city from model features does not establish fairness across applicant groups.
- Audit verification detects changes to stored entries and links. Detecting deletion of the entire log or truncation at the end requires an independently retained checkpoint.
- Rolling replay can improve or worsen calibration depending on the cohort. The included replay simulates delayed outcomes and is separate from the serving model.
- Live recalibration uses all eligible recorded repayment outcomes for the current model bundle after the configured minimum and both outcome classes are available. It does not retrain the base model or guarantee better future calibration. Loans without observed outcomes are excluded, so selection bias remains possible. Recovery requires the audit log to survive a restart; the free hosted demo has ephemeral storage.
- The API is configured for a local demo. A public deployment handling sensitive data would need access control and a separate security review.
