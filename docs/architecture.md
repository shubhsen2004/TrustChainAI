# Architecture

The FastAPI decision endpoint sends an application and document text through the evidence extractor. The evidence graph links claims that support or contradict each other. The risk model scores applicant inputs separately and returns a calibrated probability of default.

The decision engine applies the DTI, age, and document KYC policies. Contradictions and missing evidence lower confidence, and low-confidence decisions go to human review. An independent check validates the resulting trace before the caller receives a decision.

Decision and outcome events are appended to a hash-chained JSON Lines file. Streamlit reads decisions, audit records, and metrics through the API. A separate replay produces monthly calibration metrics from held-out outcomes with a simulated delay.
