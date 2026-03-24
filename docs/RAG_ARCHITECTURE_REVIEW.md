# SAGE RAG Architecture Review

## Executive Summary

SAGE already implements a real hybrid Retrieval-Augmented Generation stack rather than a thin vector-search wrapper. The system ingests multimodal content, chunks and embeds it, stores chunks and entities in Neo4j, retrieves across lexical, dense, graph, and web sources, and synthesizes answers with citations. That is a strong base.

The main production risks are not feature absence so much as **retrieval calibration, index consistency, grounding rigor, and evaluation maturity**.

The highest-impact gaps are:

1. **Embedding/index inconsistency risk**
   - `EmbeddingGenerator` can switch between Jina embeddings (`1024` dims) and local SentenceTransformers (`384` dims) based on runtime availability.
   - That is operationally dangerous unless each index is explicitly versioned and rebuilt per embedding family.

2. **Static retrieval fusion**
   - `HybridRetriever` uses fixed weighted score blending across lexical, vector, graph, and web sources.
   - This is easy to operate but weakly calibrated across heterogeneous score distributions and query types.

3. **Chunking and context assembly are too generic**
   - Chunking is mostly character- and paragraph-oriented.
   - Context packing is a rough character-to-token estimate with no structure-aware assembly for tables, slides, OCR, transcripts, or comparative questions.

4. **Grounding is prompt-enforced, not verifier-enforced**
   - `AnswerSynthesizer` relies on citation markers in the answer plus lexical-overlap heuristics to infer whether claims are grounded.
   - This is better than nothing, but it is still vulnerable to citation laundering and unsupported synthesis.

5. **Evaluation is underbuilt**
   - There are unit tests for retrieval/generation flows and operational metrics, but no offline relevance benchmark, no answer-faithfulness harness, and no online quality feedback loop.

6. **Neo4j is overloaded**
   - Neo4j is serving as graph store, vector store, and lexical index.
   - That is efficient for a single-node architecture, but it becomes a constraint when recall tuning, ANN performance, or multi-tenant scale pressure rises.

The short-term path should focus on **embedding versioning, retrieval fusion quality, reranking discipline, ingestion cleanup, and offline evaluation**. The long-term path should separate **graph reasoning from vector ANN retrieval**, add **query-class-aware orchestration**, and introduce **claim-level groundedness checks**.

## Current RAG Pipeline Breakdown

### 1. Ingestion and Parsing

The ingestion entry point is `IngestionOrchestrator` in [ai_service/src/ingestion/orchestrator.py](/home/surya/Projects/SAGE/ai_service/src/ingestion/orchestrator.py). It routes content to parser-specific connectors for PDF, web, image, audio, video, YouTube, and Office formats.

AI/ML techniques involved:
- OCR and vision-LMM style extraction for image-like inputs
- ASR for audio/video via Whisper-class models
- Heuristic parser selection by MIME type and extension

Observed strengths:
- Broad modality coverage
- Clean parser abstraction
- Async orchestration

Observed weakness:
- The ingestion layer does not appear to score extraction quality, normalize repeated boilerplate, or detect OCR corruption before indexing.

### 2. Chunking

Chunking is implemented in [ai_service/src/processing/chunking.py](/home/surya/Projects/SAGE/ai_service/src/processing/chunking.py).

Current behavior:
- `TextChunker` is paragraph-first with sentence-aware splitting and fixed overlap
- `SemanticChunker` exists but the system still defaults to paragraph chunking
- Budgets are configured in characters, not tokenizer-native units

AI/ML techniques involved:
- Rule-based segmentation
- Optional semantic chunking via embedding similarity

Industry-standard alternatives:
- Tokenizer-aware chunking
- Recursive splitters with document-structure rules
- Layout-aware chunking for PDFs/slides
- Query-time dynamic chunk expansion

### 3. Embeddings

Embeddings are generated in [ai_service/src/processing/embeddings.py](/home/surya/Projects/SAGE/ai_service/src/processing/embeddings.py).

Current behavior:
- Primary path: Jina embeddings API
- Fallback path: local SentenceTransformers
- Runtime fallback is automatic

