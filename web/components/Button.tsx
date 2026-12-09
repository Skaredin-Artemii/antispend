"use client";

import { forwardRef, ButtonHTMLAttributes } from "react";

type Variant = "primary" | "accent" | "ghost" | "danger";
type Size = "md" | "lg";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  size?: Size;
  fullWidth?: boolean;
};

const variantStyles: Record<Variant, string> = {
  primary: "bg-primary text-primary-ink hover:opacity-90",
  accent: "bg-accent text-accent-ink hover:opacity-90",
  ghost: "bg-transparent text-ink border border-line hover:bg-line/30",
  danger: "bg-danger text-white hover:opacity-90",
};

const sizeStyles: Record<Size, string> = {
  md: "px-4 py-2.5 text-sm rounded-xl",
  lg: "px-4 py-3 text-base rounded-xl",
};

export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { variant = "primary", size = "md", fullWidth, className = "", ...props },
  ref
) {
  return (
    <button
      ref={ref}
      className={[
        "font-medium transition disabled:opacity-50 disabled:cursor-not-allowed",
        variantStyles[variant],
        sizeStyles[size],
        fullWidth ? "w-full" : "",
        className,
      ].join(" ")}
      {...props}
    />
  );
});