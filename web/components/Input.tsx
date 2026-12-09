"use client";

import { forwardRef, InputHTMLAttributes } from "react";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className = "", ...props }, ref) {
    return (
      <input
        ref={ref}
        className={`w-full px-4 py-3 rounded-xl border border-line bg-bg text-ink placeholder:text-muted outline-none focus:border-primary ${className}`}
        {...props}
      />
    );
  }
);