AI/ML techniques involved:
- Dense retrieval with bi-encoder embeddings
- Cosine similarity over normalized vectors

Industry-standard references:
- Jina embeddings
- SentenceTransformers
- BGE, E5, GTE, OpenAI text embedding families

### 4. Storage and Indexing

Neo4j is the storage backbone for:
- Content chunks
- Entity graph
- Vector search
- Full-text search

Relevant code:
- [ai_service/src/retrieval/vector_search.py](/home/surya/Projects/SAGE/ai_service/src/retrieval/vector_search.py)
- [ai_service/src/retrieval/lexical_search.py](/home/surya/Projects/SAGE/ai_service/src/retrieval/lexical_search.py)
- [ai_service/src/retrieval/graph_search.py](/home/surya/Projects/SAGE/ai_service/src/retrieval/graph_search.py)

AI/ML and systems techniques involved:
- Dense retrieval
- Sparse/lexical retrieval
- Graph-assisted retrieval
- Approximate nearest neighbor search via vector index primitives

### 5. Query Processing

Query enhancement is in [ai_service/src/retrieval/query_enhancement.py](/home/surya/Projects/SAGE/ai_service/src/retrieval/query_enhancement.py).

Current behavior:
- LLM-generated query expansion
- Rule-based intent classification
- Regex-based entity extraction
- Optional cross-encoder reranking

AI/ML techniques involved:
- Query rewriting / expansion
- Cross-encoder reranking
- Lightweight query intent classification

Industry-standard alternatives:
- BM25-first rewrite policies
- intent-conditioned retrieval routing
- ColBERT-style late interaction
- learned query decomposition

### 6. Retrieval

Hybrid retrieval is implemented in [ai_service/src/retrieval/hybrid_retriever.py](/home/surya/Projects/SAGE/ai_service/src/retrieval/hybrid_retriever.py).

Current behavior:
- Combines lexical, vector, graph, and optional web search
- Merges candidates by static score weighting
- Deduplicates via chunk ID and high lexical overlap
- Neural mode adds query expansion and optional reranking

AI/ML techniques involved:
- Hybrid search
- Dense retrieval
- Sparse retrieval
- Cross-encoder reranking
- Web retrieval augmentation

### 7. Generation and Grounding

Generation is handled by [ai_service/src/generation/synthesizer.py](/home/surya/Projects/SAGE/ai_service/src/generation/synthesizer.py) and [ai_service/src/generation/prompts.py](/home/surya/Projects/SAGE/ai_service/src/generation/prompts.py).

Current behavior:
- Contexts are flattened into a single prompt block
- The model is instructed to answer only from provided context
- Answers are expected to emit citation markers
- Groundedness is inferred after generation from citation presence and token overlap

AI/ML techniques involved:
- Standard citation-based RAG prompting
- LLM generation with provider fallback
- Heuristic attribution validation

### 8. Metrics and Observability

Operational metrics exist in [ai_service/src/config/metrics.py](/home/surya/Projects/SAGE/ai_service/src/config/metrics.py), with middleware in [ai_service/src/middleware/observability.py](/home/surya/Projects/SAGE/ai_service/src/middleware/observability.py).

Current strengths:
- API latency metrics
- query and retrieval counters
- LLM timing and token metrics
- Neo4j metrics

Main limitation:
- There is very little quality instrumentation for retrieval effectiveness or answer faithfulness.

## Gap Analysis

## 1. Data Ingestion and Preprocessing

### Gap

The ingestion pipeline parses content and forwards it into chunking, but it does not appear to apply robust cleanup for:
- repeated headers/footers
- OCR artifacts
- page-number noise
- duplicated blocks across slides/pages
- parser-confidence-driven fallback logic

### Why It Happens

The current architecture optimizes for broad connector support and pipeline continuity. That is common early in multimodal RAG systems: parse first, normalize later. The cost is that the retrieval corpus inherits parser noise directly.

### AI/ML References

- OCR quality filtering
- layout-aware extraction
- boilerplate removal
- transcript normalization
- deduplication before embedding

### Impact

