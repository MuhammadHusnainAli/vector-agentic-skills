import Link from "next/link";
import { ArrowRight } from "@/components/icons";

export default function NotFound() {
  return (
    <section className="page-head lost">
      <div className="container">
        <h1>No page at this address (404).</h1>
        <p className="sub">The link may be old, or the skill may have been renamed. Search the catalogue or start from the full list.</p>
        <div className="btn-row">
          <Link href="/skills/" className="btn btn-primary">
            Browse skills <ArrowRight />
          </Link>
          <Link href="/" className="btn btn-secondary">
            Home
          </Link>
        </div>
      </div>
    </section>
  );
}
