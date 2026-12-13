"""Workflow diagram as Graphviz DOT (rendered in the browser by st.graphviz_chart)."""

WORKFLOW_DOT = r"""
digraph FixPilot {
  rankdir=TB; bgcolor="transparent"; nodesep=0.5; ranksep=0.45;
  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#1f3b63", fillcolor="#eef3fb"];
  edge [fontname="Helvetica", fontsize=9, color="#555555"];

  user    [label="Customer\nquestion", shape=ellipse, fillcolor="#ffffff"];
  triage  [label="1. Triage Agent\nclassify + extract facts", fillcolor="#dbe9ff"];
  trouble [label="2. Troubleshooting Agent\nretrieve + draft cited answer", fillcolor="#dbe9ff"];
  rag     [label="RAG index\nChromaDB\n(doc, page, section)", shape=cylinder, fillcolor="#fff4d6"];
  review  [label="3. Policy Reviewer Agent\nguardrails + claim check", fillcolor="#dbe9ff"];
  escal   [label="Escalation\nticket + limitation", fillcolor="#ffe1e1"];
  human   [label="Human Review\n(approve / edit / reject)", shape=box3d, fillcolor="#ffe1e1"];
  respond [label="Final answer\nwith citations", shape=ellipse, fillcolor="#e3f6e3"];

  user -> triage;
  triage -> trouble [label="triage JSON"];
  triage -> respond [label="clarify /\nout of scope", style=dashed];
  trouble -> rag [dir=both, label="query / passages"];
  trouble -> review [label="draft + evidence"];
  review -> trouble [label="REVISE\n(feedback)", color="#d97706", fontcolor="#d97706"];
  review -> respond [label="APPROVE", color="#15803d", fontcolor="#15803d"];
  review -> escal [label="ESCALATE", color="#b91c1c", fontcolor="#b91c1c"];
  escal -> human [label="interrupt()"];
  human -> respond [label="resume"];
}
"""
