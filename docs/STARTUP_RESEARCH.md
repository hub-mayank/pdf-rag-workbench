# From document infrastructure to a student decision

Research checked 18 December 2026. This is an independent student project with no affiliation to Unsiloed AI.

## Why this company qualifies

[TechCrunch, 18 November 2026](https://techcrunch.com/2026/11/18/felicis-leads-7-5m-bet-on-unsiloed-ai-to-make-enterprise-documents-usable-by-ai-agents/) reported a **$7.5 million seed round led by Felicis**, with Y Combinator, Orange Collective and Uncorrelated Ventures among the participants. The announcement falls between 18 June and 18 December 2026. That is the funding evidence for the six-month criterion. The private closing date is unknown.

[Y Combinator](https://www.ycombinator.com/companies/unsiloed-ai) lists Aman Mishra (CEO) and Adnan Abbas (CTO), founding year 2025 and the Fall 2025 batch. The company predates the six-month period.

## The commercial problem

A developer connecting an AI agent to an invoice or report needs the correct cell, heading and unit together. A plausible value from the wrong column could trigger an incorrect downstream action. [Unsiloed AI](https://www.unsiloed.ai/) offers parsing, classification, splitting and schema-guided field extraction for software teams building document workflows. Layout, tables, confidence signals and optional source locations help a reviewer check the data. I did not independently benchmark the vendor.

[Pricing](https://www.unsiloed.ai/pricing) targets developers experimenting with credits, production teams paying by use and larger enterprise buyers negotiating volume rates. At review, $1 bought 1,000 credits and Fast parsing cost five credits per page. More involved extraction costs more. This lets customers buy processing capacity instead of maintaining their own document models.

[AWS Textract](https://docs.aws.amazon.com/textract/latest/dg/what-is.html) offers managed OCR and structured extraction. A simpler alternative for a student is PDF search. It works well if the exact phrase is known. To check a different wording or a contradictory memo, readers still need to compare pages.

## What changed here

| Decision | Unsiloed AI | evidlens |
|---|---|---|
| User | Teams integrating document data | Students reading notices and internship applicants |
| Output | Machine-readable structure for another system | A short passage, page image, rule comparison and preparation tasks |
| Verification | Field locations and review signals | Exact extractive references, highlighted page text and paired conflicting sources |
| Scope | Multimodal document infrastructure | One selectable-text PDF, English rule patterns, anonymous session |
| Economics | Metered processing and contracts | Academic demo on free infrastructure, no billing or paid inference |

The existing [Workbench commit](https://github.com/hub-mayank/pdf-rag-workbench/commit/c6227e7) was authored 27 November. Its retrieval experiment was already built before the assignment upgrade. The new inspiration was the verification workflow. For example, two memos in the fixture name different rooms. The reader sees both and gets a task to confirm the venue. This connects a source location to a practical decision. No proprietary interface, code or assets were used.

## Open-source building blocks

[Chroma](https://github.com/chroma-core/chroma) stores local CLI embeddings and metadata under [Apache 2.0](https://github.com/chroma-core/chroma/blob/main/LICENSE). The web path uses the [Apache-2.0 MiniLM checkpoint](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) with [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) (MIT). These are independent tools relevant to the problem. There is no claim that the startup uses this stack. The bundled Inter font is distributed with its [OFL](../static/Inter-LICENSE.txt).
