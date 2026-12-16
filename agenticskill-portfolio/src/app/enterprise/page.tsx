import type { Metadata } from "next";
import Link from "next/link";
import { RolloutPlanner, type PlannerLine } from "@/components/rollout-planner";
import { getCategories, stats } from "@/lib/skills";

export const metadata: Metadata = {
  title: "Enterprise",
  description:
    "Roll Agent Skills out across your organisation: custom skill authoring, a private skill registry, governance and audit, and team rollout and support.",
  alternates: { canonical: "/enterprise/" },
};

export default function EnterprisePage() {
  const s = stats();
  const lines: PlannerLine[] = getCategories().flatMap((c) =>
    c.subcategories.map((sub) => ({
      key: `${c.slug}/${sub.slug}`,
      title: sub.title,
      count: sub.skills.length,
    })),
  );

  return (
    <>
      <div className="page-head">
        <div className="container">
          <nav className="crumbs" aria-label="Breadcrumb">
            <Link href="/">Home</Link> / <span>Enterprise</span>
          </nav>
          <h1>Plan your rollout.</h1>
          <p className="sub">
            Your engineers can install any of the {s.skills} public skills today. Tick what your organisation needs on top of
            that, and we&apos;ll reply with a plan scoped to it. There&apos;s no pricing table, because every rollout starts
            from a different stack.
          </p>
        </div>
      </div>
      <div className="container section-tight">
        <RolloutPlanner lines={lines} />
      </div>
    </>
  );
}
