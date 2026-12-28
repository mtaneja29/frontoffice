/** Covers a picture, so that a click anywhere on it opens the real thing. The link in the text does the same for keyboards. */
export function PictureLink({ href }: { href: string }) {
  return <a className="picture-link" href={href} tabIndex={-1} aria-hidden="true" />;
}
