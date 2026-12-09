// Finishes the build: index.html gets the landing page as HTML, app.html is the shell for every other
// address and says noindex. With BIO_SITE_URL set (for example https://battle.example), it also adds the
// canonical address and sitemap.xml.
import { readdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";

const root = fileURLToPath(new URL(".", import.meta.url));
const dist = (name) => fileURLToPath(new URL(`dist/${name}`, import.meta.url));
const site = siteAddress(process.env.BIO_SITE_URL);

function siteAddress(value) {
  if (!value) return null;
  const url = new URL(value);
  if (url.protocol !== "https:" || url.href !== `${url.origin}/`) {
    throw new Error("BIO_SITE_URL must be an https address with no path, query or user name");
  }
  return url.href;
}

function replaceOnce(text, part, replacement) {
  if (text.split(part).length !== 2) throw new Error(`the built page must contain ${part} exactly once`);
  return text.replace(part, () => replacement);
}

// Source maps would publish the website's source with its comments.
const maps = (await readdir(dist(""), { recursive: true })).filter((name) => name.endsWith(".map"));
if (maps.length) throw new Error(`the production build must not contain source maps: ${maps.join(", ")}`);

const vite = await createServer({ root, appType: "custom", logLevel: "error",
  server: { middlewareMode: true, hmr: false, watch: null } });
try {
  const { landing, landingTitle } = await vite.ssrLoadModule("/src/prerender.tsx");
  const shell = await readFile(dist("index.html"), "utf8");
  const description = /<meta\s+name="description"\s+content="([^"]+)"/.exec(shell)?.[1];
  if (!description) throw new Error("the built page has no description");
  const body = landing();
  if (!body.includes("<h1")) throw new Error("the landing page rendered without its heading");

  const data = { "@context": "https://schema.org", "@type": "WebSite", name: "Battle It Out",
    alternateName: landingTitle, description, ...(site && { url: site }) };
  const head = [
    // A data block, not a script that runs, so the content security policy allows it.
    `<script type="application/ld+json">${JSON.stringify(data).replaceAll("<", "\\u003c")}</script>`,
    ...(site ? [`<link rel="canonical" href="${site}" />`, `<meta property="og:url" content="${site}" />`] : []),
  ].join("\n    ");
  const page = replaceOnce(replaceOnce(shell, "</head>", `  ${head}\n  </head>`),
    '<div id="root"></div>', `<div id="root">${body}</div>`);

  await writeFile(dist("index.html"), page);
  await writeFile(dist("app.html"), replaceOnce(shell, "</head>", '  <meta name="robots" content="noindex" />\n  </head>'));
  if (site) {
    await writeFile(dist("sitemap.xml"), '<?xml version="1.0" encoding="UTF-8"?>\n'
      + `<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>${site}</loc></url></urlset>\n`);
    const robots = await readFile(dist("robots.txt"), "utf8");
    await writeFile(dist("robots.txt"), `${robots}Sitemap: ${site}sitemap.xml\n`);
  }
} finally {
  await vite.close();
}
