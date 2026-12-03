/**
 * Shown while the app is a prototype. Turn off at build time with
 * AEAI_PROTOTYPE_NOTICE=false (Vercel → Environment Variables, then redeploy).
 */
export const SHOW_PROTOTYPE_NOTICE = process.env.AEAI_PROTOTYPE_NOTICE !== "false";

export function PrototypeBar() {
  if (!SHOW_PROTOTYPE_NOTICE) return null;
  return (
    <div className="bg-ink-950 px-4 py-2 text-center text-xs text-ivory-200">
      Prototype · lesson content is awaiting native-speaker review
    </div>
  );
}

export function PrototypeNote({ className }: { className?: string }) {
  if (!SHOW_PROTOTYPE_NOTICE) return null;
  return <p className={className}>Prototype. Lesson content is awaiting native-speaker review.</p>;
}
