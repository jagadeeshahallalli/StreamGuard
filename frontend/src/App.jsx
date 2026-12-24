import { useEffect, useState } from "react";
import {
  Activity, LayoutDashboard, Database, Bell, Brain,
  Server, Gauge, Cpu, Layers, Radio, WifiOff,
  ShieldCheck, AlertTriangle, Clock
} from "lucide-react";
import {
  AreaChart, Area, LineChart, Line, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer
} from "recharts";

const API = (import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8003").replace(/\/+$/, "");

const WS = API.replace(/^http/i, "ws") + "/ws/telemetry";

const navigation = [
  ["Overview", LayoutDashboard],
  ["Event Explorer", Database],
  ["Anomaly Alerts", Bell],
  ["Model Performance", Brain]
];

const colors = {
  catalog: "#38bdf8",
  checkout: "#34d399",
  payments: "#a78bfa"
};

const num = (v, digits = 0) =>
  v == null ? "--" : Number(v).toLocaleString(
    "en-US", { maximumFractionDigits: digits }
  );

const percent = (v) =>
  v == null ? "--" : (v * 100).toFixed(1) + "%";

const time = (v) =>
  v ? new Date(v).toLocaleTimeString() : "--";

async function fetchJSON(path) {
  const response = await fetch(API + path);
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}

function Metric({ label, value, detail, icon: Icon, color }) {
  return (
    <div className="metric">
      <div className="metric-top">
        <span>{label}</span>
        <Icon size={20} style={{ color }} />
      </div>
      <strong>{value}</strong>
      <small>{detail}</small>
    </div>
  );
}

function EventTable({ rows }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Service</th>
            <th>Latency</th>
            <th>CPU</th>
            <th>Memory</th>
            <th>ML Score</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(event => (
            <tr key={event.event_id}>
              <td>{time(event.event_time)}</td>
              <td>
                <span style={{
                  color: colors[event.service]
                }}>{event.service}</span>
              </td>
              <td>{num(event.latency_ms, 1)} ms</td>
              <td>{num(event.cpu_percent, 1)}%</td>
              <td>{num(event.memory_percent, 1)}%</td>
              <td>{num(event.anomaly_score, 4)}</td>
              <td>
                <span className={
                  event.is_anomaly === true ? "pill danger" :
                  event.is_anomaly === false ? "pill normal" :
                  "pill neutral"
                }>
                  {event.is_anomaly === true ? "Anomaly" :
                   event.is_anomaly === false ? "Normal" : "Unscored"}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <div className="empty">No matching events.</div>}
    </div>
  );
}

const tooltipStyle = {
  backgroundColor: "#142033",
  border: "1px solid #2b3b50",
  borderRadius: 10,
  color: "#e2e8f0"
};

function App() {
  const [page, setPage] = useState("Overview");
  const [snapshot, setSnapshot] = useState(null);
  const [connection, setConnection] = useState("Connecting");
  const [lastSync, setLastSync] = useState(null);
  const [service, setService] = useState("all");
  const [model, setModel] = useState(null);
  const [modelError, setModelError] = useState(false);

  useEffect(() => {
    let stopped = false;
    let socket;
    let retry;
    let receivedLive = false;

    function connect() {
      if (stopped) return;
      setConnection("Connecting");

      socket = new WebSocket(WS);

      socket.onmessage = (event) => {
        if (stopped) return;
        try {
          const data = JSON.parse(event.data);

          if (data.summary && Array.isArray(data.events)) {
            receivedLive = true;
            setSnapshot(data);
            setLastSync(new Date());
            setConnection("Live");
          }
        } catch {
          setConnection("Invalid data");
        }
      };

      socket.onclose = () => {
        if (!stopped) {
          setConnection("Reconnecting");
          retry = setTimeout(connect, 3000);
        }
      };

      socket.onerror = () => {
        if (!stopped) socket.close();
      };
    }

    connect();

    Promise.all([
      fetchJSON("/api/summary"),
      fetchJSON("/api/events"),
      fetchJSON("/api/alerts?limit=20")
    ]).then(([summary, events, alerts]) => {
      if (!stopped && !receivedLive) {
        setSnapshot({ summary, events, alerts });
        setLastSync(new Date());
      }
    }).catch(() => {});

    fetchJSON("/api/model/evaluation")
      .then(data => {
        if (!stopped) setModel(data);
      })
      .catch(() => {
        if (!stopped) setModelError(true);
      });

    return () => {
      stopped = true;
      clearTimeout(retry);
      if (socket) socket.close();
    };
  }, []);

  const summary = snapshot?.summary;

  const matchesService = event =>
    service === "all" || event.service === service;

  const events = (snapshot?.events || []).filter(matchesService);
  const alerts = (snapshot?.alerts || []).filter(matchesService);

  const chartData = [...events].reverse().map(event => ({
    time: time(event.event_time),
    latency: event.latency_ms,
    cpu: event.cpu_percent,
    memory: event.memory_percent
  }));

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon"><ShieldCheck size={25} /></div>
          <div>
            <h2>StreamGuard</h2>
            <small>Telemetry Intelligence</small>
          </div>
        </div>

        <nav>
          {navigation.map(([name, Icon]) => (
            <button key={name}
              className={page === name ? "nav-item active" : "nav-item"}
              onClick={() => setPage(name)}>
              <Icon size={19} />
              {name}
            </button>
          ))}
        </nav>

        <div className="side-bottom">
          <span className="pill neutral">Simulation workspace</span>
          <p>Apache Kafka / PostgreSQL</p>
          <p>Isolation Forest v1</p>
        </div>
      </aside>

      <main>
        <header>
          <div>
            <div className="eyebrow">MONITORING WORKSPACE</div>
            <h1>{page}</h1>
          </div>
          <div className="header-status">
            <span className={
              connection === "Live" ? "pill normal" : "pill danger"
            }>
              {connection === "Live" ?
                <Radio size={15} /> : <WifiOff size={15} />}
              {connection}
            </span>
            <small><Clock size={13} /> {time(lastSync)}</small>
          </div>
        </header>

        {!snapshot && page !== "Model Performance" && (
          <div className="notice">
            Waiting for telemetry. Ensure FastAPI is running on port 8003.
          </div>
        )}

        {page === "Overview" && snapshot && (
          <>
            <div className="metrics-grid">
              <Metric label="Total events"
                value={num(summary.total_events)}
                detail="Persisted telemetry" icon={Activity} color="#38bdf8" />
              <Metric label="Detected anomalies"
                value={num(summary.detected_anomalies)}
                detail={num(summary.anomaly_rate, 2) + "% of scored events"}
                icon={AlertTriangle} color="#fb7185" />
              <Metric label="Average latency"
                value={num(summary.average_latency, 1) + " ms"}
                detail="All monitored services"
                icon={Gauge} color="#a78bfa" />
              <Metric label="Monitored services"
                value={num(summary.monitored_services)}
                detail={num(summary.scored_events) + " events scored"}
                icon={Server} color="#34d399" />
            </div>

            <div className="section-header">
              <h2>Live telemetry</h2>
              <select value={service}
                onChange={event => setService(event.target.value)}>
                <option value="all">All services</option>
                <option value="catalog">Catalog</option>
                <option value="checkout">Checkout</option>
                <option value="payments">Payments</option>
              </select>
            </div>

            <div className="charts-grid">
              <section className="panel">
                <h3>Response latency</h3>
                <p>Most recent received events (ms)</p>
                <div className="chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData}>
                      <defs>
                        <linearGradient id="latencyColor" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#38bdf8" stopOpacity={0.42} />
                          <stop offset="100%" stopColor="#38bdf8" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid stroke="#233046" vertical={false} />
                      <XAxis dataKey="time" tick={{ fontSize: 10, fill: "#8da1b8" }}
                        minTickGap={35} />
                      <YAxis tick={{ fontSize: 11, fill: "#8da1b8" }} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Area type="linear" dataKey="latency" name="Latency"
                        unit=" ms" stroke="#38bdf8" strokeWidth={2}
                        fill="url(#latencyColor)" isAnimationActive={false} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="panel">
                <h3>Resource utilization</h3>
                <p><span className="legend cpu">CPU</span>
                  <span className="legend memory">Memory</span></p>
                <div className="chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData}>
                      <CartesianGrid stroke="#233046" vertical={false} />
                      <XAxis dataKey="time" tick={{ fontSize: 10, fill: "#8da1b8" }}
                        minTickGap={35} />
                      <YAxis domain={[0, 100]}
                        tick={{ fontSize: 11, fill: "#8da1b8" }} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Line type="linear" dataKey="cpu" name="CPU" unit="%"
                        stroke="#34d399" strokeWidth={2}
                        dot={false} isAnimationActive={false} />
                      <Line type="linear" dataKey="memory" name="Memory" unit="%"
                        stroke="#a78bfa" strokeWidth={2}
                        dot={false} isAnimationActive={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </section>
            </div>

            <h2 className="section-title">Service monitoring</h2>

            <div className="services-grid">
              {summary.services.map(item => (
                <section className="panel service-card" key={item.service}>
                  <div className="service-heading">
                    <Server size={19} style={{ color: colors[item.service] }} />
                    <h3>{item.service}</h3>
                  </div>
                  <div className="service-row">
                    <span>Events</span><strong>{num(item.total_events)}</strong>
                  </div>
                  <div className="service-row">
                    <span>Anomalies</span>
                    <strong style={{ color: "#fb7185" }}>{item.anomalies}</strong>
                  </div>
                  <div className="service-row">
                    <span>Latency</span>
                    <strong>{num(item.average_latency, 1)} ms</strong>
                  </div>
                  <div className="service-row">
                    <span>Average CPU</span>
                    <strong>{num(item.average_cpu, 1)}%</strong>
                  </div>
                  <div className="progress-track">
                    <div style={{
                      width: Math.min(100, item.average_cpu) + "%",
                      background: colors[item.service]
                    }} />
                  </div>
                </section>
              ))}
            </div>

            <section className="panel">
              <div className="section-header">
                <h3>Recent anomaly alerts</h3>
                <button className="text-button"
                  onClick={() => setPage("Anomaly Alerts")}>
                  View alerts
                </button>
              </div>
              <EventTable rows={alerts.slice(0, 6)} />
            </section>
          </>
        )}

        {(page === "Event Explorer" || page === "Anomaly Alerts") && snapshot && (
          <section className="panel">
            <div className="section-header">
              <div>
                <h2>{page === "Event Explorer" ? "Recent telemetry" : "Detected anomalies"}</h2>
                <p>{page === "Event Explorer" ?
                  "Latest 50 received events" : "Latest 20 detected anomalies"}</p>
              </div>
              <select value={service}
                onChange={event => setService(event.target.value)}>
                <option value="all">All services</option>
                <option value="catalog">Catalog</option>
                <option value="checkout">Checkout</option>
                <option value="payments">Payments</option>
              </select>
            </div>
            <EventTable rows={page === "Event Explorer" ? events : alerts} />
          </section>
        )}

        {page === "Model Performance" && (
          <>
            {!model && <div className="notice">
              {modelError ? "Model evaluation unavailable. Reload after checking the backend."
                : "Loading model evaluation..."}
            </div>}

            {model && (
              <>
                <section className="panel model-intro">
                  <Brain size={28} color="#38bdf8" />
                  <div>
                    <h2>Isolation Forest</h2>
                    <p>Evaluation on held-out simulated telemetry, not production data.</p>
                    <small>Training: {num(model.training_records)} |
                      Calibration: {num(model.calibration_records)} |
                      Test: {num(model.test_records)}</small>
                  </div>
                </section>

                <div className="metrics-grid">
                  <Metric label="Precision" value={percent(model.overall.precision)}
                    detail="Correct anomaly predictions" icon={ShieldCheck} color="#34d399" />
                  <Metric label="Recall" value={percent(model.overall.recall)}
                    detail="Injected anomalies detected" icon={Activity} color="#38bdf8" />
                  <Metric label="F1-score" value={percent(model.overall.f1_score)}
                    detail="Precision-recall balance" icon={Gauge} color="#a78bfa" />
                  <Metric label="ROC-AUC" value={num(model.overall.roc_auc, 4)}
                    detail="Ranking performance" icon={Brain} color="#fbbf24" />
                </div>

                <div className="charts-grid">
                  <section className="panel">
                    <h3>Confusion matrix</h3>
                    <p>Held-out test dataset</p>
                    <div className="matrix">
                      {[
                        ["True negatives", model.overall.true_negatives, "positive"],
                        ["False positives", model.overall.false_positives, "negative"],
                        ["False negatives", model.overall.false_negatives, "negative"],
                        ["True positives", model.overall.true_positives, "positive"]
                      ].map(([label, value, cls]) => (
                        <div className={cls} key={label}>
                          <strong>{num(value)}</strong><span>{label}</span>
                        </div>
                      ))}
                    </div>
                  </section>

                  <section className="panel">
                    <h3>Model features</h3>
                    <div className="features">
                      {model.features.map(feature => (
                        <div key={feature}><Cpu size={16} /> {feature}</div>
                      ))}
                    </div>
                    <p>False positive rate: {percent(model.overall.false_positive_rate)}</p>
                  </section>
                </div>

                <section className="panel">
                  <h3>Per-service model evaluation</h3>
                  <div className="table-scroll">
                    <table>
                      <thead><tr>
                        <th>Service</th><th>Precision</th><th>Recall</th>
                        <th>F1-score</th><th>ROC-AUC</th>
                      </tr></thead>
                      <tbody>
                        {Object.entries(model.services).map(([name, m]) => (
                          <tr key={name}>
                            <td>{name}</td>
                            <td>{percent(m.precision)}</td>
                            <td>{percent(m.recall)}</td>
                            <td>{percent(m.f1_score)}</td>
                            <td>{num(m.roc_auc, 4)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              </>
            )}
          </>
        )}

        <footer>StreamGuard - Real-time monitoring using simulated telemetry</footer>
      </main>
    </div>
  );
}

export default App;
