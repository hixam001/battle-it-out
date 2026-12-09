export const landingTitle = "Battle It Out · INNOFEST Python bot competition";

// Search engines may index the public page only. Every other address, unknown ones included, says noindex.
export function describePage(title: string, indexable: boolean) {
  document.title = indexable ? title : `${title} · Battle It Out`;
  const robots = document.querySelector('meta[name="robots"]');
  if (indexable) {
    robots?.remove();
  } else if (!robots) {
    const meta = document.createElement("meta");
    meta.name = "robots";
    meta.content = "noindex";
    document.head.append(meta);
  }
}
