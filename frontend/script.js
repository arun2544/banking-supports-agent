
const API_URL = "";
// DOM elements
const loginView = document.getElementById("login-view");
const chatView = document.getElementById("chat-view");

const loginForm = document.getElementById("login-form");
const usernameInput = document.getElementById("username");
const passwordInput = document.getElementById("password");
const loginError = document.getElementById("login-error");
const loginBtn = document.getElementById("login-btn");

const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const chatMessages = document.getElementById("chat-messages");
const sendBtn = document.getElementById("send-btn");

const logoutBtn = document.getElementById("logout-btn");
const newChatBtn = document.getElementById("new-chat-btn");
const userLabel = document.getElementById("user-label");

// Authentication session
let token = sessionStorage.getItem("banking_token");
let currentUsername = sessionStorage.getItem("banking_username");

// Conversation session
let sessionId = sessionStorage.getItem("banking_session_id");

// ========================================
// API RESPONSE HANDLING
// ========================================

async function parseResponse(response) {
    const contentType = response.headers.get("content-type") || "";

    if (!contentType.includes("application/json")) {
        const responseText = await response.text();

        throw new Error(
            `Expected JSON but received ${contentType || "unknown content type"}. ` +
            `Check API URL and endpoint. Response: ${responseText.slice(0, 150)}`
        );
    }

    return await response.json();
}


// ========================================
// SESSION ID
// ========================================

function createSessionId() {
    if (window.crypto && crypto.randomUUID) {
        return crypto.randomUUID();
    }

    return (
        "session-" +
        Date.now() +
        "-" +
        Math.random().toString(36).substring(2, 12)
    );
}

function startNewSession() {
    sessionId = createSessionId();

    sessionStorage.setItem(
        "banking_session_id",
        sessionId
    );
}


// ========================================
// WELCOME SCREEN
// ========================================

function getWelcomeHTML() {
    return `
        <div class="welcome-message">
            <div class="welcome-icon">✦</div>

            <h2>Hello! How can I help you?</h2>

            <p>
                Ask me about your accounts, balances,
                transactions, credit cards, or banking policies.
            </p>

            <div class="suggestions">

                <button
                    class="suggestion-btn"
                    data-message="Show my accounts"
                    type="button"
                >
                    Show my accounts
                </button>

                <button
                    class="suggestion-btn"
                    data-message="Show my recent transactions"
                    type="button"
                >
                    Recent transactions
                </button>

                <button
                    class="suggestion-btn"
                    data-message="Show my credit card information"
                    type="button"
                >
                    Credit card details
                </button>

                <button
                    class="suggestion-btn"
                    data-message="What are your banking support hours?"
                    type="button"
                >
                    Support hours
                </button>

            </div>
        </div>
    `;
}

function showWelcomeScreen() {
    chatMessages.innerHTML = getWelcomeHTML();
    chatMessages.scrollTop = 0;
}


// ========================================
// MARKDOWN RENDERING
// ========================================

function renderMessageContent(
    element,
    text,
    isAssistant = false
) {
    if (
        isAssistant &&
        window.marked &&
        window.DOMPurify
    ) {
        const html = marked.parse(text);
        element.innerHTML = DOMPurify.sanitize(html);
    } else {
        element.textContent = text;
    }
}


// ========================================
// VIEW MANAGEMENT
// ========================================

function showLogin() {
    loginView.classList.remove("hidden");
    chatView.classList.add("hidden");
}

function showChat() {
    loginView.classList.add("hidden");
    chatView.classList.remove("hidden");

    userLabel.textContent = currentUsername || "User";
    chatInput.focus();
}


// ========================================
// LOGIN
// ========================================

loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    loginError.textContent = "";

    loginBtn.disabled = true;
    loginBtn.textContent = "Signing in...";

    const username = usernameInput.value.trim();
    const password = passwordInput.value;

    try {
        const response = await fetch(`${API_URL}/login`, {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                username: username,
                password: password
            })
        });

        const data = await parseResponse(response);

        if (!response.ok) {
            throw new Error(data.detail || "Login failed");
        }

        if (!data.access_token) {
            throw new Error("Authentication token missing from response");
        }

        // Store authentication information
        token = data.access_token;
        currentUsername = username;

        sessionStorage.setItem("banking_token", token);
        sessionStorage.setItem("banking_username", currentUsername);

        // Start a fresh conversation
        startNewSession();

        // Clear password
        passwordInput.value = "";
        loginForm.reset();

        // Show welcome screen
        showWelcomeScreen();
        showChat();

    } catch (error) {
        console.error("Login error:", error);

        loginError.textContent = error.message.includes("Failed to fetch")
            ? "Cannot connect to the backend. Check that FastAPI is running on port 8001."
            : error.message;

    } finally {
        loginBtn.disabled = false;
        loginBtn.textContent = "Sign in";
    }
});