- Dense retrieval quality drops because noisy text pollutes embeddings
- Lexical retrieval returns repeated boilerplate chunks
- Entity extraction generates false entities from OCR mistakes
- Prompt context is wasted on low-value support text

### Real Failure Scenario

A scanned PDF with recurring footer text and OCR corruption produces many near-duplicate chunks. Vector search retrieves the footer repeatedly because it appears in every page. The answer cites multiple noisy chunks and misses the actual section containing the relevant policy.

### Recommended Improvements

Short term:
- Add pre-chunk normalization passes for header/footer stripping, whitespace cleanup, OCR junk filtering, and repeated-block removal
- Attach parser confidence and extraction mode metadata to each content block
- Add document-type-specific cleanup rules for PDFs, slides, transcripts, and web pages

Long term:
- Introduce layout-aware parsing for PDFs and presentations
- Add parser quality scoring and confidence-based routing to alternate extraction methods

## 2. Embedding Strategy and Model Selection

### Gap

`EmbeddingGenerator` can switch between Jina (`1024`) and local SentenceTransformers (`384`) at runtime depending on availability.

### Why It Happens

The current design optimizes for resilience and cost flexibility. That is sensible for service uptime, but it conflates **provider failover** with **index semantics**.

### AI/ML References

- Dense retrieval / bi-encoder embeddings
- embedding-family drift
- vector-space compatibility

### Impact

- Incompatible dimensions can break retrieval outright or force multiple index configurations
- Even if dimensions are normalized operationally, semantic spaces differ, so query embeddings and indexed chunk embeddings no longer align
- Retrieval quality becomes non-deterministic across deployments

### Real Failure Scenario

Documents are indexed using Jina embeddings. Later, Jina becomes unavailable, so queries are embedded with `all-MiniLM-L6-v2`. Neo4j vector retrieval now operates across different embedding manifolds. Results degrade sharply while the API still appears healthy.

### Recommended Improvements

Short term:
- Lock one embedding family per index
- Add `embedding_model`, `embedding_provider`, `embedding_dimensions`, and `embedding_version` metadata to every indexed chunk
- Refuse query-time fallback to a different family unless a matching index exists

Long term:
- Support parallel indexes during migrations
- Add evaluation gates before promoting a new embedding model

Trade-offs:
- Single-family locking reduces resilience
- But it is the correct trade if correctness matters more than silent degraded recall

## 3. Chunking Strategy and Context Window Optimization

### Gap

Chunking is primarily character-based with generic overlap. Context packing uses a rough chars-per-token heuristic and preserves only top-ranked chunks in order.

### Why It Happens

Character budgets are simple and fast. They are often used early because they avoid tokenizer dependencies and work across models. The problem is they ignore discourse boundaries and answer shape.

### AI/ML References

- semantic chunking
- tokenizer-aware splitting
- late fusion context assembly
- context compression

### Impact

- Multi-paragraph answers get split across chunk boundaries
- Tables and lists lose structure
- Citation markers point to fragments instead of full supporting passages
- Comparative queries underperform because evidence is not grouped by entity or theme

### Real Failure Scenario

A board deck contains a slide title, a table, and notes. The chunker splits by paragraph text only, losing table row associations. Retrieval finds the title and one value but not the comparative structure, so the answer hallucinates the missing table interpretation.

### Recommended Improvements

Short term:
- Switch chunk sizing from characters to tokenizer-native tokens
- Add content-type chunkers for prose, slides, transcripts, and tables
- Preserve structural metadata such as heading path, slide number, speaker segment, and section title
- Expand adjacent chunk retrieval for high-confidence citations instead of relying only on standalone chunks

Long term:
- Add hierarchical indexing: section summaries + leaf chunks
- Add query-type-aware context packing, such as grouping by document, entity, or timeline

## 4. Retrieval Quality: Recall, Precision, and Ranking

### Gap

Hybrid retrieval uses fixed score weights instead of calibrated fusion. This is fragile because lexical, vector, graph, and web scores do not share a common scale.

### Why It Happens

Static weighted fusion is straightforward to implement. It usually works acceptably in small systems but breaks as query diversity grows.

