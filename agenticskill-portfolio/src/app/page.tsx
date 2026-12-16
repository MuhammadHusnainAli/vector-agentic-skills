import Link from "next/link";
import { HeroSearch } from "@/components/home-widgets";
import { ArrowRight, CodeIcon, FileIcon, Folder } from "@/components/icons";
import { InstallTabs } from "@/components/install-tabs";
import { AGENTS, formatDate } from "@/lib/site";
import { getCategories, getSkill, getSkills, searchIndex, stats } from "@/lib/skills";

const FEATURED = "rust-unsafe-block-auditor";
/** How many files of each kind the anatomy tree shows before "and N more". */
const TREE_LIMIT = 3;

const STAGES = [
  ["Adopt", "Public catalogue", "Install any skill today, free and open source. Pin a version per repository."],
  ["Extend", "Custom skill authoring", "Skills written for your stack, standards and internal tools, with tested scripts."],
  ["Host", "Private skill registry", "Internal skills beside the public ones, installed with the same commands."],
  ["Govern", "Governance & audit", "Review before rollout, version pinning, an audit trail and a script inventory."],
  ["Scale", "Team rollout & support", "Install bundles per team, single sign-on, a support agreement and onboarding."],
] as const;

function trim(s: string, n: number) {
  return s.length > n ? `${s.slice(0, n).replace(/[\s,;:]+\S*$/, "")}…` : s;
}

function firstSentence(s: string) {
  return `${s.split(/[:.]/)[0]}.`;
}

