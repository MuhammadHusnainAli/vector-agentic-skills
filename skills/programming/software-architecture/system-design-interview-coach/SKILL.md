---
name: system-design-interview-coach
description: "Coach candidates through system design interviews and run realistic mock sessions: a 45-minute framework (clarify requirements, estimate, API, data model, high-level design, deep dives, bottlenecks and trade-offs, wrap-up), what interviewers at different levels (mid, senior, staff) look for, back-of-envelope numbers worth memorising, a building-block toolkit (load balancers, caches, queues, sharding, replication, CDNs, consistent hashing, search, blob storage), a question bank with grading rubrics (URL shortener, rate limiter, news feed, chat, notification system, web crawler, typeahead, ride sharing, payments, video streaming, distributed key-value store), interviewer-style follow-up questions, and structured feedback after each mock. Reviews answers for jumping into components before requirements, no numbers, single points of failure, ignoring consistency and failure modes, and monologues without checking in. Use when preparing for or practising system design interviews."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# System Design Interview Coach

System design interviews test whether you can take a vague prompt, turn it into requirements, make reasoned trade-offs
under time pressure, and communicate them. They don't test whether you can name every AWS service. Candidates usually
fail on process, not knowledge: they draw boxes before asking how many users there are, never put a number on anything,
or spend 30 minutes on the database schema. This skill teaches a repeatable framework, runs mock interviews as a
demanding interviewer, and gives rubric-based feedback.

## Trigger Conditions

Activate this skill when the user:
- Prepares for a system design interview at any level
- Wants a mock interview, feedback on an answer, or a study plan
- Asks how to approach a classic question (URL shortener, chat, news feed, rate limiter)

Deep dives with numbers: [capacity-estimation-calculator](../capacity-estimation-calculator/SKILL.md) (`estimate.py`), [scalability-bottleneck-analyzer](../scalability-bottleneck-analyzer/SKILL.md),
[rate-limiter-system-designer](../rate-limiter-system-designer/SKILL.md), [url-shortener-system-designer](../url-shortener-system-designer/SKILL.md), [distributed-consensus-pattern-explainer](../distributed-consensus-pattern-explainer/SKILL.md).

## The 45-Minute Framework

| Minutes | Step | Output on the whiteboard |
|---------|------|--------------------------|
| 0-5 | Clarify | Functional requirements (3-5 core), non-functional (scale, latency, availability, consistency), out of scope |
| 5-10 | Estimate | QPS (avg and peak), storage per year, bandwidth, read/write ratio |
| 10-15 | API and data model | Main endpoints, entities, access patterns |
| 15-25 | High-level design | Clients, LB, services, data stores, caches, queues; walk one request end to end |
| 25-40 | Deep dives | 2-3 hardest parts (interviewer often picks): scaling the hot path, consistency, failure handling |
| 40-45 | Wrap-up | Bottlenecks, trade-offs made, what you'd do with more time, monitoring |

## Level Expectations

| Level | Expected |
|-------|----------|
| Mid | Working design for the core flow, sensible components, some numbers |
| Senior | Drives the conversation, quantifies, identifies bottlenecks and failure modes, justifies trade-offs |
| Staff+ | Frames the problem, scopes ruthlessly, multiple options with trade-offs, operability, evolution, org impact |

## Mock Interview Mode

```
1. Give the prompt only ("Design a URL shortener"); answer clarifying questions as an interviewer would
2. Hold the time box per step; interrupt with follow-ups (references/question-bank.md)
3. Push on weak spots: "What happens when this cache node dies?" "How many servers is that?"
4. Score with the rubric (references/framework-and-rubric.md); give 3 strengths, 3 improvements, 1 drill
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SD001 | high | Design before requirements and scale are clarified |
| SD002 | high | No estimates; components not sized |
| SD003 | medium | Single points of failure unaddressed |
| SD004 | medium | Consistency and failure modes never discussed |
| SD005 | medium | Too long on one area; no deep dive on the hard part |
| SD006 | low | Monologue without checking in with the interviewer |

## Output

Framework cheat sheet, mock interview transcript with interviewer follow-ups, rubric scores, specific feedback, and a
study plan with drills.

## Additional Resources

| File | Content |
|------|---------|
| [framework-and-rubric.md](references/framework-and-rubric.md) | Step scripts, numbers to know, building blocks, scoring rubric, feedback template, study plan |
| [question-bank.md](references/question-bank.md) | 12 classic questions with key requirements, core ideas, deep-dive follow-ups and common mistakes |
