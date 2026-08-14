import Link from "next/link";

const LINKS = [
  ["Portfolio", "/"],
  ["Strategies", "/strategies"],
  ["Research", "/research"],
  ["Experiments", "/experiments"],
  ["Decision log", "/decisions"],
];

export function Nav() {
  return (
    <nav className="border-b border-zinc-800 px-6 py-3 flex gap-6 text-sm">
      {LINKS.map(([label, href]) => (
        <Link key={href} href={href} className="text-zinc-300 hover:text-white">
          {label}
        </Link>
      ))}
    </nav>
  );
}
