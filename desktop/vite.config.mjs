import { fileURLToPath } from "node:url";
import baseConfig from "../fe-teramina-main/vite.config.js";

export default (environment) => {
  const config = baseConfig(environment);
  return {
    ...config,
    envDir: false,
    // Desktop assets are served locally; no service worker or cloud sign-in.
    plugins: config.plugins.slice(0, 1),
    resolve: {
      ...config.resolve,
      alias: {
        "hooks/useFirebase": fileURLToPath(new URL("./useLocalOwner.ts", import.meta.url)),
        ...config.resolve.alias,
      },
    },
    build: { ...config.build, outDir: "../desktop/dist/web", emptyOutDir: true },
  };
};
