import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors [&_svg]:size-3",
  {
    variants: {
      variant: {
        default: "border-transparent bg-primary text-primary-foreground",
        secondary: "border-transparent bg-secondary text-secondary-foreground",
        outline: "text-foreground bg-white",
        live: "border-forest-200 bg-forest-50 text-forest-700",
        demo: "border-amber-300 bg-amber-50 text-amber-800",
        info: "border-sky-100 bg-sky-50 text-sky-700",
        warning: "border-orange-200 bg-orange-50 text-orange-700",
        danger: "border-red-200 bg-red-50 text-red-700",
        teal: "border-teal-100 bg-teal-50 text-teal-700",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
