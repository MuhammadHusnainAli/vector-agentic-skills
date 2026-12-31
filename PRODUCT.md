# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Two audiences, served side by side (confirmed 2026-12-16):

- **Individual developers and practitioners** using Claude Code, Codex, Cursor, Gemini CLI, OpenCode or GitHub Copilot. They search for a skill for the job in front of them (SQL, Python, Rust, backend APIs, FastAPI, architecture, Azure cloud, Excel, classical ML, UI design, language teaching), read what it does, and install it in one command.
- **Enterprise evaluators**: engineering leads, platform teams and heads of AI enablement deciding whether to roll agent skills out across an organisation. They need to see the catalogue's depth and quality, and a clear path to talk to the team about private and governed use.

## Product Purpose

Vector Agentic Skills is an open-source index of production-grade Agent Skills: folders with a `SKILL.md`, `references/` and tested `scripts/` that any SKILL.md-reading agent loads as-is. The website lets people search, read every file and install a skill, a sub-category or the whole set. Success means a developer finds and installs the right skill within a minute, and an enterprise evaluator leaves with a reason to contact the team.

## Positioning

Every skill ships with references and helper scripts that are smoke-tested in CI. The scripts are written in the skill's own language (std-only Rust, stdlib Python, dependency-free Node), so the agent checks its answers instead of guessing. Skills are grouped as category, then sub-category, then skill, and they install straight from the website through `/.well-known/agent-skills`, with no GitHub round trip.

## Operating Context

Visitors arrive from search engines, GitHub and agent marketplaces, usually mid-task at a desk with a terminal open beside the browser. They copy install commands (npx skills, the Claude Code plugin marketplace, curl, git), open reference and script files, and use ⌘K search. Enterprise evaluators read on a laptop, often sharing pages in a team review.

## Capabilities and Constraints

- Next.js static export, deployed to Cloudflare Pages. Pages are generated from `../skills` with no code changes per skill.
- Routes: `/`, `/skills/`, `/skills/[name]/`, `/skills/[name]/[file]/`, `/categories/` and its two nested levels, `/install/`, `/contact/`. Keep every URL, the sitemap, robots and canonical links.
- Features to keep: ⌘K command palette, hero search, install tabs, reference/script file popup, terminal demo, contact form (Web3Forms with a mailto fallback), view-transition navigation.
- AdSense is removed in the redesign (decision 2026-12-16).
- Enterprise offerings to present (confirmed, shown as contact paths with no prices, SLAs, figures or customer claims): private skill registry, custom skill authoring, governance and audit, team rollout and support. The user asked for these to be presented "in a different way", not as a standard pricing table.
- Current totals (they change every build, so always compute them): 299 skills, 366 scripts, 789 reference docs, 6 categories, 11 sub-categories.

## Brand Commitments

- Name: "Vector Agentic Skills", built by Vector AI Lab (vector-ai-lab.com). Contact: agenticskills@vector-ai-lab.com.
- Voice: plain, specific, practical. Describe what a skill does and ships, with no hype.

## Evidence on Hand

- Real catalogue data: `catalog.json` and `skills/**/SKILL.md`, including descriptions, scripts, references and git dates.
- README tables listing each script and what it checks.
- None of these exist yet, so don't invent them: customer logos, testimonials, enterprise pricing, SLAs, usage numbers, certifications.

## Product Principles

1. Show the real file: a skill's own SKILL.md, scripts and references are the best evidence.
2. Install is never more than one copy away.
3. Developers and enterprises read the same catalogue. Enterprise is a way of using it, not a separate product.
4. Make no claim the repository can't back up.
