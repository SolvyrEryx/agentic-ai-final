# Scenario 7_out_of_scope: Out-of-scope request

- **Mode:** offline (`offline-rules / offline-hash-bow-v2`)
- **Demonstrates:** Triage recognises the request is unrelated and politely declines without retrieval.
- **Expected status:** out_of_scope
- **Actual status:** out_of_scope

## Customer message

> Can you recommend a good pizza place near me?

## Agent hand-offs

1. **Triage Agent** - classified request: category=out_of_scope, error_codes=[], demands=[] -> out_of_scope
2. **Responder** - sent final answer: status=out_of_scope

## Final answer

I'm the Nimbus R7 support assistant, so I can only help with the Nimbus R7 robot vacuum - troubleshooting, error codes, maintenance, charging, connectivity and warranty questions.
