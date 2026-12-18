import { renderToStaticMarkup } from "react-dom/server";
import { SiteRenderer } from "./SiteRenderer";
import { type DocAssets, mapImages, wrapDocument } from "./shell";
import type { RenderOptions, Spec } from "./types";

export { collectImageUrls, mapImages, wrapDocument, type DocAssets } from "./shell";

/**
 * A complete, standalone HTML document for a SiteSpec (Node: export, Lighthouse demo, tests).
 * CSS and the runtime are inlined so the file works offline.
 */
export function renderDocument(spec: Spec, opts: RenderOptions, assets: DocAssets): string {
  const body = renderToStaticMarkup(<SiteRenderer spec={mapImages(spec, assets.imageMap)} opts={opts} />);
  return wrapDocument(spec, opts, body, assets);
}
