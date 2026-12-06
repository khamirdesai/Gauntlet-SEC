# Historical factory validation-source pin

Historical seven-plan Claude generation/repair/funnel cache replay; no current validation, image execution or model inference.

Every validator digest input is archived and SHA-256 bound. Every live input must match its separately recorded live SHA, so later code or Docker drift fails closed. The sole admitted live difference is the release addition of `less`; its bytes are not substituted into the historical digest. The archived profile has 2,410 regressions. Cached result/archive pairs must exist before they are read; no validator function is called. This proves reproduction of recorded outputs, not correctness under the newer release or a fresh generation campaign.
