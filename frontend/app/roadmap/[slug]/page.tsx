import { notFound } from "next/navigation";

import { PlaceholderView } from "@/components/common/PlaceholderView";
import { ROADMAP_MODULES } from "@/lib/roadmap";

interface RoadmapPageProps {
  params: Promise<{ slug: string }>;
}

export default async function RoadmapPage({ params }: RoadmapPageProps) {
  const { slug } = await params;
  const moduleInfo = ROADMAP_MODULES[slug];

  if (!moduleInfo) {
    notFound();
  }

  return <PlaceholderView module={moduleInfo} />;
}
