"""
Agent client - sends flagged covert-channel clusters to Claude for tiered
risk classification. Deliberately does NOT try to declare malicious/benign
with certainty - see the tiering rationale in the system prompt below.
"""

import json
import os
import anthropic

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """You are a covert-channel triage analyst. You receive a \
structured cluster of file-permission-change events that already passed \
statistical thresholds for frequency and bit-oscillation anomalies. Your \
job is NOT to declare whether this is malicious - you do not have enough \
context to know that with certainty, and false certainty here is worse \
than useful ambiguity.

For the cluster you receive, respond ONLY with JSON in this exact shape,
no preamble, no markdown fences:

{
  "label": "likely_benign" | "needs_review" | "high_confidence_anomaly",
  "explanation": "plain-language description of the pattern and why you chose this tier"
}

Never assign "high_confidence_anomaly" unless the pattern is inconsistent
with every common benign explanation you can think of (package managers,
build systems, container runtimes commonly chmod frequently). When
uncertain, default to "needs_review" - a human analyst deciding is always
an acceptable outcome; a false "likely_benign" is not.
"""


def classify_cluster(cluster: dict) -> dict:
    """
    Takes a flagged cluster dict from PermissionChannelDetector and returns
    a tier dict: {"label": ..., "explanation": ...}
    Falls back to a safe default if the API call fails - never let a
    network hiccup crash the sensor thread.
    """
    try:
        message = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=300,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": json.dumps({
                        "path": cluster["path"],
                        "event_count": cluster["event_count"],
                        "exec_bit_oscillations": cluster["exec_bit_oscillations"],
                        "distinct_pids": cluster["distinct_pids"],
                        "window_seconds": cluster["window"],
                    }),
                }
            ],
        )
        text = message.content[0].text.strip()
        return json.loads(text)

    except Exception as e:
        return {
            "label": "needs_review",
            "explanation": f"Agent call failed ({e}); defaulting to review.",
        }
