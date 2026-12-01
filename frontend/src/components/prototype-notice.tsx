/**
 * Shown until Al Ramsa Institute approves this app. Turn off at build time with
 * AEAI_PROTOTYPE_NOTICE=false (Vercel → Environment Variables, then redeploy).
 */
export const SHOW_PROTOTYPE_NOTICE = process.env.AEAI_PROTOTYPE_NOTICE !== "false";

export function PrototypeBar() {
  if (!SHOW_PROTOTYPE_NOTICE) return null;
  return (
    <div className="bg-ink-950 px-4 py-2 text-center text-xs text-ivory-200">
      Prototype concept prepared for Al Ramsa Institute · not an official Al Ramsa product
    </div>
  );
}

export function PrototypeNote({ className }: { className?: string }) {
  if (!SHOW_PROTOTYPE_NOTICE) return null;
  return <p className={className}>Prototype concept for Al Ramsa Institute. Not an official product.</p>;
}