export default function Home() {
  const s = stats();
  const categories = getCategories();
  const skills = getSkills();
  const subs = categories.flatMap((c) => c.subcategories);
  const featured = getSkill(FEATURED) ?? skills[0];
  const refs = featured.files.filter((f) => f.kind === "reference");
  const scripts = featured.files.filter((f) => f.kind === "script");
  // First prose paragraph of SKILL.md (paragraphs can wrap over several lines).
  const intro =
    featured.body
      .split(/\n\s*\n/)
      .map((p) => p.trim())
      .find((p) => p && !/^(#|-|\*|```|\||>|\d+\.)/.test(p))
      ?.replace(/\s*\n\s*/g, " ")
      .replace(/[`*]/g, "")
      .split(/(?<=\.)\s+/)
      .slice(0, 2)
      .join(" ") ?? "";

  // The most recent change in each sub-category.
  const changes = subs
    .map((sub) => [...sub.skills].sort((a, b) => b.updated.localeCompare(a.updated) || a.name.localeCompare(b.name))[0])
    .sort((a, b) => b.updated.localeCompare(a.updated))
    .slice(0, 6);
  const subTitle = Object.fromEntries(subs.map((x) => [`${x.category}/${x.slug}`, x.title]));

  return (
    <div className="home">
      {/* Hero: one line, one action */}
      <section className="band band-hero">
        <div className="container hero">
          <h1>
            Agent Skills,<br /> ready for production.
          </h1>
          <p className="lead">
            {s.skills} tested skills for {AGENTS.slice(0, 3).join(", ")} and more. One command to install.
          </p>
          <HeroSearch index={searchIndex()} />
          <dl className="hero-stats">
            <div>
              <dd>{s.skills}</dd>
              <dt>skills</dt>
            </div>
            <div>
              <dd>{s.scripts}</dd>
              <dt>tested scripts</dt>
            </div>
            <div>
              <dd>{s.categories}</dd>
              <dt>domains</dt>
            </div>
          </dl>
        </div>
      </section>

      {/* Domains */}
      <section id="catalogue" className="band" data-reveal>
        <div className="container">
          <div className="band-head">
            <h2>Find the skill for the job.</h2>
            <p>
              {s.skills} skills in {s.subcategories} sub-categories across {s.categories} domains.
            </p>
          </div>
          <ul className="domains">
            {categories.map((c) => (
              <li key={c.slug} className="domain" data-domain={c.slug}>
                <Link href={`/categories/#${c.slug}`} className="domain-top">
                  <span className="domain-count">{c.skills.length}</span>
                  <span className="domain-unit">skills</span>
                  <b>{c.title}</b>
                  <span className="domain-desc">{firstSentence(c.description)}</span>
                </Link>
                <ul className="domain-subs">
                  {c.subcategories.map((sub) => (
                    <li key={sub.slug}>
                      <Link href={`/categories/${c.slug}/${sub.slug}/`}>
                        {sub.title}
                        <small>{sub.skills.length}</small>
                      </Link>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
          <Link href="/skills/" className="text-link">
            Search and filter all {s.skills} skills <ArrowRight />
          </Link>
        </div>
      </section>

      {/* Anatomy */}
      <section id="anatomy" className="band band-tint" data-reveal>
        <div className="container">
          <div className="band-head">
            <h2>Read it before you install it.</h2>
            <p>
              Every file is public. This is{" "}
              <Link href={`/skills/${featured.name}/`} className="code-link">
                {featured.name}
              </Link>
              , exactly as your agent reads it.
            </p>
          </div>
          <div className="anatomy">
            <div className="anatomy-tree" aria-label={`Files in ${featured.name}`}>
              <p className="anatomy-root">{featured.name}/</p>
              <ul>
                <li className="is-main">
                  <FileIcon />
                  <Link href={`/skills/${featured.name}/`}>SKILL.md</Link>
                  <small>{featured.lines}</small>
                </li>
                {(
                  [
                    ["references/", refs, FileIcon],
                    ["scripts/", scripts, CodeIcon],
                  ] as const
                ).map(([dir, files, Icon]) => (
                  <li key={dir} className="is-group">
                    <span className="is-dir">
                      <Folder />
                      {dir}
                    </span>
                    <ul>
                      {files.slice(0, TREE_LIMIT).map((f) => (
                        <li key={f.file} className="is-sub">
                          <Icon />
                          <Link href={`/skills/${featured.name}/${f.slug}/`}>{f.file.split("/").pop()}</Link>
                          <small>{f.lines}</small>
                        </li>
                      ))}
                      {files.length > TREE_LIMIT && (
                        <li className="is-sub is-more">
                          <Link href={`/skills/${featured.name}/`}>and {files.length - TREE_LIMIT} more</Link>
                        </li>
                      )}
                    </ul>
                  </li>
                ))}
              </ul>
            </div>
            <div className="anatomy-doc">
              <p className="anatomy-bar">
                <span>SKILL.md</span>
                <span>v{featured.version}</span>
              </p>
              <pre className="anatomy-front">
                <code>
                  <i>name:</i> {featured.name}
                  {"\n"}
                  <i>description:</i> {trim(featured.description, 150)}
                </code>
              </pre>
              {intro && <p className="anatomy-intro">{intro}</p>}
              <dl className="anatomy-facts">
                <div>
                  <dt>Loads when</dt>
                  <dd>A request matches its description</dd>
                </div>
                <div>
                  <dt>Reads</dt>
                  <dd>{refs.length} references, only when needed</dd>
                </div>
                <div>
                  <dt>Runs</dt>
                  <dd>{scripts.length} scripts, smoke-tested in CI</dd>
                </div>
              </dl>
            </div>
          </div>
        </div>
      </section>

      {/* Install */}
      <section id="install" className="band band-ink" data-reveal>
        <div className="container install-band">
          <div className="band-head">
            <h2>One command. Any agent.</h2>
            <p>
              Three ways in, one result: a folder with a SKILL.md your agent loads on its own. The{" "}
              <Link href="/install/">install guide</Link> covers every option.
            </p>
          </div>
          <InstallTabs skill="sql-query-writer" subcategory="sql" />
        </div>
      </section>

      {/* Enterprise */}
      <section id="enterprise" className="band" data-reveal>
        <div className="container">
          <div className="band-head">
            <h2>Built for teams that need control.</h2>
            <p>Your teams read the same catalogue. Enterprise adds what an organisation needs; take only the stages you need.</p>
          </div>
          <ol className="stages">
            {STAGES.map(([stage, offer, text], i) => (
              <li key={stage} style={{ "--step": i } as React.CSSProperties}>
                <span className="stage-dot" aria-hidden="true">
                  {i + 1}
                </span>
                <b>{stage}</b>
                <span className="stage-offer">{offer}</span>
                <p>{text}</p>
              </li>
            ))}
          </ol>
          <div className="cta-row">
            <Link href="/enterprise/" className="btn btn-primary">
              Plan your rollout <ArrowRight />
            </Link>
            <span>We reply within two working days with a scoped plan.</span>
          </div>
        </div>
      </section>

      {/* Recent changes */}
      <section id="changes" className="band band-tight" data-reveal>
        <div className="container">
          <div className="band-head">
            <h2>What changed recently.</h2>
            <p>The latest change in each sub-category.</p>
          </div>
          <ul className="changes">
            {changes.map((k) => (
              <li key={k.name} data-domain={k.category}>
                <Link href={`/skills/${k.name}/`}>
                  <span className="change-sub">{subTitle[`${k.category}/${k.subcategory}`]}</span>
                  <b>{k.name}</b>
                  <time dateTime={k.updated}>{formatDate(k.updated)}</time>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Closing */}
      <section className="band band-closing">
        <div className="container closing" data-reveal>
          <h2>Start with one skill.</h2>
          <p>Install it in a minute, read every file, and roll it out when your team is ready.</p>
          <div className="closing-actions">
            <Link href="/skills/" className="btn btn-light">
              Browse {s.skills} skills <ArrowRight />
            </Link>
            <Link href="/contact/" className="btn btn-outline-light">
              Talk to us
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
