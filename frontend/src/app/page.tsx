import Link from "next/link";

export default function HomePage() {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">SiteLens — Website Intelligence Agent</h1>
      <p className="text-slate-400 text-sm">
        Project skeleton is ready. Choose a view below once features are implemented:
      </p>
      <div className="flex gap-3 text-sm">
        <Link href="/chat" className="px-4 py-2 rounded bg-slate-800 hover:bg-slate-700">
          Chat
        </Link>
        <Link href="/compare" className="px-4 py-2 rounded bg-slate-800 hover:bg-slate-700">
          Compare
        </Link>
        <Link href="/graph" className="px-4 py-2 rounded bg-slate-800 hover:bg-slate-700">
          Graph
        </Link>
      </div>
    </div>
  );
}
