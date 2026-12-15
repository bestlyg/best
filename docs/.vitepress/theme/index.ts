import DefaultTheme from "vitepress/theme";
import Playground from "./Playground.vue";
import "./style.css";
export default {
  ...DefaultTheme,
  enhanceApp({ app, router }) {
    app.component("Playground", Playground);
    // History navigation scrolls to a hash without giving its link keyboard focus.
    if (typeof document !== "undefined") {
      router.onAfterRouteChange = () => {
        if (!location.hash) return;
        const field = document.getElementById(location.hash.slice(1));
        if (field?.matches(".toml-detail .api-member"))
          field.focus({ preventScroll: true });
      };
    }
  },
};
