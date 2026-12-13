# Scenario 6_clarifying_question: Missing information -> clarifying question

- **Mode:** offline (`offline-rules / offline-hash-bow-v2`)
- **Demonstrates:** Triage detects that coverage depends on the purchase date and asks for it instead of guessing.
- **Expected status:** needs_info
- **Actual status:** needs_info

## Customer message

> Is my robot still under warranty? The battery barely lasts 30 minutes now.

## Agent hand-offs

1. **Triage Agent** - classified request: category=warranty_return, error_codes=[], demands=[] -> needs_info
2. **Responder** - sent final answer: status=needs_info

## Final answer

To check your warranty coverage I need to know when you bought the robot (approximate date or how many months ago) and whether you have proof of purchase. Could you tell me?
