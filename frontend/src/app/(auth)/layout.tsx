import Link from "next/link";
import { Logo } from "@/components/logo";
import { PrototypeBar } from "@/components/prototype-notice";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
    <PrototypeBar />
    <div className="grid min-h-dvh lg:grid-cols-[1fr_1.1fr]">
      <div className="flex flex-col px-5 py-6 sm:px-10">
        <Link href="/" aria-label="Al Ramsa home"><Logo /></Link>
        <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center py-12">{children}</div>
      </div>
      <div className="relative hidden overflow-hidden bg-emerald-900 lg:block">
        <div className="pattern-arch absolute inset-0 opacity-40 invert" />
        <div className="relative flex h-full flex-col justify-end p-14 text-ivory-50">
          <p lang="ar" dir="rtl" className="text-end text-7xl leading-[1.6]">هلا والله</p>
          <p className="mt-2 text-end font-display text-2xl italic text-emerald-100">halā wallāh</p>
          <p className="mt-10 max-w-md text-lg leading-relaxed text-emerald-100/90">
            “Hi, so good to see you!” The warm Emirati welcome you&apos;ll be using by the end of your first lesson.
          </p>
        </div>
      </div>
    </div>
    </>
  );
}
