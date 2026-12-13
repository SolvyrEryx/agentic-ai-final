# FixPilot workflow

## Agent graph (LangGraph)

```mermaid
flowchart TD
    U([Customer question]) --> T["1 - Triage Agent<br/>classify + extract facts"]
    T -- "out of scope / missing info" --> R([Final response])
    T -- "triage JSON" --> TS["2 - Troubleshooting Agent<br/>retrieve + draft cited answer"]
    TS <-- "query / passages<br/>(doc, page, section)" --> DB[(ChromaDB<br/>vector index)]
    TS -- "draft + evidence" --> PR["3 - Policy Reviewer Agent<br/>guardrails + claim check"]
    PR -- "REVISE + feedback" --> TS
    PR -- "APPROVE" --> R
    PR -- "ESCALATE" --> E["Escalation<br/>ticket + honest limitation"]
    E -- "interrupt()" --> H{{"Human reviewer<br/>approve / edit / reject"}}
    H -- "Command(resume=...)" --> R

    classDef agent fill:#dbe9ff,stroke:#1f3b63;
    classDef human fill:#ffe1e1,stroke:#b91c1c;
    class T,TS,PR agent;
    class E,H human;
```

## Sequence: unsupported promise is corrected

```mermaid
sequenceDiagram
    actor C as Customer
    participant T as Triage Agent
    participant S as Troubleshooting Agent
    participant V as Vector index
    participant P as Policy Reviewer Agent
    C->>T: "E3 again... confirm you'll send me a new one"
    T->>S: {category: error_code, error_codes: [E3], demands: [replacement]}
    S->>V: E3 query + warranty-policy query
    V-->>S: Manual §5.2 p.5, FAQ §4.2 p.4, Warranty Policy §5 p.4 ...
    S->>P: draft (contains "we will send you a free replacement")
    P-->>S: REVISE - violates Warranty Policy §5.2, explain RMA process instead
    S->>P: revised draft with cited RMA process
    P-->>C: APPROVE - corrected, cited answer
```

## Sequence: contradictory documents are escalated

```mermaid
sequenceDiagram
    actor C as Customer
    participant T as Triage Agent
    participant S as Troubleshooting Agent
    participant P as Policy Reviewer Agent
    actor H as Human specialist
    C->>T: "error E5 - what should I do?"
    T->>S: {category: error_code, error_codes: [E5]}
    S->>P: draft citing Manual §5.4 (p.6) and Service Bulletin SB-07 §2 (p.1)
    P->>P: guardrail: Bulletin says "Do not hold Power 10 s", Manual instructs it
    P-->>C: limitation stated + ticket number (no guessing)
    P->>H: ticket with reason, draft and evidence (graph paused)
    H-->>C: edited, verified answer (graph resumed)
```

## State passed between nodes

| Field | Written by | Read by |
|---|---|---|
| `triage` | Triage Agent | Troubleshooting Agent, Policy Reviewer, Responder |
| `evidence` (list of chunks with doc/page/section/score) | Troubleshooting Agent | Policy Reviewer, Escalation, Responder |
| `draft`, `first_draft` | Troubleshooting Agent | Policy Reviewer, Human reviewer, Responder |
| `guardrails`, `review` | Policy Reviewer Agent | Troubleshooting Agent (on REVISE), Escalation |
| `revision_count` | Troubleshooting Agent | Policy Reviewer (max revisions) |
| `ticket_id`, `human_decision` | Escalation / Human review | Responder |
| `trace` (append-only) | every node | UI "Agent Trace" tab, evidence files |