### AI/ML References

- hybrid retrieval
- BM25 / sparse retrieval
- dense retrieval
- Reciprocal Rank Fusion
- cross-encoder reranking
- MRR, nDCG, Recall@K

### Impact

- Exact-match queries may still lose to semantically similar but wrong vector hits
- Graph results can be overweighted or underweighted because graph scores are heuristic
- Web results can pollute workspace-grounded answers

### Real Failure Scenario

A user asks for a policy code like `FR-75`. Lexical search finds the exact chunk, but static fusion and reranking allow semantically related Paris chunks to dominate because vector similarity is higher than lexical normalization in that query distribution.

### Recommended Improvements

Short term:
- Replace weighted blending with Reciprocal Rank Fusion
- Keep per-source top-k candidate caps
- Make reranking the default for non-trivial queries
- Tune retrieval per query class: exact-match, definitional, multi-hop, comparative

Long term:
- Learn fusion weights from judged query sets
- Add query planners that select retrieval modes rather than enabling all sources by default

## 5. Vector Database Limitations

### Gap

Neo4j is used for vector search. That is practical, but it is not a best-in-class dedicated ANN system for large-scale dense retrieval.

### Why It Happens

Using one datastore reduces operational complexity and makes graph + chunk joins simple.

### AI/ML and systems references

- HNSW
- FAISS
- Qdrant
- Milvus
- Pinecone
- ANN recall/latency tuning

### Impact

- Limited flexibility for advanced ANN tuning
- Harder to scale vector workloads independently of graph workloads
- More difficult to add payload filtering, compression strategies, and tiered retrieval at scale

### Real Failure Scenario

As the corpus grows to millions of chunks, retrieval latency becomes variable because graph queries and vector queries compete for the same Neo4j resources. Tail latency rises and recall tuning options remain limited.

### Recommended Improvements

Short term:
- Keep Neo4j if the corpus remains moderate and graph locality matters
- Add explicit SLOs for vector recall/latency before moving off Neo4j

Long term:
- Split responsibilities:
  - Neo4j for entity graph and graph traversal
  - Dedicated ANN store for dense retrieval
- Evaluate:
  - Qdrant or Milvus for self-hosted scale and filtering flexibility
  - Pinecone for managed operational simplicity
  - FAISS for tightly controlled in-house deployments

Trade-offs:
- Split storage increases complexity and consistency burden
- But it gives better scale isolation and ANN performance controls

## 6. Query Understanding and Rewriting

### Gap

Query expansion is LLM-generated, entity extraction is regex-based, and intent classification is lightweight. There is no strong guardrail against bad rewrites or query drift.

### Why It Happens

This is a common early-stage approach: use an LLM for query expansion because it improves recall quickly. The failure mode is that recall gains can come at the expense of precision.

### AI/ML References

- query rewriting
- pseudo-relevance expansion
- intent classification
- named entity recognition

### Impact

- Ambiguous queries can drift into the wrong entity
- Comparative queries may be rewritten into independent factual searches
- Query expansion adds latency and cost even when unnecessary

### Real Failure Scenario

The user asks about "Apple margins versus Microsoft cloud". Query expansion broadens this into generic "Apple company performance" and "Microsoft Azure revenue" queries. Retrieval returns loosely relevant corporate facts rather than a direct comparative set.

### Recommended Improvements

Short term:
- Gate query expansion by query type and ambiguity score
- Prefer deterministic exact-match boosting when IDs, quoted strings, or entity-like tokens are present
- Replace regex entity extraction with a proper NER or retrieval-time entity linker

Long term:
- Add intent-conditioned retrieval orchestration
- Add decomposition for multi-hop and comparative queries

## 7. Graph Retrieval Quality

### Gap

Graph retrieval is entity-name-driven and relation expansion is shallow. It is not a true multi-hop retrieval planner with path scoring or relation semantics in ranking.

### Why It Happens

The graph layer currently acts as an enrichment source, not a reasoning engine. That is a legitimate design choice, but it means graph search has limited upside on complex questions.

### AI/ML References

