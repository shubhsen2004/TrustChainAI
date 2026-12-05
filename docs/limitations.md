# Limitations

- The bundled model and benchmarks use synthetic data. The demo has no real-world underwriting or fairness validation.
- Evidence extraction works offline on the sample formats. Optional Gemini extraction sends document text to the provider, so use synthetic documents for the hosted demo.
- Policy age is evaluated separately from the model. Removing age, name, and city from model features does not establish fairness across applicant groups.
- Audit verification detects changes to stored entries and links. Detecting deletion of the entire log or truncation at the end requires an independently retained checkpoint.
- Rolling replay can improve or worsen calibration depending on the cohort. The included replay simulates delayed outcomes and is separate from the serving model.
- The API is configured for a local demo. A public deployment handling sensitive data would need access control and a separate security review.
