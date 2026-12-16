"use client";

import { useMemo, useRef, useState } from "react";
import { ContactForm } from "./contact-form";
import { ArrowRight, Check, Pen, Server, Shield, Users } from "./icons";

export type PlannerLine = { key: string; title: string; count: number };

const NEEDS = [
  {
    id: "extend",
    icon: Pen,
    need: "Our agents should know our internal tools, APIs and conventions.",
    stop: "Extend",
    offer: "Custom skill authoring",
    scope: [
      "A working session on your stack, standards and the tasks agents get wrong today",
      "Skills written in the same format: SKILL.md, references and scripts tested in CI",
      "Delivered into your repository or your private registry",
    ],
  },
  {
    id: "host",
    icon: Server,
    need: "Some skills must never leave our network.",
    stop: "Host",
    offer: "Private skill registry",
    scope: [
      "Hosted in your cloud or a private Git repository",
      "The same install commands your engineers already use: npx skills, the plugin marketplace, curl",
      "Public and internal skills in one searchable catalogue",
    ],
  },
  {
    id: "govern",
    icon: Shield,
    need: "Security reviews what an agent can run before it reaches engineers.",
    stop: "Govern",
    offer: "Governance & audit",
    scope: [
      "Review and approval before a skill or a new version reaches engineers",
      "Version pinning and an audit trail of who approved what",
      "A software bill of materials for every script a skill ships",
    ],
  },
  {
    id: "scale",
    icon: Users,
    need: "We are rolling out to many teams and need one way to install and support it.",
    stop: "Scale",
    offer: "Team rollout & support",
    scope: [
      "Install bundles per team or role",
      "Single sign-on for a private catalogue",
      "A support agreement and onboarding workshops for your engineers",
    ],
  },
] as const;

const SIZES = ["Under 25", "25 to 250", "250+"];

export function RolloutPlanner({ lines }: { lines: PlannerLine[] }) {
  const [needs, setNeeds] = useState<string[]>(["govern"]);
  const [picked, setPicked] = useState<string[]>([]);
  const [size, setSize] = useState(SIZES[1]);
  const [sent, setSent] = useState(0);
  const formRef = useRef<HTMLDivElement>(null);

  const toggle = (list: string[], set: (v: string[]) => void, id: string) =>
    set(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);

  const chosen = NEEDS.filter((n) => needs.includes(n.id));
  const chosenLines = lines.filter((l) => picked.includes(l.key));
  const skillCount = chosenLines.reduce((n, l) => n + l.count, 0);

  const message = useMemo(() => {
    const out = [
      `Team size: ${size}`,
      `Sub-categories of interest: ${chosenLines.length ? chosenLines.map((l) => l.title).join(", ") : "not decided yet"}`,
      "",
      "Our plan:",
      "1. Adopt: start with the public catalogue",
      ...chosen.map((n, i) => `${i + 2}. ${n.stop}: ${n.offer}`),
      "",
      "What we need:",
      ...chosen.map((n) => `- ${n.need}`),
      "",
      "Anything else:",
    ];
    return out.join("\n");
  }, [chosen, chosenLines, size]);

  return (
    <>
      <div className="planner">
        <div className="planner-inputs">
          <fieldset>
            <legend>What does your organisation need?</legend>
            <div className="need-list">
              {NEEDS.map(({ id, icon: Icon, need, offer }) => (
                <label key={id} className="need" data-on={needs.includes(id) || undefined}>
                  <input type="checkbox" checked={needs.includes(id)} onChange={() => toggle(needs, setNeeds, id)} />
                  <span className="need-icon" aria-hidden="true">
                    <Icon />
                  </span>
                  <span className="need-txt">
                    <b>{need}</b>
                    <small>{offer}</small>
                  </span>
                  <span className="need-check" aria-hidden="true">
                    <Check />
                  </span>
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset>
            <legend>Which sub-categories will your engineers use first?</legend>
            <div className="line-chips">
              {lines.map((l) => (
                <button
                  key={l.key}
                  type="button"
                  aria-pressed={picked.includes(l.key)}
                  onClick={() => toggle(picked, setPicked, l.key)}
                >
                                    {l.title}
                  <small>{l.count}</small>
                </button>
              ))}
            </div>
          </fieldset>

          <fieldset>
            <legend>How many engineers will use it?</legend>
            <div className="seg" role="radiogroup">
              {SIZES.map((s) => (
                <button key={s} type="button" role="radio" aria-checked={size === s} onClick={() => setSize(s)}>
                  {s}
                </button>
              ))}
            </div>
          </fieldset>
        </div>

        <aside className="planner-route" aria-live="polite">
          <h2>Your plan</h2>
          <ol className="plan">
            <li className="plan-stop">
              <span className="plan-marker" aria-hidden="true" />
              <b>Adopt</b>
              <span className="plan-offer">Public catalogue, free</span>
              <p>
                {chosenLines.length
                  ? `Start with ${skillCount} skills from ${chosenLines.map((l) => l.title).join(", ")}, pinned in your repositories.`
                  : "Start with the public skills your teams already use, pinned in your repositories."}
              </p>
            </li>
            {chosen.map((n) => (
              <li key={n.id} className="plan-stop">
                <span className="plan-marker" aria-hidden="true" />
                <b>{n.stop}</b>
                <span className="plan-offer">{n.offer}</span>
                <ul>
                  {n.scope.map((x) => (
                    <li key={x}>{x}</li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
          {chosen.length === 0 && (
            <p className="plan-empty">Tick a need on the left to add a stop. The public catalogue alone is free to use.</p>
          )}
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              setSent((n) => n + 1);
              requestAnimationFrame(() => formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
            }}
          >
            Send this plan to the team <ArrowRight />
          </button>
          <p className="plan-note">No prices or commitments here. We reply within two working days with a scoped proposal.</p>
        </aside>
      </div>

      <div className="planner-form" ref={formRef} id="plan-form">
        <div className="contact-copy">
          <h2>Send your plan</h2>
          <p>
            Your plan is already in the message. Add your details and anything we should know, such as internal tools,
            compliance requirements or a timeline.
          </p>
        </div>
        <div className="contact-card">
          <ContactForm key={sent} preset={{ topic: "Enterprise rollout", message }} />
        </div>
      </div>
    </>
  );
}