- graph-assisted retrieval
- multi-hop retrieval
- entity linking
- path ranking

### Impact

- Good for direct entity lookups
- Weak for causal, comparative, and indirect relation questions
- Can introduce noise if entity extraction quality is inconsistent

### Real Failure Scenario

A user asks, "Which team reports to the executive mentioned in the Q3 reorg memo?" The graph has entities and some relationships, but retrieval is anchored on surface entity matching rather than scored relation paths. Relevant supporting chunks are missed.

### Recommended Improvements

Short term:
- Restrict graph retrieval to queries where entity-centric evidence is likely useful
- Rank graph candidates by path quality, chunk proximity, and entity confidence

Long term:
- Add explicit multi-hop query plans
- Improve relation extraction confidence and evidence storage
- Store provenance edges so graph hits can be tied more directly to text support

## 8. Context Fusion and Prompt Construction

### Gap

The prompt builder flattens retrieved contexts into a single list without contradiction management, evidence clustering, or source prioritization beyond retrieval order.

### Why It Happens

Flat prompts are simple and robust. They are also the default architecture in many RAG systems. The limitation is that they do not help the generator reason about source disagreement or evidence hierarchy.

### AI/ML References

- context packing
- evidence fusion
- source-aware prompting
- long-context optimization

### Impact

- The model may over-index on whichever context happens to appear first
- Contradictory web and workspace facts are not reconciled
- Comparative answers are not structured around evidence groups

### Real Failure Scenario

Internal docs say a product launch is delayed, while web search returns an older public launch date. Both appear in the same flat prompt. The model merges them into a muddled answer with weak citation discipline.

### Recommended Improvements

Short term:
- Separate workspace evidence from web evidence in the prompt
- Add explicit instruction precedence: workspace truth first unless the user requested external freshness
- Group evidence by source/document or by entity for comparative queries
- Add contradiction handling instructions

Long term:
- Introduce answer-plan prompting with sections like facts, conflicts, and conclusion
- Add context compression or summarization for large candidate sets before final generation

## 9. Response Generation and Grounding

### Gap

Grounding is enforced only through prompt instructions and post-hoc citation overlap heuristics.

### Why It Happens

This is a pragmatic citation-based RAG design. It is cheap and works reasonably well for straightforward factual answers, but it is not a reliable claim verifier.

### AI/ML References

- grounded generation
- faithfulness verification
- entailment checking
- attribution validation

### Impact

- The model can produce fluent but unsupported synthesis
- Citations can be syntactically present while semantically weak
- Confidence scoring is heuristic rather than calibrated

### Real Failure Scenario

Two chunks separately mention "Paris" and "2M people." The model writes a broader claim about urban economics and cites both chunks. The current overlap heuristic may accept the citations even though the synthesized claim is not actually supported.

### Recommended Improvements

Short term:
- Add stronger abstention behavior when support is weak or contradictory
- Score groundedness using claim-to-evidence checks rather than citation presence alone
- Separate answer confidence from retrieval confidence

Long term:
- Add a verifier pass for high-risk queries
- Move toward claim-level attribution or textual entailment checks

## 10. Evaluation and Feedback Loops

### Gap

The codebase has unit tests and metrics, but it does not have a real retrieval/generation evaluation program.

### Why It Happens

Operational functionality was prioritized over quality benchmarking. That is normal during initial system assembly, but it is a hard ceiling on production reliability.

### AI/ML References

- Recall@K
- Precision@K
- MRR
- nDCG
- context precision / context recall
- answer faithfulness
- human feedback and adjudication pipelines

### Impact

- Regressions in retrieval quality are hard to detect
- Model swaps cannot be evaluated rigorously
- Costs rise because expensive techniques cannot be justified against measurable quality gains

### Real Failure Scenario

The team upgrades the cross-encoder reranker and sees no obvious API failures. In reality, recall improves but citation precision drops because more loosely relevant chunks survive. Without offline evals, the regression lands silently.

### Recommended Improvements

Short term:
- Build a small judged benchmark set covering exact-match, semantic, comparative, multi-hop, no-support, and freshness queries
- Track Recall@K, MRR, nDCG, answer faithfulness, citation precision, and abstention quality
- Add regression tests for retrieval ranking and grounded-answer behavior

