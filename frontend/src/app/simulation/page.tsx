import type { Metadata } from "next";

import { DataFlowSimulation } from "@/components/simulation/data-flow-simulation";

export const metadata: Metadata = {
  title: "Simulation — Neural Operational Analytics",
  description:
    "Simulasi interaktif aliran data end-to-end dari pertanyaan pengguna hingga jawaban berbukti berbasis LangGraph, DuckDB, dan Qdrant.",
};

export default function SimulationPage() {
  return <DataFlowSimulation />;
}
