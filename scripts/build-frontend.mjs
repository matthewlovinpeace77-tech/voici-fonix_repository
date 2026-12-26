import { writeFile } from "node:fs/promises";

const apiUrl = process.env.AUDIO_API_URL;
if (!apiUrl) {
  throw new Error("Set AUDIO_API_URL to the deployed audio API URL.");
}

let parsedUrl;
try {
  parsedUrl = new URL(apiUrl);
} catch {
  throw new Error("AUDIO_API_URL must be a valid HTTP or HTTPS URL.");
}
if (!["http:", "https:"].includes(parsedUrl.protocol)) {
  throw new Error("AUDIO_API_URL must use HTTP or HTTPS.");
}

const normalizedUrl = apiUrl.replace(/\/+$/, "");
await writeFile(
  new URL("../frontend/config.js", import.meta.url),
  `window.VOICIFONIX_API_BASE = ${JSON.stringify(normalizedUrl)};\n`,
);
