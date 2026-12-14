import { useRef, useState } from "react";
import {
  UploadCloud,
  FileCheck2,
  RefreshCw,
  Trash2,
  ArrowRight,
  FlaskConical,
  LockKeyhole,
  LoaderCircle,
} from "lucide-react";
export default function UploadBox({ file, upload, busy, start }) {
  const input = useRef(),
    [drag, setDrag] = useState(false);
  const pick = () => input.current.click();
  return (
    <>
      <input
        hidden
        type="file"
        accept=".pdf,application/pdf"
        ref={input}
        onChange={(e) => {
          if (e.target.files[0]) upload(e.target.files[0]);
          e.target.value = "";
        }}
      />
      {file ? (
        <div className="file">
          <FileCheck2 />
          <strong title={file}>{busy === "upload" ? "Reading…" : file}</strong>
          <button
            className="icon"
            title="Replace report"
            disabled={!!busy}
            onClick={pick}
          >
            <RefreshCw />
          </button>
          <button
            className="icon"
            title="Remove report"
            disabled={!!busy}
            onClick={start}
          >
            <Trash2 />
          </button>
        </div>
      ) : (
        <div className="blank">
          <button
            disabled={!!busy}
            className={"drop " + (drag ? "hover" : "")}
            onClick={pick}
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              if (e.dataTransfer.files.length) upload(e.dataTransfer.files[0]);
            }}
          >
            <svg
              className="art"
              viewBox="0 0 200 142"
              fill="none"
              aria-hidden="true"
            >
              <circle cx="100" cy="73" r="65" fill="#65d2c8" opacity=".13" />
              <circle cx="100" cy="73" r="52" fill="#74d7cd" opacity=".21" />
              <rect
                x="57"
                y="29"
                width="69"
                height="88"
                rx="9"
                fill="#83cfc6"
                transform="rotate(-13 90 73)"
              />
              <g transform="rotate(7 102 78)">
                <path
                  d="M76 21H117L139 43V106Q139 115 130 115H76Q67 115 67 106V30Q67 21 76 21"
                  fill="white"
                  stroke="#50b5ae"
                  strokeWidth="2"
                />
                <path
                  d="M117 22V36Q117 43 124 43H138"
                  fill="#c2eee9"
                  stroke="#50b5ae"
                  strokeWidth="2"
                />
                <path
                  d="M79 48H99M79 57H108M79 94H110"
                  stroke="#c4dadd"
                  strokeWidth="4"
                  strokeLinecap="round"
                />
                <path
                  d="M78 77H88L93 67L101 86L108 73L113 77H127"
                  stroke="#10978a"
                  strokeWidth="3"
                  strokeLinejoin="round"
                />
              </g>
              <circle
                cx="137"
                cy="104"
                r="21"
                fill="#087f79"
                stroke="white"
                strokeWidth="3"
              />
              <path
                d="M137 95V113M128 104H146"
                stroke="white"
                strokeWidth="3"
                strokeLinecap="round"
              />
              <path
                d="M40 36v12m-6-6h12m112 14v10m-5-5h10"
                stroke="#4fb5ad"
                strokeWidth="3"
                strokeLinecap="round"
              />
            </svg>
            <b>
              {busy === "upload"
                ? "Reading your report…"
                : "Drop your report here"}
            </b>
            <span>Text-based PDF · Up to 10 MB</span>
            <span className="primary">
              {busy === "upload" ? (
                <LoaderCircle className="spin" />
              ) : (
                <UploadCloud />
              )}
              Browse files
            </span>
          </button>
          <div className="divider">or</div>
          <button
            className="sample"
            disabled={!!busy}
            onClick={() => upload("Combined")}
          >
            <FlaskConical />
            <span>
              Try a sample report<small>Explore with fictional results</small>
            </span>
            <ArrowRight />
          </button>
          <small className="privacy">
            <LockKeyhole />
            Use de-identified PDFs. Results stay in local memory for up to 30
            minutes of inactivity.
          </small>
        </div>
      )}
    </>
  );
}
