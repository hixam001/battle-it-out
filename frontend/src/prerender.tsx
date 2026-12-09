// Used by prerender.mjs at build time only.
import { renderToStaticMarkup } from "react-dom/server";
import { Landing, SkipToContent } from "./landing";

export { landingTitle } from "./page-head";
export const landing = () => renderToStaticMarkup(<><SkipToContent /><Landing sourceUrl={null} /></>);
