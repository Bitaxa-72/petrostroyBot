(function() {
    function escapeHtml(text) {
        const div = document.createElement("div");
        div.textContent = text;
        return div.innerHTML;
    }

    function formatBotResponse(text) {
        return escapeHtml(text).replace(/\n/g, "<br>");
    }

    window.ChatStorage = {
        saveMessage(role, text) {
            const history = JSON.parse(localStorage.getItem("chatbotHistory") || "[]");
            history.push({ role, text });
            localStorage.setItem("chatbotHistory", JSON.stringify(history));
        },

        loadChatHistory(container) {
            const history = JSON.parse(localStorage.getItem("chatbotHistory") || "[]");
            history.forEach(msg => {
                const div = document.createElement("div");
                div.classList.add("chat-message", msg.role === "user" ? "user" : "bot");
                if (msg.role === "bot") {
                    div.innerHTML = formatBotResponse(msg.text);
                } else {
                    div.textContent = msg.text;
                }
                container.appendChild(div);
            });
            container.scrollTop = container.scrollHeight;
        },

        clearHistory() {
            localStorage.removeItem("chatbotHistory");
        }
    };
})();
