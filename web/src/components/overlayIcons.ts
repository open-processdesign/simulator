import { Droplets, Gauge, Thermometer, Waves, type LucideIcon } from "lucide-react";
import type { Overlay } from "@/state/workspace";

export const OVERLAY_ICON: Record<Overlay, LucideIcon> = {
  temperature: Thermometer, pressure: Gauge, molar_flow: Waves, vapor_fraction: Droplets,
};
