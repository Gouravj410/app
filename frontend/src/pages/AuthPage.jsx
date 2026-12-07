import { SignIn, SignUp } from "@clerk/react";
import { BellRing, MapPin, Phone, Users } from "lucide-react";
import { Brand } from "@/components/Brand";

const POINTS = [
  { icon: MapPin, text: "Your SOS carries your exact GPS position and accuracy." },
  { icon: Users, text: "Only opted-in, available responders within 1 km are alerted." },
  { icon: BellRing, text: "Responders get a real push alert and acknowledge in one tap." },
];

export default function AuthPage({ mode }) {
  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-[44%] flex-col justify-between border-r border-border/80 bg-gradient-to-b from-[#0E1834] to-[#0A1328] p-12 lg:flex">
        <Brand />
        <div className="space-y-8">
          <h1 className="text-4xl font-bold leading-[1.05] sm:text-5xl lg:text-6xl">
            Help is closer
            <br />
            than you think.
          </h1>
          <ul className="space-y-3">
            {POINTS.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-start gap-3 rounded-2xl border border-border/60 bg-card/50 p-4 text-base text-foreground/90">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-primary/15 text-primary">
                  <Icon className="h-5 w-5" />
                </span>
                <span className="pt-1">{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-sm text-muted-foreground">DURGA supports, but never replaces, official emergency services.</p>
      </aside>
      <main className="flex flex-1 flex-col items-center justify-center gap-6 px-4 py-10">
        <div className="space-y-2 text-center lg:hidden">
          <div className="flex justify-center"><Brand /></div>
          <p className="text-sm text-muted-foreground">Community emergency response, within 1 km.</p>
        </div>
        {mode === "up" ? (
          <SignUp routing="path" path="/sign-up" signInUrl="/sign-in" />
        ) : (
          <SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" withSignUp />
        )}
        <a
          href="tel:112"
          data-testid="auth-call-112-link"
          className="inline-flex items-center gap-2 rounded-full border border-border px-4 py-2 text-sm font-semibold text-muted-foreground hover:text-white"
        >
          <Phone className="h-4 w-4 text-primary" /> In danger right now? Call 112
        </a>
      </main>
    </div>
  );
}
