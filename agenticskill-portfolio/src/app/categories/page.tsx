import type { Metadata } from "next";
import Link from "next/link";
import { CategoryExplorer, type ExplorerCategory } from "@/components/category-explorer";
import { getCategories } from "@/lib/skills";

export const metadata: Metadata = {
  title: "Categories",
  description: "Agent Skills grouped by category and sub-category: Programming / SQL, Productivity / Excel and more.",
  alternates: { canonical: "/categories/" },
};

const scriptsOf = (k: { files: { kind: string }[] }) => k.files.filter((f) => f.kind === "script").length;
const refsOf = (k: { files: { kind: string }[] }) => k.files.filter((f) => f.kind === "reference").length;

export default function CategoriesPage() {
  const categories = getCategories();
  const subs = categories.reduce((n, c) => n + c.subcategories.length, 0);
  const total = categories.reduce((n, c) => n + c.skills.length, 0);

  // Only what the cards show is sent to the browser.
  const data: ExplorerCategory[] = categories.map((c) => ({
    slug: c.slug,
    title: c.title,
    description: c.description,
    skills: c.skills.length,
    scripts: c.skills.reduce((n, k) => n + scriptsOf(k), 0),
    subs: c.subcategories.map((s) => ({
      slug: s.slug,
      title: s.title,
      description: s.description,
      skills: s.skills.length,
      scripts: s.skills.reduce((n, k) => n + scriptsOf(k), 0),
      top: [...s.skills].sort((a, b) => scriptsOf(b) - scriptsOf(a) || a.name.localeCompare(b.name)).slice(0, 3).map((k) => k.name),
    })),
    skillList: c.subcategories.flatMap((s) =>
      s.skills.map((k) => ({ name: k.name, description: k.description, sub: s.title, refs: refsOf(k), scripts: scriptsOf(k) })),
    ),
  }));

  return (
    <>
      <div className="page-head">
        <div className="container">
          <nav className="crumbs" aria-label="Breadcrumb">
            <Link href="/">Home</Link> / <span>Categories</span>
          </nav>
          <h1>Browse by category</h1>
          <p className="sub">
            {total} skills in {categories.length} categories and {subs} sub-categories. Open a category to see its
            sub-categories or its skills. New ones appear here automatically when a folder is added under skills/.
          </p>
        </div>
      </div>
      <div className="container section-tight">
        <CategoryExplorer categories={data} />
      </div>
    </>
  );
}
