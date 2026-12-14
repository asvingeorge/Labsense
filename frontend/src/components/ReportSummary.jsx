import { useState } from "react";
import { Fragment } from "react";
export default function ReportSummary({ session, ask, busy, verify }) {
  const { report, counts } = session;
  const [edit, setEdit] = useState(null);
  return (
    <div className="results">
      {report.warnings.map((w, i) => (
        <div className="warning" key={i}>
          {w}
        </div>
      ))}
      <div className="row">
        <b>{counts.total} results</b>
        <small>{report.date}</small>
      </div>
      <div className="counts">
        {["Within", "High", "Low", "Review"].map((s) => (
          <div className={s} key={s}>
            <b>{counts[s.toLowerCase()]}</b>
            {s}
          </div>
        ))}
      </div>
      <small>
        Only extracted rows are shown. Check against your PDF. Select a test to
        ask about it. {report.skipped > 0 && "Some lines were not recognised."}
      </small>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Test</th>
              <th>Result</th>
              <th>Reference</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {report.rows.map((r, i) => (
              <Fragment key={i}>
                <tr>
                  <td>
                    <button
                      disabled={!!busy}
                      onClick={() => ask("Explain my " + r.test_name)}
                    >
                      {r.test_name}
                    </button>
                    <small>
                      p. {r.source_page}
                      {r.verified ? " · verified" : ""}
                    </small>
                  </td>
                  <td>
                    {r.value || "—"}
                    <small>{r.unit}</small>
                  </td>
                  <td>{r.reference_text || "—"}</td>
                  <td>
                    {r.needs_review ? (
                      <button
                        className="badge Review"
                        onClick={() => setEdit(edit === i ? null : i)}
                      >
                        Review
                      </button>
                    ) : (
                      <span
                        className={"badge " + r.status}
                        title={r.flag ? "Lab flag " + r.flag : ""}
                      >
                        {r.status}
                      </span>
                    )}
                  </td>
                </tr>
                {edit === i && (
                  <tr>
                    <td colSpan="4">
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          verify(i, Object.fromEntries(new FormData(e.target)));
                        }}
                      >
                        <b>{r.reason}</b>
                        <p>Original row · {r.original}</p>
                        Only enter information printed on your PDF. This clears
                        chat.
                        {["value", "unit", "reference_text"].map((key, n) => (
                          <label key={key}>
                            {["Value", "Unit", "Reference range"][n]}
                            <input name={key} required defaultValue={r[key]} />
                          </label>
                        ))}
                        <button className="primary" disabled={!!busy}>
                          Verify row
                        </button>
                      </form>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
