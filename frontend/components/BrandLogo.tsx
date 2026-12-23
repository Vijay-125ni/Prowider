import React from "react";
import Link from "next/link";

export function BrandLogo({
  href = "/",
  inverted = false,
  size = "md",
}: {
  href?: string;
  inverted?: boolean;
  size?: "sm" | "md" | "lg";
}) {
  const imgSize =
    size === "lg" ? "h-10 w-10" : size === "sm" ? "h-7 w-7" : "h-9 w-9";
  const text =
    size === "lg" ? "text-2xl" : size === "sm" ? "text-base" : "text-xl";

  const content = (
    <span className="inline-flex items-center gap-2.5 select-none">
      <img
        src="/logo.jpg"
        alt="Prowider logo"
        className={`${imgSize} rounded-lg bg-white object-contain p-0.5 shadow-sm ring-1 ring-slate-200/80`}
      />
      <span
        className={`${text} font-extrabold tracking-tight ${
          inverted ? "text-white" : "text-navy"
        }`}
      >
        Prowider
      </span>
    </span>
  );

  if (!href) return content;
  return (
    <Link href={href} className="inline-flex items-center">
      {content}
    </Link>
  );
}
