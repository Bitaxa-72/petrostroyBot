(function() {
    function initChatbot() {
        const input = document.querySelector('.chatbot-input');
        const chatWindow = document.getElementById('chatWindow');
        const chatMessages = document.getElementById('chatMessages');
        const chatBack = document.getElementById('chatBack');
        const chatSend = document.getElementById('chatSend');
        const chatBar = document.querySelector('.chatbot-bar');
        const body = document.body;

        if (!input || !chatMessages) {
            console.error('Chatbot: элементы не найдены');
            return;
        }

        if (typeof ChatStorage !== 'undefined') {
            ChatStorage.loadChatHistory(chatMessages);
        }

        function openChat() {
            if (!body.classList.contains('expanded')) {
                body.classList.add('expanded');
            }
        }

        function closeChat() {
            body.classList.remove('expanded');
            input.blur();
        }

        input.addEventListener('focus', openChat);

        if (chatBar) {
            chatBar.addEventListener('click', () => {
                openChat();
                input.focus();
            });
        }

        function handleOutsideClick(e) {
            if (!body.classList.contains('expanded')) {
                return;
            }

            const target = e.target;
            const isInsideMessages = chatMessages.contains(target);
            const isInsideBar = chatBar && chatBar.contains(target);

            if (!isInsideMessages && !isInsideBar) {
                closeChat();
            }
        }

        document.addEventListener('mousedown', handleOutsideClick);
        document.addEventListener('touchstart', handleOutsideClick, { passive: true });

        function sendMessage() {
            if (input.value.trim() === '') return;

            openChat();

            const message = input.value.trim();
            input.value = '';

            const msg = document.createElement('div');
            msg.classList.add('chat-message', 'user');
            msg.textContent = message;

            chatMessages.appendChild(msg);
            chatMessages.scrollTop = chatMessages.scrollHeight;

            if (typeof ChatStorage !== 'undefined') {
                ChatStorage.saveMessage("user", message);
            }

            if (typeof askBot === 'function') {
                askBot(message);
            }
        }

        input.addEventListener('keydown', e => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });

        if (chatSend) {
            chatSend.addEventListener('click', e => {
                e.stopPropagation();
                sendMessage();
            });
        }

        if (chatBack) {
            chatBack.addEventListener('click', e => {
                e.stopPropagation();
                closeChat();
            });
        }

        function escapeHtml(text) {
            const div = document.createElement("div");
            div.textContent = text;
            return div.innerHTML;
        }

        function formatBotResponse(text) {
            return escapeHtml(text).replace(/\n/g, "<br>");
        }

        window.displayBotResponse = function(text) {
            const msg = document.createElement('div');
            msg.classList.add('chat-message', 'bot');
            msg.innerHTML = formatBotResponse(text);
            chatMessages.appendChild(msg);
            chatMessages.scrollTop = chatMessages.scrollHeight;

            if (typeof ChatStorage !== 'undefined') {
                ChatStorage.saveMessage("bot", text);
            }
        };

        console.log('Chatbot: инициализирован');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initChatbot);
    } else {
        initChatbot();
    }
})();