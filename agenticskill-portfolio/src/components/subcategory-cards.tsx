import Link from "next/link";
import type { Subcategory } from "@/lib/skills";
import { ArrowRight } from "./icons";

/** Sub-categories as numbered clauses. `prefix` is the clause number of the parent, e.g. "2". */
export function SubcategoryCards({
  subcategories,
  categoryTitles,
  showSkills = true,
  prefix = "",
}: {
  subcategories: Subcategory[];
  categoryTitles: Record<string, string>;
  showSkills?: boolean;
  prefix?: string;
}) {
  return (
    <ol className="sub-list">
      {subcategories.map((sub, i) => {
        const scripts = sub.skills.reduce((n, k) => n + k.files.filter((f) => f.kind === "script").length, 0);
        const href = `/categories/${sub.category}/${sub.slug}/`;
        return (
          <li key={`${sub.category}/${sub.slug}`} className="sub-entry">
            <span className="item-no">{prefix ? `${prefix}.${i + 1}` : i + 1}</span>
            <div className="sub-body">
              <div className="sub-head">
                <h3>
                  <Link href={href}>{sub.title}</Link>
                </h3>
                <span className="sub-count">
                  {sub.skills.length} skills · {scripts} scripts · {categoryTitles[sub.category]}
                </span>
              </div>
              <p>{sub.description}</p>
              {showSkills && (
                <ul className="skill-chips">
                  {sub.skills.map((k) => (
                    <li key={k.name}>
                      <Link href={`/skills/${k.name}/`}>{k.name}</Link>
                    </li>
                  ))}
                </ul>
              )}
              <Link href={href} className="text-link">
                Open {sub.title} <ArrowRight />
              </Link>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
