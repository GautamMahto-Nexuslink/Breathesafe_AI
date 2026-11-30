import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Logo } from "@/components/Logo";

export default function NotFound() {
  return (
    <div className="hero-gradient flex min-h-screen flex-col items-center justify-center gap-4 px-4 text-center">
      <Logo />
      <p className="text-6xl font-extrabold text-forest-800">404</p>
      <p className="text-muted-foreground">This page drifted away like smog on a windy day.</p>
      <Button asChild><Link to="/">Back home</Link></Button>
    </div>
  );
}
