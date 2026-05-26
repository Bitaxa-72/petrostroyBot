    (function() {
    function initChatbotAI() {
        const chatMessages = document.getElementById("chatMessages");

        if (!chatMessages) {
            console.error('Chatbot AI: chatMessages не найден');
            return;
        }

        const API_URL = "https://spbssk.space/ask";

        let chatId = localStorage.getItem("chatbotChatId");
        if (!chatId) {
            chatId = crypto.randomUUID();
            localStorage.setItem("chatbotChatId", chatId);
        }

        let isBotResponding = false;

        function createLoadingMessage() {
            let botMessage = document.createElement("div");
            botMessage.classList.add("chat-message", "bot");

            let botText = document.createElement("span");
            botText.classList.add("bot-text");

            let loadingDots = document.createElement("div");
            loadingDots.classList.add("loading-dots");
            loadingDots.innerHTML = `<span></span><span></span><span></span>`;

            botMessage.appendChild(botText);
            botMessage.appendChild(loadingDots);
            chatMessages.appendChild(botMessage);
            chatMessages.scrollTop = chatMessages.scrollHeight;

            return botMessage;
        }

        function escapeHtml(text) {
            const div = document.createElement("div");
            div.textContent = text;
            return div.innerHTML;
        }

        function formatBotResponse(text) {
            return escapeHtml(text).replace(/\n/g, "<br>");
        }

        function extractOpenUrlCommand(text) {
            const result = {
                text: String(text || ""),
                url: null
            };

            const match = result.text.match(/^\s*OPEN_URL:\s*(https?:\/\/[^\s<>"']+)\s*$/mi);
            if (!match) return result;

            try {
                const parsedUrl = new URL(match[1]);
                const allowedHost = parsedUrl.hostname === "spbssk.ru" || parsedUrl.hostname === "www.spbssk.ru";
                const allowedProtocol = parsedUrl.protocol === "https:";

                if (allowedHost && allowedProtocol) {
                    result.url = parsedUrl.href;
                    result.text = result.text.replace(match[0], "").trim();
                }
            } catch (e) {
                result.url = null;
            }

            if (!result.text) {
                result.text = "Открываю страницу.";
            }

            return result;
        }

        function turnDotsIntoText(botMessageElement, responseText) {
            if (!botMessageElement) return;

            let dots = botMessageElement.querySelector(".loading-dots");
            if (dots) dots.remove();

            let botText = botMessageElement.querySelector(".bot-text");
            if (!botText) {
                botText = document.createElement("span");
                botText.classList.add("bot-text");
                botMessageElement.appendChild(botText);
            }

            botText.style.opacity = 0;
            botText.innerHTML = formatBotResponse(responseText);

            requestAnimationFrame(() => {
                botText.style.transition = "opacity 0.4s ease";
                botText.style.opacity = 1;
            });

            chatMessages.scrollTop = chatMessages.scrollHeight;
        }

        function openRequestedPage(url) {
            if (!url) return;

            setTimeout(() => {
                window.location.assign(url);
            }, 600);
        }

        window.askBot = function (userMessage) {
            if (isBotResponding) return;
            isBotResponding = true;

            let botLoadingMessage = createLoadingMessage();

            fetch(API_URL, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: userMessage,
                    chat_id: chatId
                })
            })
            .then(response => response.json())
            .then(data => {
                setTimeout(() => {
                    const botResponse = extractOpenUrlCommand(data.response);
                    turnDotsIntoText(botLoadingMessage, botResponse.text);
                    if (typeof ChatStorage !== 'undefined') {
                        ChatStorage.saveMessage("bot", botResponse.text);
                    }
                    isBotResponding = false;
                    openRequestedPage(botResponse.url);
                }, 800);
            })
            .catch(error => {
                console.error("Ошибка:", error);
                setTimeout(() => {
                    const fallback = "Ошибка сервера. Попробуйте позже.";
                    turnDotsIntoText(botLoadingMessage, fallback);
                    isBotResponding = false;
                }, 800);
            });
        };

        console.log('Chatbot AI: инициализирован');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initChatbotAI);
    } else {
        initChatbotAI();
    }
})();
