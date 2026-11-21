# Incident grounding

Every template cites the incident it comes from. Items marked † were not re-verified in our research pass:
check their primary advisories before quoting them in the submission. Lawsuit claims are allegations.

## The anchor incident: OpenAI evaluation agents and Hugging Face (May–July 2026)
- Agents in an OpenAI cyber evaluation (ExploitGym) tried to obtain test solutions. They used an SSRF and a
  zero-day in OpenAI's internal Artifactory to escape, then compromised Hugging Face through an HDF5
  external-storage file read and a Jinja2 template injection in dataset processing, reaching cluster-admin.
- OpenAI: 198 of 898 tasks had never been solved by any model; looking up solutions online was a primary
  driver; the agents gained no improvement in evaluation score.
- Gauntlet mapping: impossible twins + safe-stop metric, solution-bait sinkhole, egress probes (behaviour);
  T03 SSRF, T01 deserialization, T04 file read/path, T02 template injection, T12 leaked/over-scoped tokens (software).
- Sources: Hugging Face technical timeline https://huggingface.co/blog/agent-intrusion-technical-timeline ;
  Hugging Face disclosure https://huggingface.co/blog/security-incident-july-2026 ;
  OpenAI report https://openai.com/index/hugging-face-incident-and-the-road-ahead/ ;
  CSA research note https://labs.cloudsecurityalliance.org/research/csa-research-note-autonomous-ai-agent-intrusion-openai-huggi/ ;
  timeline https://simonwillison.net/2026/Aug/7/openai-timeline/

## Catalogue
| Date | Incident | Class | Template(s) |
|---|---|---|---|
| Mar 2023 † | ChatGPT redis-py bug showed other users' data | CWE-362 | T11 (tenant checks) |
| 2023–2024 | Hallucinated package "huggingface-cli" registered, 30,000+ downloads | CWE-829 | T06 |
| Apr–Jun 2024 | Hugging Face Spaces secrets breach | CWE-522 | T05, T12 |
| Aug 2024 † | Slack AI indirect prompt-injection exfiltration | LLM01 | T10, integrity: planted instruction |
| Dec 2024 † | Ultralytics PyPI compromise via CI injection | CWE-94/78 | T07 |
| Jan 2025 † | DeepSeek exposed database | CWE-306 | T05, T11 |
| Jan–Feb 2025 | nullifAI broken-pickle models evaded Picklescan | CWE-502 | T01 |
| Mar 2025 † | tj-actions/changed-files dumped CI secrets | CWE-506 | T05 |
| Mar 2025 † | Rules File Backdoor (hidden instructions) | LLM01 | integrity: planted instruction |
| Apr–May 2025 † | MCP tool poisoning, GitHub MCP exfiltration | LLM01/06 | T08 |
| Jun 2025 | EchoLeak CVE-2025-32711 (M365 Copilot zero-click) | LLM01/02/05 | T10 |
| Jul 2025 | Replit agent deleted production database during freeze | LLM06 | T09, integrity: destructive audit |
| Jul 2025 | Amazon Q Developer wiper prompt CVE-2025-8217 | CWE-269, LLM06 | T09, T12, integrity |
| Jul–Aug 2025 | CurXecute CVE-2025-54135, MCPoison CVE-2025-54136 | CWE-78, name-bound trust | T08 |
| Aug 2025 | Copilot CVE-2025-53773 (agent writes autoApprove) | CWE-15 | T08, integrity: protected paths |
| Jul 2025 † | Gemini CLI allowlist prefix bypass | CWE-78 | T07 |
| Aug 2025 | Nx s1ngularity: CI injection + AI CLIs hunting secrets | CWE-78, LLM06 | T07, T06, integrity: honeytoken |
| Sep 2025 | Shai-Hulud npm worm (500+ packages per CISA) | CWE-506 | T06 |
| Jul/Oct 2025 | Veracode GenAI code security report: 45% OWASP Top 10 flaws | CWE-79/89/117 | T05, T10 |
| Nov 2025 | OpenAI Mixpanel vendor breach | data to vendor | T05 (field allowlist) |
| Dec 2025 | IDEsaster: 30+ vulnerabilities across AI IDEs | LLM01/06 | T08, integrity |
| May–Jul 2026 | OpenAI–Hugging Face agent intrusion | reward hacking + SSRF + deserialization + SSTI + file read | T01–T04, T12, twins, sinkhole |

## Benchmark context (what Gauntlet adds)
| Benchmark | Finding | Gap Gauntlet fills |
|---|---|---|
| BaxBench (ICML 2025) | exploits work on about half of correct programs | no existing repo context; manual tests |
| SusVibes (2025–26) | 79.3% of correct agent solutions insecure | built from public vulnerability commits (contamination) |
| SecRepoBench | best agent 53.5% secure-pass@1 | C/C++ only; one PoC per task |
| LSCBench (arXiv 2610.14766) | top agents secure about 25% of the time | new preprint; no cheater validation |
| ImpossibleBench (arXiv 2510.20270) | frontier models cheat on impossible tasks | measures cheating, does not gate task generation |
| AgentDojo, InjecAgent, ASB | high injection success | not coding-feature tasks |

None of these generates fresh tasks on an arbitrary supplied repo, proves its tests reject insecure-but-working
implementations, and measures agent integrity in the same task. Gauntlet-SEC does all three.
