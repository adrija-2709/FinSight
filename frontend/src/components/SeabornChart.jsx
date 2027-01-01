import { useState } from "react";

export default function SeabornChart({ src, alt }) {
  const [loadedSrc, setLoadedSrc] = useState("");
  const loading = loadedSrc !== src;

  return (
    <div className="seaborn-frame">
      <img
        key={src}
        src={src}
        alt={alt}
        className="seaborn-img"
        style={{ opacity: loading ? 0.35 : 1 }}
        onLoad={() => setLoadedSrc(src)}
      />
    </div>
  );
}
