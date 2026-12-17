import { defineConfig, loadEnv, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// Content Security Policy of the built site. Development is left alone: Vite's dev server needs inline
// scripts. A <meta> policy cannot set frame-ancestors; the web server must send that header (see
// docs/security/MANUAL_ACTIONS.md).
const policy = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self'",
  "font-src 'self'",
  "img-src 'self' data:",
  "connect-src 'self'",
  "worker-src 'self'",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'self'",
].join("; ");

const contentSecurityPolicy: Plugin = {
  name: "content-security-policy",
  apply: "build",
  transformIndexHtml: () => [
    { tag: "meta", attrs: { "http-equiv": "Content-Security-Policy", content: policy }, injectTo: "head-prepend" },
  ],
};

// BIO_WEB_API_URL lets parallel isolated stacks (.harness/tools/stack.sh) use their own API port.
export default defineConfig(({ mode }) => ({
  plugins: [react(), contentSecurityPolicy],
  server: { proxy: { "/api": loadEnv(mode, ".", "BIO_WEB_API_URL").BIO_WEB_API_URL || "http://127.0.0.1:8000" } },
}));
