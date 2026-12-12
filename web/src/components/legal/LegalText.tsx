import type { LegalDoc } from "@/lib/types";

/** Headings and paragraphs of a legal text (terms, privacy, record sharing). */
export function LegalText({ doc, headingLevel = 2 }: { doc: LegalDoc; headingLevel?: 2 | 3 }) {
  const H = headingLevel === 2 ? "h2" : "h3";
  return (
    <div className="space-y-4">
      {doc.sections.map((section) => (
        <section key={section.heading} className="space-y-1">
          <H className="text-lg font-bold">{section.heading}</H>
          {section.body.map((paragraph) => (
            <p key={paragraph} className="leading-relaxed">
              {paragraph}
            </p>
          ))}
        </section>
      ))}
    </div>
  );
}