// ========================================
// ADD MESSAGE TO CHAT
// ========================================

function addMessage(text, sender) {
    const messageDiv = document.createElement("div");

    messageDiv.className = `message ${sender}`;

    const contentDiv = document.createElement("div");

    contentDiv.className = "message-content";

    renderMessageContent(
        contentDiv,
        text,
        sender === "assistant"
    );

    messageDiv.appendChild(contentDiv);
    chatMessages.appendChild(messageDiv);

    chatMessages.scrollTop = chatMessages.scrollHeight;

    return messageDiv;
}


// ========================================
// SEND CHAT MESSAGE
// ========================================

async function sendMessage(message) {
    if (!token) {
        logout();
        return;
    }

    if (!sessionId) {
        startNewSession();
    }

    // Remove welcome screen
    const welcomeScreen = chatMessages.querySelector(
        ".welcome-message"
    );

    if (welcomeScreen) {
        welcomeScreen.remove();
    }

    // Display user message
    addMessage(message, "user");

    chatInput.value = "";

    sendBtn.disabled = true;
    sendBtn.textContent = "...";

    const loadingMessage = addMessage(
        "Thinking...",
        "assistant"
    );

    try {
        const response = await fetch(`${API_URL}/chat`, {
            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },

            body: JSON.stringify({
                message: message,
                session_id: sessionId
            })
        });

        const data = await parseResponse(response);

        if (response.status === 401) {
            throw new Error("SESSION_EXPIRED");
        }

        if (!response.ok) {
            throw new Error(
                data.detail || "Unable to get response"
            );
        }

        renderMessageContent(
            loadingMessage.querySelector(".message-content"),
            data.answer,
            true
        );

        chatMessages.scrollTop = chatMessages.scrollHeight;

    } catch (error) {
        console.error("Chat error:", error);

        if (error.message === "SESSION_EXPIRED") {
            logout();

            loginError.textContent =
                "Your session has expired. Please log in again.";

            return;
        }

        loadingMessage.querySelector(
            ".message-content"
        ).textContent = error.message.includes("Failed to fetch")
            ? "Cannot connect to the backend. Check your connection."
            : "Sorry, something went wrong. Please try again.";

    } finally {
        sendBtn.disabled = false;
        sendBtn.textContent = "Send";

        chatInput.focus();
    }
}


// ========================================
// CHAT FORM
// ========================================

chatForm.addEventListener("submit", (event) => {
    event.preventDefault();

    const message = chatInput.value.trim();

    if (!message) {
        return;
    }

    sendMessage(message);
});


// ========================================
// SUGGESTED QUESTIONS
// ========================================

chatMessages.addEventListener("click", (event) => {
    const button = event.target.closest(".suggestion-btn");

    if (!button) {
        return;
    }

    const message = button.dataset.message;

    if (message) {
        sendMessage(message);
    }
});


// ========================================
// NEW CHAT
// ========================================

newChatBtn.addEventListener("click", () => {
    if (!token) {
        logout();
        return;
    }

    // Create a new isolated memory session
    startNewSession();

    // Reset UI
    showWelcomeScreen();

    chatInput.value = "";
    chatInput.focus();
});


// ========================================
// LOGOUT
// ========================================

function logout() {
    token = null;
    currentUsername = null;
    sessionId = null;

    sessionStorage.removeItem("banking_token");
    sessionStorage.removeItem("banking_username");
    sessionStorage.removeItem("banking_session_id");

    chatMessages.innerHTML = "";

    chatInput.value = "";
    passwordInput.value = "";
    loginError.textContent = "";

    showLogin();
}

logoutBtn.addEventListener("click", logout);


// ========================================
// INITIALIZE APPLICATION
// ========================================

if (token && currentUsername) {
    if (!sessionId) {
        startNewSession();
    }

    showChat();

} else {
    showLogin();
}
