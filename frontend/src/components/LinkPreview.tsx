import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { placePreview } from "../placePreview";
import { parseHash } from "../useRoute";
import { PreviewContent } from "./PreviewContent";
import "./link-preview.css";

/** Long enough that moving the mouse across the page opens nothing. */
const OPEN_DELAY_MS = 250;
/** Long enough to move the mouse from the link into the preview. */
const CLOSE_DELAY_MS = 200;

/** Every link to another page of the site, apart from pictures, which are previews themselves. */
const PREVIEWED_LINKS = 'a[href^="#/"]:not([aria-current], .picture-link)';

function previewedLink(target: Element): HTMLAnchorElement | null {
  const link = target.closest<HTMLAnchorElement>(PREVIEWED_LINKS);
  if (!link || link.hash === window.location.hash) return null;
  const { page } = parseHash(link.hash);
  return page === "landing" || page === "unknown" ? null : link;
}

/** Follows the mouse and the Tab key, and says which link to preview. Fingers have no way to hover, so a tap just opens the page. */
function useHoveredLink(): HTMLAnchorElement | null {
  const [shown, setShown] = useState<HTMLAnchorElement | null>(null);

  useEffect(() => {
    let current: HTMLAnchorElement | null = null;
    let next: HTMLAnchorElement | null = null;
    let timer = 0;
    const show = (link: HTMLAnchorElement | null) => {
      window.clearTimeout(timer);
      current = next = link;
      setShown(link);
    };
    const showSoon = (link: HTMLAnchorElement | null) => {
      if (link === next) return;
      next = link;
      window.clearTimeout(timer);
      if (link !== current) timer = window.setTimeout(() => show(link), link ? OPEN_DELAY_MS : CLOSE_DELAY_MS);
    };

    const followMouse = (event: PointerEvent) => {
      if (event.pointerType === "touch" || !(event.target instanceof Element)) return;
      showSoon(event.target.closest(".link-preview") ? current : previewedLink(event.target));
    };
    const followFocus = (event: FocusEvent) => {
      if (event.target instanceof Element && event.target.matches(":focus-visible")) {
        showSoon(previewedLink(event.target));
      }
    };
    const leavePage = () => showSoon(null);
    const close = () => show(null);
    // One that is still waiting may open, because the Tab key scrolls the page to the link it reaches.
    const closeIfOpen = () => {
      if (current) close();
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    };

    document.addEventListener("pointerover", followMouse);
    document.documentElement.addEventListener("pointerleave", leavePage);
    document.addEventListener("focusin", followFocus);
    document.addEventListener("scroll", closeIfOpen, true);
    document.addEventListener("keydown", closeOnEscape);
    window.addEventListener("resize", close);
    window.addEventListener("hashchange", close);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("pointerover", followMouse);
      document.documentElement.removeEventListener("pointerleave", leavePage);
      document.removeEventListener("focusin", followFocus);
      document.removeEventListener("scroll", closeIfOpen, true);
      document.removeEventListener("keydown", closeOnEscape);
      window.removeEventListener("resize", close);
      window.removeEventListener("hashchange", close);
    };
  }, []);

  return shown;
}

/** It says nothing that the page itself does not, so screen readers skip it. */
function PreviewWindow({ link }: { link: HTMLAnchorElement }) {
  const frame = useRef<HTMLAnchorElement>(null);

  useLayoutEffect(() => {
    const preview = frame.current;
    if (!preview) return;
    const place = () => {
      const { clientWidth, clientHeight } = document.documentElement;
      const screen = { width: clientWidth, height: clientHeight };
      const isInHeader = link.closest(".site-header") !== null;
      const position = placePreview(link.getBoundingClientRect(), preview.getBoundingClientRect(), screen, isInHeader);
      preview.style.visibility = position ? "visible" : "hidden";
      preview.style.left = `${position?.left ?? 0}px`;
      preview.style.top = `${position?.top ?? 0}px`;
    };
    // Puts it in front of an open window, such as the list of players. Older browsers show it without this.
    preview.showPopover?.();
    place();
    // It grows when its numbers arrive.
    const observer = new ResizeObserver(place);
    observer.observe(preview);
    return () => observer.disconnect();
  }, [link]);

  return (
    <a ref={frame} className="link-preview" href={link.hash} popover="manual" tabIndex={-1} aria-hidden="true">
      <PreviewContent route={parseHash(link.hash)} />
    </a>
  );
}

/** A small window with the main points of a page, shown while the mouse rests on a link to it. */
export function LinkPreview() {
  const link = useHoveredLink();
  return link && <PreviewWindow key={link.hash} link={link} />;
}
