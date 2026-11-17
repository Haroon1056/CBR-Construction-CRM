
import {
  useMemo,
  useState,
  type ChangeEvent,
  type MouseEvent,
} from "react";

type Point = {
  x: number;
  y: number;
};

type Mode = "outline" | "scale";

function distance(a: Point, b: Point) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function polygonArea(points: Point[]) {
  if (points.length < 3) return 0;

  return (
    Math.abs(
      points.reduce((sum, point, index) => {
        const next = points[(index + 1) % points.length];

        return (
          sum +
          point.x * next.y -
          next.x * point.y
        );
      }, 0)
    ) / 2
  );
}

function formatNumber(value: number) {
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 2,
  }).format(value);
}

export default function RoofImageTracer() {
  const [imageUrl, setImageUrl] = useState("");
  const [imageSize, setImageSize] = useState({
    width: 1000,
    height: 1000,
  });

  const [mode, setMode] = useState<Mode>("outline");
  const [outline, setOutline] = useState<Point[]>([]);
  const [scalePoints, setScalePoints] = useState<Point[]>([]);
  const [referenceFt, setReferenceFt] = useState("");
  const [overheadConfirmed, setOverheadConfirmed] =
    useState(false);
  const [error, setError] = useState("");

  function uploadImage(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];

    if (!file) return;

    if (
      !["image/jpeg", "image/png", "image/webp"].includes(
        file.type
      ) ||
      file.size > 10 * 1024 * 1024 ||
      file.size === 0
    ) {
      setError(
        "Choose a JPG, PNG or WebP image up to 10 MB."
      );
      e.target.value = "";
      return;
    }

    setError("");

    const reader = new FileReader();

    reader.onload = () => {
      const result = reader.result;

      if (typeof result !== "string") return;

      const img = new Image();

      img.onload = () => {
        setImageSize({
          width: img.naturalWidth,
          height: img.naturalHeight,
        });

        setImageUrl(result);
        setOutline([]);
        setScalePoints([]);
        setReferenceFt("");
        setOverheadConfirmed(false);
      };

      img.onerror = () =>
        setError("Unable to decode the image.");

      img.src = result;
    };

    reader.onerror = () =>
      setError("Unable to read the selected image.");

    reader.readAsDataURL(file);
  }

  function addPoint(e: MouseEvent<SVGSVGElement>) {
    const rect = e.currentTarget.getBoundingClientRect();

    if (!rect.width || !rect.height) return;

    const point: Point = {
      x:
        ((e.clientX - rect.left) / rect.width) *
        imageSize.width,
      y:
        ((e.clientY - rect.top) / rect.height) *
        imageSize.height,
    };

    if (mode === "outline") {
      setOutline((previous) => [...previous, point]);
    } else {
      setScalePoints((previous) =>
        previous.length >= 2 ? [point] : [...previous, point]
      );
    }
  }

  const calibrationPixels =
    scalePoints.length === 2
      ? distance(scalePoints[0], scalePoints[1])
      : 0;

  const knownFeet = Number(referenceFt);

  const calibrated =
    calibrationPixels > 0 &&
    Number.isFinite(knownFeet) &&
    knownFeet > 0;

  const feetPerPixel = calibrated
    ? knownFeet / calibrationPixels
    : 0;

  const results = useMemo(() => {
    if (
      outline.length < 3 ||
      !calibrated ||
      !overheadConfirmed
    ) {
      return null;
    }

    const area =
      polygonArea(outline) * feetPerPixel ** 2;

    const perimeter =
      outline.reduce(
        (sum, point, index) =>
          sum +
          distance(
            point,
            outline[(index + 1) % outline.length]
          ),
        0
      ) * feetPerPixel;

    return { area, perimeter };
  }, [
    outline,
    calibrated,
    overheadConfirmed,
    feetPerPixel,
  ]);

  function undo() {
    if (mode === "outline") {
      setOutline((previous) => previous.slice(0, -1));
    } else {
      setScalePoints((previous) =>
        previous.slice(0, -1)
      );
    }
  }

  function clear() {
    setOutline([]);
    setScalePoints([]);
  }

  return (
    <section className="cbr-trace">
      <div className="cbr-trace-head">
        <div>
          <strong>Roof Image Tracing</strong>
          <p>
            Draw an outline using a verified overhead image.
          </p>
        </div>

        <label className="cbr-trace-upload">
          Upload Aerial Image
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={uploadImage}
          />
        </label>
      </div>

      {error && <p role="alert">{error}</p>}

      <div className="cbr-trace-actions">
        <button
          type="button"
          className={mode === "outline" ? "active" : ""}
          onClick={() => setMode("outline")}
        >
          1. Draw Roof Outline
        </button>

        <button
          type="button"
          className={mode === "scale" ? "active" : ""}
          onClick={() => setMode("scale")}
        >
          2. Calibrate Distance
        </button>

        <button type="button" onClick={undo}>
          Undo Point
        </button>

        <button type="button" onClick={clear}>
          Clear Drawing
        </button>
      </div>

      <div className="cbr-trace-layout">
        <div className="cbr-trace-stage">
          {imageUrl ? (
            <svg
              viewBox={`0 0 ${imageSize.width} ${imageSize.height}`}
              preserveAspectRatio="xMidYMid meet"
              aria-label="Click to add roof outline or calibration points"
              style={{
                cursor: "crosshair",
                display: "block",
                width: "100%",
                height: "100%",
              }}
              onClick={addPoint}
            >
              <image
                href={imageUrl}
                width={imageSize.width}
                height={imageSize.height}
              />

              {outline.length >= 3 && (
                <polygon
                  points={outline
                    .map((p) => `${p.x},${p.y}`)
                    .join(" ")}
                  fill="#d5082733"
                  stroke="#d50827"
                  strokeWidth={Math.max(2, imageSize.width / 500)}
                />
              )}

              {outline.length === 2 && (
                <polyline
                  points={outline
                    .map((p) => `${p.x},${p.y}`)
                    .join(" ")}
                  fill="none"
                  stroke="#d50827"
                  strokeWidth={Math.max(2, imageSize.width / 500)}
                />
              )}

              {outline.map((p, index) => (
                <circle
                  key={index}
                  cx={p.x}
                  cy={p.y}
                  r={Math.max(4, imageSize.width / 250)}
                  fill="white"
                  stroke="#d50827"
                  strokeWidth={2}
                />
              ))}

              {scalePoints.length === 2 && (
                <line
                  x1={scalePoints[0].x}
                  y1={scalePoints[0].y}
                  x2={scalePoints[1].x}
                  y2={scalePoints[1].y}
                  stroke="#ffe600"
                  strokeWidth={Math.max(3, imageSize.width / 350)}
                />
              )}

              {scalePoints.map((p, index) => (
                <circle
                  key={`scale-${index}`}
                  cx={p.x}
                  cy={p.y}
                  r={Math.max(4, imageSize.width / 250)}
                  fill="#ffe600"
                />
              ))}
            </svg>
          ) : (
            <div className="cbr-trace-placeholder">
              Upload an overhead roof image to begin.
            </div>
          )}
        </div>

        <div className="cbr-trace-details">
          <label>
            Known Reference Distance (feet)
            <input
              type="number"
              min="0.01"
              step="0.01"
              value={referenceFt}
              onChange={(e) =>
                setReferenceFt(e.target.value)
              }
              placeholder="Example: 20"
            />
          </label>

          <label className="cbr-trace-checkbox">
            <input
              type="checkbox"
              checked={overheadConfirmed}
              onChange={(e) =>
                setOverheadConfirmed(e.target.checked)
              }
            />
            I confirm this is approximately top-down imagery
          </label>

          <div>
            <span>Outline Corners</span>
            <strong>{outline.length}</strong>
          </div>

          <div>
            <span>Calibration</span>
            <strong>
              {calibrated
                ? `${formatNumber(knownFeet)} ft`
                : "Not calibrated"}
            </strong>
          </div>

          <div>
            <span>Projected Area</span>
            <strong>
              {results
                ? `${formatNumber(results.area)} sq ft`
                : "Not available"}
            </strong>
          </div>

          <div>
            <span>Outline Perimeter</span>
            <strong>
              {results
                ? `${formatNumber(results.perimeter)} ft`
                : "Not available"}
            </strong>
          </div>

          <p>
            Calculations are preliminary planar estimates.
            Roof slope, image distortion and perspective
            may affect accuracy. Drawings are not saved
            to PostgreSQL or treated as verified measurements.
          </p>
        </div>
      </div>
    </section>
  );
}