Long term:
- Add online feedback capture from users and internal reviewers
- Add release gates for embedding, reranking, and prompt changes

## Proposed Improvements

## Short-Term Fixes

### Retrieval and Ranking

- Replace weighted score fusion in `HybridRetriever` with Reciprocal Rank Fusion
- Make cross-encoder reranking default for final candidate selection
- Route exact-match queries to lexical-first retrieval
- Keep web retrieval opt-in or clearly second-tier for workspace-grounded answers

### Index Integrity

- Introduce explicit embedding version metadata on chunks and indexes
- Prevent cross-family query/index mixing
- Add reindex workflows for embedding migrations

### Chunking and Ingestion

- Move to tokenizer-aware chunk sizing
- Add document-type-specific chunking
- Normalize parser output before chunking
- Preserve section titles, heading paths, timestamps, and slide context

### Grounding

- Strengthen prompts with source precedence and contradiction instructions
- Add support-strength thresholds for abstention
- Improve citation validation beyond simple lexical overlap

### Evaluation and Observability

- Add an offline eval suite and labeled query set
- Record:
  - rewrite variants
  - source candidate counts
  - rerank deltas
  - chunk/token budget used
  - unsupported-answer rate
  - citation precision and source diversity

## Long-Term Redesigns

### Retrieval Architecture

- Split graph and vector infrastructure when scale justifies it
- Keep Neo4j for entity graph traversal
- Use a dedicated ANN backend for dense retrieval

### Query Orchestration

- Introduce retrieval planners by query class:
  - exact-match
  - semantic factual
  - comparative
  - multi-hop
  - freshness-sensitive

### Grounded Answering

- Add claim-level attribution
- Add verifier passes for enterprise or high-risk workflows
- Add contradiction-aware answer synthesis

### Quality Systems

- Formalize model promotion with eval gates
- Add analyst review workflows
- Build continuous feedback loops between user behavior, judged datasets, and retrieval tuning

## Trade-offs and Risks

### Latency vs Accuracy

- Mandatory reranking improves precision but adds latency
- Query expansion improves recall but adds cost and drift risk
- Verifier passes improve faithfulness but are expensive

Recommended production posture:
- Keep fast path for obvious exact-match/simple queries
- Use expansion, reranking, or verification selectively

### Cost vs Quality

- Better embeddings, rerankers, and verifier models improve quality
- But without offline evals, spend increases blindly

Recommended posture:
- Measure every expensive stage against benchmark gains

### Scalability vs Simplicity

- A single Neo4j-centered architecture is simple to operate
- A split graph/vector architecture scales better but increases consistency complexity

Recommended posture:
- Stay unified until the system hits measurable latency/recall limits
- Then split intentionally, not preemptively

## Final Recommendations and Roadmap

### Phase 1: Stabilize Correctness

- Lock embedding/index compatibility
- add retrieval evaluation
- replace static fusion with RRF
- make reranking default on non-trivial queries
- add ingestion cleanup

### Phase 2: Improve Groundedness

- upgrade prompt structure
- separate workspace and web evidence
- improve abstention and citation validation
- add groundedness and citation-precision metrics

### Phase 3: Scale the Retrieval Architecture

- add query-class-aware orchestration
- improve graph retrieval path scoring
- evaluate dedicated ANN infrastructure if corpus size or tail latency demands it

### Phase 4: Production Quality Loop

- benchmark every model/index/prompt change
- add reviewer feedback pipelines
- turn retrieval and groundedness metrics into release gates

## Bottom Line

SAGE is already structurally ahead of many early RAG systems because it has multimodal ingestion, hybrid retrieval, graph augmentation, reranking hooks, and observability foundations. The next step is not adding more retrieval modes. The next step is **making the current modes trustworthy, calibrated, and measurable**.

That means:
- one embedding family per index
- calibrated fusion instead of static weights
- structure-aware chunking
- stronger grounding checks
- real evaluation datasets
- architecture separation only when scale proves it is necessary
