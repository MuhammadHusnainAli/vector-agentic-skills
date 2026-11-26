# Workshop Playbook

## Invitation (send a week before)

"We're mapping how [process/business] works end to end, to decide [decision]. We need people who do the work in
[departments]. No preparation needed; bring your knowledge of what really happens, including the workarounds."

## Big Picture agenda (half day)

| Time | Step | Facilitator notes |
|------|------|-------------------|
| 0:00 | Kick-off: goal, rules, the orange sticky | Show 2 example events; "past tense, something the business cares about" |
| 0:10 | Chaotic exploration (silent) | Everyone writes events and places them roughly in time; quantity over quality |
| 0:45 | Enforce the timeline | Group duplicates, sort left to right; parallel flows as swimlanes |
| 1:15 | Pivotal events | Mark 4-8 events where the process changes hands or phase; draw vertical lines |
| 1:30 | Break | |
| 1:45 | Narrative walk-through | One volunteer narrates left to right; others challenge; add missing events |
| 2:30 | Reverse narrative | Walk backwards: "what had to happen before this?" uncovers gaps |
| 2:50 | Hotspots | Everyone marks problems, questions, conflicts in red |
| 3:15 | People and systems | Add actors and external systems where they matter |
| 3:30 | Opportunities and vote | Dot-vote the most important hotspots/opportunities |
| 3:50 | Wrap-up | Agree next steps and owners |

## Process Level additions

Grammar: Actor + Read model -> Command -> (System/Aggregate) -> Event -> Policy -> Command ... Walk one process end to
end, add read models (what information the person needs to decide), policies ("whenever payment fails, notify customer").

## Design Level additions

Group commands/events around the aggregate (pale yellow) that enforces the rules; name invariants; check whether events
from one aggregate trigger policies on another (eventual consistency).

## Prompts for stuck moments

- "What happens right before this? And right after?"
- "Who cares that this happened?"
- "Is this always true, or does it depend? On what?"
- "What do you do when this goes wrong?"
- "Where do you wait for someone else?"
- "Is that the same thing as [term] in [department]?"
- Someone arguing for a solution: "Let's capture that as an opportunity and keep mapping the problem."

## Remote setup

Miro/Mural board with a long canvas, a sticky legend, a parking lot for questions, pre-drawn swimlanes; cameras on;
breakout rooms per area for chaotic exploration; time-boxes shown; a helper who moves stickies for less tool-fluent
participants. Shorter sessions (2-3 h) over several days.
