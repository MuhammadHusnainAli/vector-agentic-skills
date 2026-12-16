import type { Metadata, Viewport } from "next";
import { Source_Code_Pro, Source_Sans_3 } from "next/font/google";
import Link from "next/link";
import { CommandPalette } from "@/components/command-palette";
import { Effects } from "@/components/effects";
import { Header } from "@/components/header";
import { ArrowRight, ArrowUpRight, Logo } from "@/components/icons";
import { PageFade } from "@/components/page-fade";
import { BUILT_BY, CONTACT_EMAIL, REPO_URL, SITE_NAME, buildDate, formatDate, siteUrl, siteVersion } from "@/lib/site";
import { getCategories, searchIndex, stats } from "@/lib/skills";
import "./globals.css";

const sans = Source_Sans_3({ variable: "--font-sans", subsets: ["latin"], display: "swap" });
const mono = Source_Code_Pro({ variable: "--font-code", subsets: ["latin"], display: "swap" });

const DESCRIPTION =
  "Production-grade Agent Skills for Claude Code, Codex, Cursor and every agent that reads SKILL.md. Each skill ships instructions, references and tested helper scripts. Search, read and install in one command.";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl()),
  title: {
    default: `${SITE_NAME} — Agent Skills for Claude Code & AI agents`,
    template: `%s — ${SITE_NAME}`,
  },
  description: DESCRIPTION,
  applicationName: SITE_NAME,
  keywords: ["agent skills", "claude code skills", "SKILL.md", "AI agents", "SQL skills", "Excel skills", "npx skills", "Vector AI Lab"],
  alternates: { canonical: "/" },
  openGraph: {
    type: "website",
    siteName: SITE_NAME,
    url: siteUrl(),
    title: `${SITE_NAME} — Agent Skills for AI agents`,
    description: DESCRIPTION,
  },
  twitter: { card: "summary_large_image", title: SITE_NAME, description: DESCRIPTION },
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#b3261e",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  const version = siteVersion();
  const built = buildDate();
  const categories = getCategories();
  const s = stats();

  return (
    // data-scroll-behavior: keep smooth in-page scrolling, but jump straight to the top on route changes.
    <html lang="en" data-scroll-behavior="smooth" className={`${sans.variable} ${mono.variable}`}>
      <body>
        <a href="#main" className="skip">
          Skip to content
        </a>
        <Header version={version} />
        <main id="main">
          <PageFade>{children}</PageFade>
        </main>
        <footer className="footer">
          <div className="container footer-grid">
            <div className="footer-brand">
              <Link href="/" className="brand">
                <Logo />
                <span>
                  <b>Vector</b> Agentic Skills
                </span>
              </Link>
              <p>
                {s.skills} open-source Agent Skills with {s.references} reference docs and {s.scripts} scripts tested in CI.
                For Claude Code and every agent that reads SKILL.md.
              </p>
              <div className="footer-cta">
                <b>Rolling skills out across your organisation?</b>
                <Link href="/enterprise/" className="btn btn-primary btn-sm">
                  Plan your rollout <ArrowRight />
                </Link>
              </div>
            </div>
            <nav aria-label="Catalogue" className="footer-cat">
              <h2 className="footer-h">Catalogue</h2>
              <ul>
                {categories.flatMap((c) =>
                  c.subcategories.map((sub) => (
                    <li key={`${c.slug}/${sub.slug}`}>
                      <Link href={`/categories/${c.slug}/${sub.slug}/`}>{sub.title}</Link>
                    </li>
                  )),
                )}
              </ul>
            </nav>
            <nav aria-label="Resources">
              <h2 className="footer-h">Use</h2>
              <ul>
                <li>
                  <Link href="/skills/">All skills</Link>
                </li>
                <li>
                  <Link href="/categories/">Categories</Link>
                </li>
                <li>
                  <Link href="/install/">Install guide</Link>
                </li>
                <li>
                  <a href="/catalog.json">catalog.json</a>
                </li>
                <li>
                  <a href="/dl/all-skills.tar.gz">Download all</a>
                </li>
              </ul>
            </nav>
            <nav aria-label="Company">
              <h2 className="footer-h">Work with us</h2>
              <ul>
                <li>
                  <Link href="/enterprise/">Enterprise</Link>
                </li>
                <li>
                  <Link href="/contact/">Contact</Link>
                </li>
                <li>
                  <a href={`${REPO_URL}/issues`} target="_blank" rel="noopener">
                    Request a skill
                  </a>
                </li>
                <li>
                  <a href={`${REPO_URL}/blob/main/README.md#contributing`} target="_blank" rel="noopener">
                    Submit a skill
                  </a>
                </li>
              </ul>
            </nav>
          </div>
          <div className="container footer-bottom">
            <span>
              © {built.getUTCFullYear()} Vector Agentic Skills · <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>
            </span>
            <span className="footer-meta">
              <a className="built-by" href={BUILT_BY.url} target="_blank" rel="noopener">
                Built by <b>{BUILT_BY.label}</b> <ArrowUpRight width={14} height={14} />
              </a>
              <a href={REPO_URL} target="_blank" rel="noopener">
                GitHub
              </a>
              <span className="mono">
                {version} · {formatDate(built)}
              </span>
              <a href="#main" className="to-top">
                Back to top <ArrowRight />
              </a>
            </span>
          </div>
        </footer>
        <CommandPalette index={searchIndex()} />
        <Effects />
      </body>
    </html>
  );
}
