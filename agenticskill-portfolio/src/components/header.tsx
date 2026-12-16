"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowRight, Logo, Search } from "./icons";
import { openPalette } from "./search";

const NAV = [
  { href: "/skills/", label: "Skills" },
  { href: "/categories/", label: "Categories" },
  { href: "/install/", label: "Install" },
  { href: "/enterprise/", label: "Enterprise" },
  { href: "/contact/", label: "Contact" },
];

type Box = { x: number; w: number } | null;

export function Header({ version }: { version: string }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  // The white "you are here" pill. It slides to a link as soon as it is clicked,
  // so the header shows where you are going before the page arrives.
  const [target, setTarget] = useState<string | null>(null);
  const [pill, setPill] = useState<Box>(null);
  const [hover, setHover] = useState<Box>(null);
  const [ready, setReady] = useState(false);
  const navRef = useRef<HTMLElement>(null);

  const current = NAV.find((n) => pathname.startsWith(n.href))?.href ?? null;
  const shown = target ?? current;

  const boxOf = useCallback((href: string | null): Box => {
    if (!href || !navRef.current) return null;
    const a = navRef.current.querySelector<HTMLAnchorElement>(`a[data-href="${href}"]`);
    return a ? { x: a.offsetLeft, w: a.offsetWidth } : null;
  }, []);

  useLayoutEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setPill(boxOf(shown));
  }, [shown, boxOf]);

  // Enable the slide only after the first placement, so the pill never flies in on load.
  useEffect(() => {
    const id = requestAnimationFrame(() => setReady(true));
    const onResize = () => setPill(boxOf(shown));
    window.addEventListener("resize", onResize);
    document.fonts?.ready.then(onResize);
    return () => {
      cancelAnimationFrame(id);
      window.removeEventListener("resize", onResize);
    };
  }, [boxOf, shown]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 4);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Navigation finished: drop the optimistic target and close the mobile menu.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setTarget(null);
    setOpen(false);
  }, [pathname]);

  const track = (e: React.SyntheticEvent<HTMLAnchorElement>) =>
    setHover({ x: e.currentTarget.offsetLeft, w: e.currentTarget.offsetWidth });

  return (
    <header className="site-top" data-scrolled={scrolled || undefined} data-open={open || undefined}>
      <div className="container nav-row">
        <Link href="/" className="brand" aria-label="Vector Agentic Skills home">
          <Logo />
          <span>
            <b>Vector</b> Agentic Skills
          </span>
        </Link>
        <nav
          className="nav-links"
          aria-label="Main"
          ref={navRef}
          onMouseLeave={() => setHover(null)}
          data-ready={ready || undefined}
        >
          <span
            className="nav-hover"
            aria-hidden="true"
            style={hover ? { transform: `translateX(${hover.x}px)`, width: hover.w, opacity: 1 } : { opacity: 0 }}
          />
          <span
            className="nav-pill"
            aria-hidden="true"
            style={pill ? { transform: `translateX(${pill.x}px)`, width: pill.w, opacity: 1 } : { opacity: 0 }}
          />
          {NAV.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              data-href={n.href}
              data-on={shown === n.href || undefined}
              aria-current={current === n.href ? "page" : undefined}
              onMouseEnter={track}
              onFocus={track}
              onBlur={() => setHover(null)}
              onClick={(e) => {
                if (!(e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0)) setTarget(n.href);
              }}
            >
              {n.label}
            </Link>
          ))}
          {/* An ink copy of the labels clipped to the pill: every frame reads ink on white and white on red. */}
          <span
            className="nav-ink"
            aria-hidden="true"
            style={{
              clipPath: pill ? `inset(0 calc(100% - ${pill.x + pill.w}px) 0 ${pill.x}px round 6px)` : "inset(0 100% 0 0)",
            }}
          >
            {NAV.map((n) => (
              <span key={n.href}>{n.label}</span>
            ))}
          </span>
        </nav>
        <div className="nav-actions">
          <button type="button" className="nav-search" onClick={() => openPalette()} aria-label="Search skills">
            <Search />
            <span className="nav-search-label">Search skills</span>
            <kbd>⌘K</kbd>
          </button>
          <span className="nav-version">{version}</span>
          <button
            type="button"
            className="icon-btn nav-menu"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            aria-controls="mobile-nav"
            onClick={() => setOpen((o) => !o)}
          >
            <span className="burger" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
          </button>
        </div>
      </div>
      <nav className="nav-panel" id="mobile-nav" aria-label="Mobile" hidden={!open}>
        {NAV.map((n, i) => (
          <Link
            key={n.href}
            href={n.href}
            aria-current={current === n.href ? "page" : undefined}
            style={{ "--i": i } as React.CSSProperties}
          >
            {n.label}
            <ArrowRight />
          </Link>
        ))}
      </nav>
    </header>
  );
}
