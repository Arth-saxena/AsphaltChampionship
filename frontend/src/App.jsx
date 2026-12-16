
import { useState, useEffect } from "react";
import api from "./api";
import "./index.css";

function App() {
    const [isRegister, setIsRegister] = useState(false);
    const [loading, setLoading] = useState(false);
    const [message, setMessage] = useState("");
    const [countdownNow, setCountdownNow] = useState(Date.now());
    const [form, setForm] = useState({
        email: "",
        password: "",
        game_uid: "",
        current_username: ""
    });
    const [historyEvent, setHistoryEvent] = useState(null);
const [historyLeaderboard, setHistoryLeaderboard] = useState([]);
const [historyLoading, setHistoryLoading] = useState(false);
    const [player, setPlayer] = useState(
        () => JSON.parse(localStorage.getItem("player") || "null")
    );
    const [activePlayerPage, setActivePlayerPage] = useState("dashboard");

    const [events, setEvents] = useState([]);
    const [selectedEvent, setSelectedEvent] = useState("");
    const [screenshot, setScreenshot] = useState(null);
    const [preview, setPreview] = useState(null);
    const [submitting, setSubmitting] = useState(false);
    const [leaderboard, setLeaderboard] = useState([]);
    const [leaderboardLoading, setLeaderboardLoading] = useState(false);
    const [leaderboardError, setLeaderboardError] = useState("");
    const [dailyAnnouncement, setDailyAnnouncement] = useState(null);
    // ADMIN DASHBOARD
const [adminEventForm, setAdminEventForm] = useState({
    track_name: "",
    car_name: "",
    event_date: ""
});

const [adminMessage, setAdminMessage] = useState("");
const [adminLoading, setAdminLoading] = useState(false);
const [adminLeaderboard, setAdminLeaderboard] = useState(null);
const [adminLeaderboardLoading, setAdminLeaderboardLoading] = useState(false);
const [adminPlayers, setAdminPlayers] = useState([]);
const [adminPlayersLoading, setAdminPlayersLoading] = useState(false);
    const token = localStorage.getItem("access_token");
const activeEvent = events.find(
    event => event.status === "open"
);

const remainingTime = activeEvent
    ? Math.max(
        0,
        new Date(activeEvent.ends_at).getTime() - countdownNow
    )
    : 0;

const countdownHours = Math.floor(remainingTime / 3600000);
const countdownMinutes = Math.floor((remainingTime % 3600000) / 60000);
const countdownSeconds = Math.floor((remainingTime % 60000) / 1000);
    function authHeaders() {
        return {
            Authorization: `Bearer ${localStorage.getItem("access_token")}`
        };
    }

    async function loadLeaderboard(eventId, showLoading = true) {
        if (!eventId) {
            setLeaderboard([]);
            return;
        }

        if (showLoading) setLeaderboardLoading(true);
        setLeaderboardError("");

        try {
            const response = await api.get(
                `/leaderboard/${eventId}`,
                { headers: authHeaders() }
            );
            setLeaderboard(response.data.leaderboard || []);
        } catch (error) {
            setLeaderboardError(
                error.response?.data?.detail ||
                "Unable to load the leaderboard."
            );
        } finally {
            if (showLoading) setLeaderboardLoading(false);
        }
    }
    async function loadDailyAnnouncement() {
    try {
        const response = await api.get("/daily-announcement", {
            headers: authHeaders()
        });

        if (response.data.show_announcement) {
            setDailyAnnouncement(response.data);
        }
    } catch (error) {
        console.error("Unable to load daily announcement:", error);
    }
}
    useEffect(() => {
    const timer = setInterval(() => {
        setCountdownNow(Date.now());
    }, 1000);

    return () => clearInterval(timer);
}, []);
    useEffect(() => {
        if (player && token) {
            loadEvents();
            loadDailyAnnouncement();
        }
    }, [player]);

    // Refresh the selected event leaderboard every 10 seconds.
    useEffect(() => {
        if (!player || !token || !selectedEvent) return;

        loadLeaderboard(selectedEvent);

        const refreshInterval = setInterval(() => {
            loadLeaderboard(selectedEvent, false);
        }, 10000);

        return () => clearInterval(refreshInterval);
    }, [player, selectedEvent]);

   async function loadEvents() {
    try {
        const response = await api.get("/events", {
            headers: authHeaders()
        });

        console.log("EVENTS RECEIVED:", response.data);
        setEvents(response.data);

        const currentEvent = response.data.find(
            event => event.status === "open"
        );

        setSelectedEvent(
            currentEvent ? String(currentEvent.id) : ""
        );

    } catch (error) {
        setMessage(
            error.response?.data?.detail ||
            "Unable to load daily events."
        );
    }
}
async function loadHistoryLeaderboard(eventId) {
    setHistoryLoading(true);

    const selectedHistoryEvent = events.find(
        event => String(event.id) === String(eventId)
    );

    setHistoryEvent(selectedHistoryEvent || null);
    setHistoryLeaderboard([]);

    try {
        const response = await api.get(
            `/leaderboard/${eventId}`,
            { headers: authHeaders() }
        );

        setHistoryLeaderboard(response.data.leaderboard || []);

    } catch (error) {
        console.error("Unable to load historical leaderboard:", error);

        setMessage(
            error.response?.data?.detail ||
            "Unable to load historical leaderboard."
        );
    } finally {
        setHistoryLoading(false);
    }
}
async function loadAdminPlayers() {
    setAdminPlayersLoading(true);

    try {
        const response = await api.get(
            "/admin/players",
            { headers: authHeaders() }
        );

        setAdminPlayers(response.data);

    } catch (error) {
        setAdminMessage(
            error.response?.data?.detail ||
            "Unable to load registered players."
        );
    } finally {
        setAdminPlayersLoading(false);
    }
}
    async function createDailyEvent(e) {
    e.preventDefault();

    setAdminLoading(true);
    setAdminMessage("");

    try {
        await api.post(
            "/events",
            adminEventForm,
            { headers: authHeaders() }
        );

        setAdminMessage("Daily event created successfully!");

        setAdminEventForm({
            track_name: "",
            car_name: "",
            event_date: ""
        });

        await loadEvents();

    } catch (error) {
        setAdminMessage(
            error.response?.data?.detail ||
            "Unable to create daily event."
        );
    } finally {
        setAdminLoading(false);
    }
}
    function handleChange(e) {
        setForm({
            ...form,
            [e.target.name]: e.target.value
        });
    }

    async function handleSubmit(e) {
        e.preventDefault();
        setLoading(true);
        setMessage("");

        try {
            if (isRegister) {
                await api.post("/auth/register", {
                    email: form.email,
                    password: form.password,
                    game_uid: form.game_uid,
                    current_username: form.current_username
                });

                setMessage("Account created! You can now log in.");
                setIsRegister(false);
                setForm({ ...form, password: "" });
            } else {
                const response = await api.post("/auth/login", {
                    email: form.email,
                    password: form.password
                });

                localStorage.setItem(
                    "access_token",
                    response.data.access_token
                );

                localStorage.setItem(
                    "player",
                    JSON.stringify(response.data.player)
                );

                setPlayer(response.data.player);
                setMessage("Login successful!");
            }
        } catch (error) {
            setMessage(
                error.response?.data?.detail ||
                "Unable to connect to the server."
            );
        } finally {
            setLoading(false);
        }
    }

    function logout() {
        localStorage.removeItem("access_token");
        localStorage.removeItem("player");

        setPlayer(null);
        setEvents([]);
        setPreview(null);
        setScreenshot(null);
        setMessage("Logged out successfully.");
    }

    function handleFileChange(e) {
        const file = e.target.files[0];

        setScreenshot(file || null);
        setPreview(null);
        setMessage("");
    }

    async function generatePreview() {
        if (!screenshot) {
            setMessage("Please select a screenshot first.");
            return;
        }

        if (!selectedEvent) {
            setMessage("Please select a daily event.");
            return;
        }

        const data = new FormData();
        data.append("screenshot", screenshot);
        data.append("event_id", selectedEvent);

        setSubmitting(true);
        setMessage("");
        setPreview(null);

        try {
            const response = await api.post(
                "/submissions/preview",
                data,
                {
                    headers: {
                        ...authHeaders(),
                        "Content-Type": "multipart/form-data"
                    }
                }
            );

            setPreview(response.data);
            setMessage("Race time detected successfully!");
        } catch (error) {
            setMessage(
                error.response?.data?.detail ||
                "Unable to process screenshot."
            );
        } finally {
            setSubmitting(false);
        }
    }

    async function confirmSubmission() {
        if (!preview || !selectedEvent) {
            return;
        }

        const data = new FormData();
        data.append("preview_id", preview.preview_id);
        data.append("event_id", selectedEvent);

        setSubmitting(true);
        setMessage("");

        try {
            const response = await api.post(
                "/submissions/confirm",
                data,
                {
                    headers: {
                        ...authHeaders(),
                        "Content-Type": "multipart/form-data"
                    }
                }
            );

            setMessage(
                `Submission successful! Your time: ${response.data.race_time}`
            );

            setPreview(null);
            setScreenshot(null);

            // Update rankings immediately after this submission.
            await loadLeaderboard(selectedEvent, false);

            const fileInput = document.getElementById("race-screenshot");
            if (fileInput) {
                fileInput.value = "";
            }
        } catch (error) {
            setMessage(
                error.response?.data?.detail ||
                "Unable to confirm submission."
            );
        } finally {
            setSubmitting(false);
        }
    }

// ADMIN DASHBOARD
if (player && player.is_admin) {
    return (
        <main className="dashboard-page">
            <header className="dashboard-header">
    <div className="brand">
        <h1>ASPHALT</h1>
        <p>CHAMPIONSHIP</p>
    </div>

    <nav className="player-navigation">
        <button
            className={activePlayerPage === "dashboard" ? "active" : ""}
            onClick={() => setActivePlayerPage("dashboard")}
        >
            DASHBOARD
        </button>

        <button
            className={activePlayerPage === "history" ? "active" : ""}
            onClick={() => setActivePlayerPage("history")}
        >
            RACE HISTORY
        </button>
    </nav>

    <button className="logout-button" onClick={logout}>
        LOG OUT
    </button>
</header>

            <section className="dashboard-content">
                <div className="welcome-section">
                    <p className="subtitle">ADMIN PANEL</p>
                    <h2>Welcome, Administrator!</h2>
                    <p>Manage daily Asphalt racing competitions.</p>
                </div>

                
<div className="admin-dashboard-grid">

    {/* LEFT COLUMN */}
    <div className="admin-left-column">

        <section className="submission-card">
            <p className="subtitle">EVENT MANAGEMENT</p>
            <h2>CREATE DAILY EVENT</h2>

            <form onSubmit={createDailyEvent}>
                <label>Track Name</label>
                <input
                    type="text"
                    placeholder="Enter track name"
                    value={adminEventForm.track_name}
                    onChange={(e) =>
                        setAdminEventForm({
                            ...adminEventForm,
                            track_name: e.target.value
                        })
                    }
                    required
                />

                <label>Required Car</label>
                <input
                    type="text"
                    placeholder="Enter required car"
                    value={adminEventForm.car_name}
                    onChange={(e) =>
                        setAdminEventForm({
                            ...adminEventForm,
                            car_name: e.target.value
                        })
                    }
                    required
                />

                <label>Event Opening Date</label>
                <input
                    type="date"
                    value={adminEventForm.event_date}
                    onChange={(e) =>
                        setAdminEventForm({
                            ...adminEventForm,
                            event_date: e.target.value
                        })
                    }
                    required
                />

                <p className="expiry-text">
                    Opens: 12:00 AM IST on selected date.
                    <br />
                    Closes: 12:00 AM IST the following day.
                </p>

                <button type="submit" disabled={adminLoading}>
                    {adminLoading ? "CREATING..." : "CREATE DAILY EVENT"}
                </button>
            </form>

            {adminMessage && (
                <p className="dashboard-message">{adminMessage}</p>
            )}
        </section>
        <section className="leaderboard-card">
            <h2>EVENT LEADERBOARD</h2>

            {adminLeaderboardLoading ? (
                <p>Loading leaderboard...</p>
            ) : adminLeaderboard ? (
                <>
                    <h3>{adminLeaderboard.track_name}</h3>
                    <p>Required Car: {adminLeaderboard.car_name}</p>

                    {adminLeaderboard.leaderboard.length === 0 ? (
                        <p>No submissions yet.</p>
                    ) : (
                        adminLeaderboard.leaderboard.map(entry => (
                            <div className="event-details" key={entry.player_id}>
                                <h3>#{entry.rank} - {entry.username}</h3>
                                <p>Game UID: {entry.game_uid}</p>
                                <p>Best Time: {entry.formatted_time}</p>
                                <p>Attempts: {entry.attempts}</p>
                            </div>
                        ))
                    )}
                </>
            ) : (
                <p>Select an event to view its leaderboard.</p>
            )}
        </section>

        <section className="leaderboard-card">
            <h2>PLAYER MANAGEMENT</h2>

            <button
                type="button"
                onClick={loadAdminPlayers}
                disabled={adminPlayersLoading}
            >
                {adminPlayersLoading
                    ? "LOADING PLAYERS..."
                    : "LOAD REGISTERED PLAYERS"}
            </button>

            {adminPlayers.length > 0 ? (
                adminPlayers.map(player => (
                    <div className="event-details" key={player.id}>
                        <h3>{player.username}</h3>
                        <p>Email: {player.email}</p>
                        <p>Game UID: {player.game_uid}</p>
                        <p>Submissions: {player.total_submissions}</p>
                        <p>
                            Account Type:{" "}
                            {player.is_admin ? "Administrator" : "Player"}
                        </p>
                    </div>
                ))
            ) : (
                <p>No players loaded yet.</p>
            )}
        </section>

    </div>

    {/* RIGHT COLUMN */}
    <div className="admin-right-column">

        <section className="leaderboard-card">
            <h2>ALL EVENTS</h2>

            {events.length === 0 ? (
                <p>No events created yet.</p>
            ) : (
                events.map(event => (
                    <div className="event-details" key={event.id}>
                        <h3>{event.track_name}</h3>
                        <p><strong>Car:</strong> {event.car_name}</p>
                        <p>
                            <strong>Opens:</strong>{" "}
                            {new Date(event.starts_at).toLocaleString("en-IN")}
                        </p>
                        <p>
                            <strong>Closes:</strong>{" "}
                            {new Date(event.ends_at).toLocaleString("en-IN")}
                        </p>
                        <p><strong>Status:</strong> {event.status}</p>

                        <button
                            type="button"
                            onClick={() => loadAdminLeaderboard(event.id)}
                        >
                            VIEW LEADERBOARD
                        </button>
                    </div>
                ))
            )}
        </section>

        

    </div>

</div>



            </section>

            <footer className="footer-text">
                ASPHALT CHAMPIONSHIP © 2026
            </footer>
        </main>
    );
}

    // PLAYER DASHBOARD
    if (player) {
        return (
            <main className="dashboard-page">
                <header className="dashboard-header">
    <div className="brand">
        <h1>ASPHALT</h1>
        <p>CHAMPIONSHIP</p>
    </div>

    <nav className="player-navigation">
        <button
            type="button"
            className={activePlayerPage === "dashboard" ? "active" : ""}
            onClick={() => setActivePlayerPage("dashboard")}
        >
            DASHBOARD
        </button>

        <button
            type="button"
            className={activePlayerPage === "history" ? "active" : ""}
            onClick={() => setActivePlayerPage("history")}
        >
            RACE HISTORY
        </button>
    </nav>

    <button className="logout-button" onClick={logout}>
        LOG OUT
    </button>
</header>
                <section className="dashboard-content">
                {dailyAnnouncement && (
    <div className="announcement-overlay">
        <div className="announcement-modal">
            <p className="subtitle">YESTERDAY'S RESULTS</p>
            <h2>DAILY CHAMPION</h2>

            <p>
                {dailyAnnouncement.track_name} — {dailyAnnouncement.car_name}
            </p>

            {dailyAnnouncement.winner ? (
                <>
                    <h3>
                        🏆 {dailyAnnouncement.winner.username}
                    </h3>
                    <h2>
                        {dailyAnnouncement.winner.formatted_time}
                    </h2>
                </>
            ) : (
                <p>No race submissions were recorded yesterday.</p>
            )}

            <h3>FINAL LEADERBOARD</h3>

            {dailyAnnouncement.leaderboard.length > 0 ? (
                dailyAnnouncement.leaderboard.map((entry) => (
                    <div className="announcement-row" key={entry.player_id}>
                        <span>#{entry.rank} {entry.username}</span>
                        <strong>{entry.formatted_time}</strong>
                    </div>
                ))
            ) : (
                <p>No leaderboard entries available.</p>
            )}

            <button
                onClick={() => setDailyAnnouncement(null)}
            >
                CONTINUE
            </button>
        </div>
    </div>
            )}
            {activePlayerPage === "dashboard" ? (
    <>
                  <div className="dashboard-top">
    
<div className="dashboard-hero">
    <div className="hero-heading">
        <p className="subtitle">ASPHALT CHAMPIONSHIP</p>
        <h2>DAILY SHOWDOWN</h2>
        <p>
            Welcome back, {player.current_username}!
            Get ready to race, compete and climb the leaderboard.
        </p>
    </div>

    <div className="dashboard-stats">

        <div className="stat-card">
            <span className="stat-icon">🏁</span>
            <div>
                <p>TOTAL EVENTS</p>
                <h3>{events.length}</h3>
            </div>
        </div>

        <div className="stat-card">
            <span className="stat-icon">⚡</span>
            <div>
                <p>ACTIVE EVENTS</p>
                <h3>
                    {events.filter(event => event.status === "open").length}
                </h3>
            </div>
        </div>

        <div className="stat-card">
            <span className="stat-icon">🏆</span>
            <div>
                <p>RANKED PLAYERS</p>
                <h3>{leaderboard.length}</h3>
            </div>
        </div>

    </div>
</div>


    <section className="profile-card">
        <h3>PLAYER PROFILE</h3>
        <p><strong>Username:</strong> {player.current_username}</p>
        <p><strong>Asphalt UID:</strong> {player.game_uid}</p>
        <p><strong>Email:</strong> {player.email}</p>
    </section>
</div>

<div className="dashboard-grid">
    <div className="dashboard-left">

                    <section className="submission-card">
                        <p className="subtitle">daily COMPETITION</p>
                        <h2>SUBMIT YOUR RACE</h2>

                        {events.filter(event => event.status === "open").length > 0 ? (
                            <>

                                {events
                                .filter(event => event.status === "open" && String(event.id) === selectedEvent)
                                    .map(event => (
                                        <div className="event-details" key={event.id}>
                                            <p><strong>Track:</strong> {event.track_name}</p>
                                            <p><strong>Car:</strong> {event.car_name}</p>
                                            <p><strong>Status:</strong> {event.status}</p>
                                            <p>
    <strong>Opens:</strong>{" "}
    {new Date(event.starts_at).toLocaleString("en-IN")}
</p>

<p>
    <strong>Closes:</strong>{" "}
    {new Date(event.ends_at).toLocaleString("en-IN")}
</p>
                                            <button
    type="button"
    onClick={() => loadAdminLeaderboard(event.id)}
>
    VIEW LEADERBOARD
</button>
                                        </div>
                                    ))}

                                <label htmlFor="race-screenshot">
                                    Upload Race Screenshot
                                </label>

                                <input
                                    id="race-screenshot"
                                    type="file"
                                    accept=".jpg,.jpeg,.png,.webp"
                                    onChange={handleFileChange}
                                />

                                {screenshot && (
                                    <p className="file-name">
                                        Selected: {screenshot.name}
                                    </p>
                                )}

                                <button
                                    onClick={generatePreview}
                                    disabled={submitting || !screenshot}
                                >
                                    {submitting
                                        ? "PROCESSING..."
                                        : "DETECT RACE TIME"}
                                </button>

                                {preview && (
                                    <div className="preview-card">
                                        <p className="subtitle">OCR RESULT</p>

                                        <h2>{preview.race_time}</h2>

                                        <div
                                            className="preview-car-details"
                                            style={{
                                                margin: "18px 0",
                                                padding: "14px",
                                                border: "1px solid #343b49",
                                                borderRadius: "8px",
                                                textAlign: "left"
                                            }}
                                        >
                                            <p style={{ margin: "0 0 12px" }}>
                                                <strong>Detected car:</strong>{" "}
                                                {preview.car_name || "Not detected"}
                                            </p>

                                            <p style={{ margin: "8px 0" }}>
                                                <strong>Results screen:</strong>{" "}
                                                <span style={{
                                                    color: preview.validation?.results_screen
                                                        ? "#35c98a" : "#ff626b"
                                                }}>
                                                    {preview.validation?.results_screen
                                                        ? "Valid" : "Not verified"}
                                                </span>
                                            </p>

                                            <p style={{ margin: "8px 0" }}>
                                                <strong>Race time consistency:</strong>{" "}
                                                <span style={{
                                                    color: preview.validation?.time_matches
                                                        ? "#35c98a" : "#ff626b"
                                                }}>
                                                    {preview.validation?.time_matches
                                                        ? "Matched" : "Not matched"}
                                                </span>
                                            </p>

                                            <p style={{ margin: "8px 0 0" }}>
                                                <strong>Car detected:</strong>{" "}
                                                <span style={{
                                                    color: preview.validation?.car_detected
                                                        ? "#35c98a" : "#ff626b"
                                                }}>
                                                    {preview.validation?.car_detected
                                                        ? "Yes" : "No"}
                                                </span>
                                            </p>
                                        </div>

                                        <p>
                                            Review the detected race details before submitting.
                                        </p>

                                        <p className="expiry-text">
                                            Preview expires in 10 minutes.
                                        </p>

                                        <button
                                            onClick={confirmSubmission}
                                            disabled={submitting}
                                        >
                                            {submitting
                                                ? "SUBMITTING..."
                                                : "CONFIRM SUBMISSION"}
                                        </button>

                                        <button
                                            className="secondary-button"
                                            onClick={() => {
                                                setPreview(null);
                                                setMessage("");
                                            }}
                                            disabled={submitting}
                                        >
                                            CANCEL PREVIEW
                                        </button>
                                    </div>
                                )}
                            </>
                        ) : (
                            <p>No daily events are currently available.</p>
                        )}

                        {message && (
                            <p className="dashboard-message">{message}</p>
                        )}
                    </section>
                            </div>

    <div className="dashboard-right">
                    <section className="leaderboard-card">
                        <div className="leaderboard-heading">
    <div>
        <p className="subtitle">DAILY RANKINGS</p>
        <h2>CURRENT LEADERBOARD</h2>
    </div>

    <div className="leaderboard-heading-right">
        {activeEvent && (
            <div className="compact-countdown">
                <span>ENDS IN</span>

                {remainingTime > 0 ? (
                    <strong>
                        {String(countdownHours).padStart(2, "0")}:
                        {String(countdownMinutes).padStart(2, "0")}:
                        {String(countdownSeconds).padStart(2, "0")}
                    </strong>
                ) : (
                    <strong className="countdown-closed">CLOSED</strong>
                )}
            </div>
        )}

        <span className="live-indicator">
            <span className="live-dot"></span>
            LIVE
        </span>
    </div>
</div>
                        {leaderboardLoading ? (
                            <p className="leaderboard-status">Loading leaderboard...</p>
                        ) : leaderboardError ? (
                            <p className="leaderboard-status leaderboard-error">
                                {leaderboardError}
                            </p>
                        ) : leaderboard.length === 0 ? (
                            <p className="leaderboard-status">
                                No submissions yet. Be the first to race!
                            </p>
                        ) : (
                            <div className="leaderboard-list">
                                <div className="leaderboard-table-header">
                                    <span>RANK</span>
                                    <span>PLAYER</span>
                                    <span>BEST TIME</span>
                                    <span>ATTEMPTS</span>
                                </div>

                                {leaderboard.map((item) => (
                                    <div className="leaderboard-row" key={item.player_id}>
                                        <div className={`leaderboard-rank rank-${item.rank}`}>
                                            #{item.rank}
                                        </div>
                                        <div className="leaderboard-player">
                                            <strong>{item.username}</strong>
                                            <span>UID: {item.game_uid}</span>
                                        </div>
                                        <div className="leaderboard-time">
                                            {item.formatted_time}
                                        </div>
                                        <div className="leaderboard-attempts">
                                            {item.attempts}
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}

                        <p className="leaderboard-footnote">
                            Rankings update automatically every 10 seconds.
                                                </p>
                    </section>
                </div>
            </div>
    </>
) : (
    <section className="race-history-page">
        <p className="subtitle">YOUR RACING RECORD</p>
        <h2>RACE HISTORY</h2>
        <p>Browse previous events and their final rankings.</p>

        <div className="history-selector">
    <label htmlFor="history-event">SELECT EVENT</label>

    <select
        id="history-event"
        value={historyEvent?.id || ""}
        onChange={(e) => {
            if (e.target.value) {
                loadHistoryLeaderboard(Number(e.target.value));
            } else {
                setHistoryEvent(null);
                setHistoryLeaderboard([]);
            }
        }}
    >
        <option value="">Choose a previous event...</option>

        {events
            .filter(event => event.status === "closed")
            .sort((a, b) =>
                new Date(b.starts_at) - new Date(a.starts_at)
            )
            .map(event => (
                <option key={event.id} value={event.id}>
                    {event.track_name} — {new Date(event.starts_at).toLocaleDateString("en-IN")}
                </option>
            ))}
    </select>
</div>

        {historyEvent && (
            <div className="history-leaderboard">
                <div className="history-event-header">
    <div>
        <p className="subtitle">EVENT RESULTS</p>
        <h2>{historyEvent.track_name}</h2>
        <p>{historyEvent.car_name}</p>
    </div>

    <div className="history-event-date">
        {new Date(historyEvent.starts_at).toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric"
        })}
    </div>
</div>

<div className="history-section-title">
    <h3>FINAL LEADERBOARD</h3>
    <span>{historyLeaderboard.length} PLAYERS</span>
</div>

                {historyLoading ? (
                    <p>Loading leaderboard...</p>
                ) : historyLeaderboard.length === 0 ? (
                    <p>No submissions were recorded for this event.</p>
                ) : (
                    <div className="leaderboard-list">
                        <div className="leaderboard-table-header">
                            <span>RANK</span>
                            <span>PLAYER</span>
                            <span>BEST TIME</span>
                            <span>ATTEMPTS</span>
                        </div>

                        {historyLeaderboard.map(item => (
                            <div className="leaderboard-row" key={item.player_id}>
                                <div className={`leaderboard-rank rank-${item.rank}`}>
                                    #{item.rank}
                                </div>
                                <div className="leaderboard-player">
                                    <strong>{item.username}</strong>
                                    <span>UID: {item.game_uid}</span>
                                </div>
                                <div className="leaderboard-time">
                                    {item.formatted_time}
                                </div>
                                <div className="leaderboard-attempts">
                                    {item.attempts}
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        )}
    </section>
)}
</section>

                <footer className="footer-text">
                    ASPHALT CHAMPIONSHIP © 2026
                </footer>
            </main>
        );              
    }

    // LOGIN AND REGISTRATION
    return (
        <main className="auth-page">
            <section className="auth-card">
                <div className="brand">
                    <h1>ASPHALT</h1>
                    <h2>CHAMPIONSHIP</h2>
                    <p>Daily racing competition</p>
                </div>

                <div className="auth-tabs">
                    <button
                        className={!isRegister ? "active" : ""}
                        onClick={() => {
                            setIsRegister(false);
                            setMessage("");
                        }}
                    >
                        LOGIN
                    </button>

                    <button
                        className={isRegister ? "active" : ""}
                        onClick={() => {
                            setIsRegister(true);
                            setMessage("");
                        }}
                    >
                        REGISTER
                    </button>
                </div>

                <form onSubmit={handleSubmit}>
                    {isRegister && (
                        <>
                            <label>Asphalt Username</label>
                            <input
                                name="current_username"
                                placeholder="Enter your in-game username"
                                value={form.current_username}
                                onChange={handleChange}
                                required
                            />

                            <label>Asphalt UID</label>
                            <input
                                name="game_uid"
                                placeholder="Enter your permanent UID"
                                value={form.game_uid}
                                onChange={handleChange}
                                required
                            />
                        </>
                    )}

                    <label>Email Address</label>
                    <input
                        type="email"
                        name="email"
                        placeholder="Enter your email"
                        value={form.email}
                        onChange={handleChange}
                        required
                    />

                    <label>Password</label>
                    <input
                        type="password"
                        name="password"
                        placeholder="Enter your password"
                        value={form.password}
                        onChange={handleChange}
                        required
                        minLength={isRegister ? 8 : undefined}
                    />

                    {message && (
                        <p className="auth-message">{message}</p>
                    )}

                    <button type="submit" disabled={loading}>
                        {loading
                            ? "PLEASE WAIT..."
                            : isRegister
                                ? "CREATE ACCOUNT"
                                : "LOGIN"}
                    </button>
                </form>

                <p className="footer-text">
                    ASPHALT CHAMPIONSHIP © 2026
                </p>
            </section>
        </main>
    );
}
export default App;
