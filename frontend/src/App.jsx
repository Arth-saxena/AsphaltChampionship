
import { useState, useEffect } from "react";
import api from "./api";
import "./index.css";

function App() {
    const [isRegister, setIsRegister] = useState(false);
    const [loading, setLoading] = useState(false);
    const [message, setMessage] = useState("");

    const [form, setForm] = useState({
        email: "",
        password: "",
        game_uid: "",
        current_username: ""
    });

    const [player, setPlayer] = useState(
        () => JSON.parse(localStorage.getItem("player") || "null")
    );

    const [events, setEvents] = useState([]);
    const [selectedEvent, setSelectedEvent] = useState("");
    const [screenshot, setScreenshot] = useState(null);
    const [preview, setPreview] = useState(null);
    const [submitting, setSubmitting] = useState(false);
    const [leaderboard, setLeaderboard] = useState([]);
    const [leaderboardLoading, setLeaderboardLoading] = useState(false);
    const [leaderboardError, setLeaderboardError] = useState("");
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

    useEffect(() => {
        if (player && token) {
            loadEvents();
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

            if (response.data.length > 0) {
                setSelectedEvent(String(response.data[0].id));
            }
        } catch (error) {
            setMessage(
                error.response?.data?.detail ||
                "Unable to load daily events."
            );
        }
    }
    async function loadAdminLeaderboard(eventId) {
    setAdminLeaderboardLoading(true);
    setAdminLeaderboard(null);

    try {
        const response = await api.get(
            `/leaderboard/${eventId}`,
            { headers: authHeaders() }
        );

        setAdminLeaderboard(response.data);

    } catch (error) {
        setAdminMessage(
            error.response?.data?.detail ||
            "Unable to load event leaderboard."
        );
    } finally {
        setAdminLeaderboardLoading(false);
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
                            {adminLoading
                                ? "CREATING..."
                                : "CREATE DAILY EVENT"}
                        </button>
                    </form>

                    {adminMessage && (
                        <p className="dashboard-message">
                            {adminMessage}
                        </p>
                    )}
                </section>

                
<section className="leaderboard-card">
    <h2>ALL EVENTS</h2>

    {events.length === 0 ? (
        <p>No events created yet.</p>
    ) : (
        events.map(event => (
            <div className="event-details" key={event.id}>
                <h3>{event.track_name}</h3>
                <p><strong>Car:</strong> {event.car_name}</p>
                <p><strong>Opens:</strong> {new Date(event.starts_at).toLocaleString("en-IN")}</p>
                <p><strong>Closes:</strong> {new Date(event.ends_at).toLocaleString("en-IN")}</p>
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
        {adminPlayersLoading ? "LOADING PLAYERS..." : "LOAD REGISTERED PLAYERS"}
    </button>

    {adminPlayers.length > 0 ? (
        adminPlayers.map(player => (
            <div className="event-details" key={player.id}>
                <h3>{player.username}</h3>
                <p>Email: {player.email}</p>
                <p>Game UID: {player.game_uid}</p>
                <p>Submissions: {player.total_submissions}</p>
                <p>Account Type: {player.is_admin ? "Administrator" : "Player"}</p>
            </div>
        ))
    ) : (
        <p>No players loaded yet.</p>
    )}
</section>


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

                    <button className="logout-button" onClick={logout}>
                        LOG OUT
                    </button>
                </header>

                <section className="dashboard-content">
                    <div className="welcome-section">
                        <p className="subtitle">PLAYER DASHBOARD</p>
                        <h2>Welcome, {player.current_username}!</h2>
                        <p>Your daily racing competition starts here.</p>
                    </div>

                    <section className="profile-card">
                        <h3>PLAYER PROFILE</h3>
                        <p><strong>Username:</strong> {player.current_username}</p>
                        <p><strong>Asphalt UID:</strong> {player.game_uid}</p>
                        <p><strong>Email:</strong> {player.email}</p>
                    </section>

                    <section className="submission-card">
                        <p className="subtitle">daily COMPETITION</p>
                        <h2>SUBMIT YOUR RACE</h2>

                        {events.length > 0 ? (
                            <>
                                <label>Select daily Event</label>

                                <select
                                    value={selectedEvent}
                                    onChange={(e) => {
                                        setSelectedEvent(e.target.value);
                                        setPreview(null);
                                    }}
                                >
                                    {events.map((event) => (
                                        <option
                                            key={event.id}
                                            value={event.id}
                                        >
                                            {event.track_name} — {event.car_name}
                                        </option>
                                    ))}
                                </select>

                                {events
                                    .filter(event => String(event.id) === selectedEvent)
                                    .map(event => (
                                        <div className="event-details" key={event.id}>
                                            <p><strong>Track:</strong> {event.track_name}</p>
                                            <p><strong>Car:</strong> {event.car_name}</p>
                                            <p><strong>Status:</strong> {event.status}</p>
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

                    <section className="leaderboard-card">
                        <div className="leaderboard-heading">
                            <div>
                                <p className="subtitle">DAILY RANKINGS</p>
                                <h2>CURRENT LEADERBOARD</h2>
                            </div>
                            <span className="live-indicator">
                                <span className="live-dot"></span>
                                LIVE
                            </span>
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
                            Fastest valid time determines your position.
                        </p>
                    </section>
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
