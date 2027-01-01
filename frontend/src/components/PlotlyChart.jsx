import { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";

export default function PlotlyChart({ spec, className = "" }) {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || !spec) return;

    const layout = {
      ...spec.layout,
      autosize: true,
    };

    const config = {
      responsive: true,
      displayModeBar: false,
    };

    Plotly.react(el, spec.data || [], layout, config);

    const observer = new ResizeObserver(() => {
      if (el) Plotly.Plots.resize(el);
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
    };
  }, [spec]);

  useEffect(() => {
    const el = ref.current;
    return () => {
      if (el) Plotly.purge(el);
    };
  }, []);

  if (!spec) {
    return (
      <div className={`chart-shell ${className}`} style={{ display: "grid", placeItems: "center", color: "var(--text-subtle)", fontSize: "0.84rem" }}>
        Generating chart with Python...
      </div>
    );
  }

  return <div ref={ref} className={`chart-shell ${className}`} />;
}
