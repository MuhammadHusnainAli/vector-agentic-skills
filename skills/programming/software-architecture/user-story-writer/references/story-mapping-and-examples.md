# Story Mapping and Examples

## Story mapping (Jeff Patton)

1. Backbone: user activities left to right in journey order (Browse -> Choose -> Checkout -> Track).
2. Under each activity, user tasks; under tasks, stories by priority top to bottom.
3. Draw horizontal lines for releases: the first line is the walking skeleton/MVP through every activity.
4. Review the map with users and stakeholders; it shows gaps a flat backlog hides.

## Job stories (Alan Klement)

"When I'm restocking my office supplies on Monday morning, I want to reorder last month's order, so I can get back to work
quickly." Use when the situation and motivation matter more than the persona.

## Before / after

| Before | After |
|--------|-------|
| As a user I want a reorder button | As a returning customer I want to reorder a past order in one step so that restocking takes seconds |
| As a developer I want an orders table | (Part of the first story that stores orders; not a story) |
| Build order history API | As a customer I want to see my last 12 months of orders so that I can find what I bought |
| As an admin I want everything about users manageable | Split: view user, disable user, reset MFA, export user data (GDPR) |
| As a user I want the page to be fast | Acceptance criterion: order history loads in < 1 s p95 for 200 orders |

## Definition of ready (lightweight)

- [ ] User, capability and outcome clear
- [ ] Acceptance criteria written and agreed
- [ ] Small enough for the sprint; dependencies known
- [ ] Designs/data available if needed
- [ ] Team has discussed it

## Sources

Jeff Patton, *User Story Mapping*; Mike Cohn, *User Stories Applied*; Ron Jeffries, "Essential XP: Card, Conversation,
Confirmation" (2001); Alan Klement, *When Coffee and Kale Compete* (job stories).
