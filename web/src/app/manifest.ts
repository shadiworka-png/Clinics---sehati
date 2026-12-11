import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "صحتي",
    short_name: "صحتي",
    description: "منصة صحتي الموحدة",
    lang: "ar",
    dir: "rtl",
    start_url: "/dashboard",
    display: "standalone",
    background_color: "#ffffff",
    theme_color: "#0b7f60",
  };
}
