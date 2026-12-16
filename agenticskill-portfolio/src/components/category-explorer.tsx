"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, ArrowUpRight, ChevronDown } from "./icons";

export type ExplorerSkill = { name: string; description: string; sub: string; refs: number; scripts: number };
export type ExplorerSub = { slug: string; title: string; description: string; skills: number; scripts: number; top: string[] };
export type ExplorerCategory = {
  slug: string;
  title: string;
  description: string;
  skills: number;
  scripts: number;
  subs: ExplorerSub[];
  skillList: ExplorerSkill[];
};

const SKILL_PREVIEW = 12;

function trim(s: string, n: number) {
  return s.length > n ? `${s.slice(0, n).replace(/[\s,;:]+\S*$/, "")}…` : s;
}

/**
 * All categories as numbered panels. Opening one expands it in place and shows
 * its sub-categories or its skills as cards. The open panel is kept in the URL hash.
 */
export function CategoryExplorer({ categories }: { categories: ExplorerCategory[] }) {
  const [open, setOpen] = useState<string | null>(null);
  const [view, setView] = useState<Record<string, "subs" | "skills">>({});

  // Open the panel named in the hash (deep links such as /categories/#ai-ml).
  useEffect(() => {
    const fromHash = () => {
      const h = decodeURIComponent(window.location.hash.slice(1));
      if (categories.some((c) => c.slug === h)) setOpen(h);
    };
    fromHash();
    window.addEventListener("hashchange", fromHash);
    return () => window.removeEventListener("hashchange", fromHash);
  }, [categories]);

  const toggle = (slug: string) => {
    const next = open === slug ? null : slug;
    setOpen(next);
    history.replaceState(null, "", next ? `#${next}` : window.location.pathname);
  };

  return (
    <ol className="cx">
      {categories.map((c, ci) => {
        const isOpen = open === c.slug;
        const mode = view[c.slug] ?? (c.subs.length > 1 ? "subs" : "skills");
        const panelId = `cx-panel-${c.slug}`;
        return (
          <li key={c.slug} id={c.slug} className="cx-item" data-open={isOpen || undefined}>
            <h2 className="cx-h">
              <button type="button" className="cx-head" aria-expanded={isOpen} aria-controls={panelId} onClick={() => toggle(c.slug)}>
                <span className="cx-no">§ {ci + 1}</span>
                <span className="cx-title">
                  <b>{c.title}</b>
                  <span>{c.description}</span>
                </span>
                <span className="cx-stats">
                  <span>
                    <b>{c.skills}</b> skills
                  </span>
                  <span>
                    <b>{c.subs.length}</b> {c.subs.length === 1 ? "sub-category" : "sub-categories"}
                  </span>
                </span>
                <span className="cx-chev" aria-hidden="true">
                  <ChevronDown />
                </span>
              </button>
            </h2>
            <div className="cx-panel" id={panelId} role="region" aria-label={c.title} inert={!isOpen}>
              <div className="cx-inner">
                <div className="cx-bar">
                  <div className="seg" role="radiogroup" aria-label={`Show in ${c.title}`}>
                    <button
                      type="button"
                      role="radio"
                      aria-checked={mode === "subs"}
                      onClick={() => setView((v) => ({ ...v, [c.slug]: "subs" }))}
                    >
                      Sub-categories · {c.subs.length}
                    </button>
                    <button
                      type="button"
                      role="radio"
                      aria-checked={mode === "skills"}
                      onClick={() => setView((v) => ({ ...v, [c.slug]: "skills" }))}
                    >
                      Skills · {c.skills}
                    </button>
                  </div>
                  <Link href={`/categories/${c.slug}/`} className="text-link">
                    Open {c.title} <ArrowRight />
                  </Link>
                </div>

                {mode === "subs" ? (
                  <ul className="cx-grid" key="subs">
                    {c.subs.map((s, i) => (
                      <li key={s.slug} style={{ "--i": i } as React.CSSProperties}>
                        <Link href={`/categories/${c.slug}/${s.slug}/`} className="cx-card cx-sub">
                          <span className="cx-card-top">
                            <span className="cx-card-no">
                              {ci + 1}.{i + 1}
                            </span>
                            <ArrowUpRight />
                          </span>
                          <b>{s.title}</b>
                          <span className="cx-card-desc">{trim(s.description, 140)}</span>
                          <span className="cx-tags">
                            {s.top.map((t) => (
                              <span key={t}>{t}</span>
                            ))}
                          </span>
                          <span className="cx-card-foot">
                            <span>
                              <b>{s.skills}</b> skills
                            </span>
                            <span>
                              <b>{s.scripts}</b> scripts
                            </span>
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <>
                    <ul className="cx-grid cx-grid-skills" key="skills">
                      {c.skillList.slice(0, SKILL_PREVIEW).map((k, i) => (
                        <li key={k.name} style={{ "--i": i } as React.CSSProperties}>
                          <Link href={`/skills/${k.name}/`} className="cx-card cx-skill">
                            <span className="cx-card-top">
                              <span className="cx-card-sub">{k.sub}</span>
                              <ArrowUpRight />
                            </span>
                            <b>{k.name}</b>
                            <span className="cx-card-desc">{trim(k.description, 120)}</span>
                            <span className="cx-card-foot">
                              <span>{k.refs} refs</span>
                              <span className={k.scripts ? "has-scripts" : undefined}>{k.scripts} scripts</span>
                            </span>
                          </Link>
                        </li>
                      ))}
                    </ul>
                    {c.skillList.length > SKILL_PREVIEW && (
                      <Link href={`/categories/${c.slug}/`} className="cx-more">
                        See all {c.skills} {c.title} skills <ArrowRight />
                      </Link>
                    )}
                  </>
                )}
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
