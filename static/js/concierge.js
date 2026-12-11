/**
 * AVP PALACE HOTEL MANAGEMENT SYSTEM
 * Gemini AI Concierge Widget Controller
 */

document.addEventListener('DOMContentLoaded', function () {
    const messagesEl = document.getElementById('conciergeMessages');
    const formEl = document.getElementById('conciergeForm');
    const inputEl = document.getElementById('conciergeInput');
    const sendBtn = document.getElementById('conciergeSendBtn');
    const resetBtn = document.getElementById('conciergeResetBtn');
    const quickBtns = document.querySelectorAll('.concierge-quick-prompt');

    if (!messagesEl || !formEl || !inputEl) {
        return;
    }

    const chatUrl = formEl.dataset.chatUrl;
    const resetUrl = formEl.dataset.resetUrl;

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    function scrollToBottom() {
        messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function appendMessage(role, text, rooms) {
        const wrapper = document.createElement('div');
        wrapper.className = role === 'user'
            ? 'd-flex justify-content-end mb-3'
            : 'd-flex flex-column align-items-start mb-3';

        const bubble = document.createElement('div');
        bubble.className = role === 'user'
            ? 'concierge-bubble concierge-bubble-user'
            : 'concierge-bubble concierge-bubble-bot';
        bubble.textContent = text;
        wrapper.appendChild(bubble);

        if (Array.isArray(rooms) && rooms.length > 0) {
            const cardsWrap = document.createElement('div');
            cardsWrap.className = 'w-100 mt-2 d-flex flex-column gap-2';

            rooms.forEach(function (room) {
                const card = document.createElement('div');
                card.className = 'concierge-room-card p-2 rounded-3 border bg-white shadow-sm';

                const topRow = document.createElement('div');
                topRow.className = 'd-flex justify-content-between align-items-center mb-1';

                const title = document.createElement('strong');
                title.className = 'small text-navy';
                title.textContent = `Room ${room.room_number} • ${room.room_type}`;

                const price = document.createElement('span');
                price.className = 'badge bg-warning-subtle text-dark border border-warning';
                price.textContent = `₹${Number(room.price_per_night).toLocaleString('en-IN')}/night`;

                topRow.appendChild(title);
                topRow.appendChild(price);

                const meta = document.createElement('div');
                meta.className = 'text-muted mb-2';
                meta.style.fontSize = '0.78rem';
                meta.textContent = `${room.num_nights} night(s) • Est. ₹${Number(room.estimated_total).toLocaleString('en-IN')} • Max ${room.capacity} guests`;

                const link = document.createElement('a');
                link.href = room.booking_url || '#';
                link.className = 'btn btn-gold btn-sm w-100 py-1';
                link.textContent = 'Reserve This Room';

                card.appendChild(topRow);
                card.appendChild(meta);
                card.appendChild(link);
                cardsWrap.appendChild(card);
            });

            wrapper.appendChild(cardsWrap);
        }

        messagesEl.appendChild(wrapper);
        scrollToBottom();
    }

    function appendTypingIndicator() {
        const indicator = document.createElement('div');
        indicator.id = 'conciergeTyping';
        indicator.className = 'd-flex align-items-center gap-2 text-muted small mb-3';

        const spinner = document.createElement('span');
        spinner.className = 'spinner-border spinner-border-sm text-warning';
        spinner.setAttribute('role', 'status');

        const label = document.createElement('span');
        label.textContent = 'Concierge is checking availability...';

        indicator.appendChild(spinner);
        indicator.appendChild(label);
        messagesEl.appendChild(indicator);
        scrollToBottom();
    }

    function removeTypingIndicator() {
        const existing = document.getElementById('conciergeTyping');
        if (existing) {
            existing.remove();
        }
    }

    function setBusy(busy) {
        inputEl.disabled = busy;
        sendBtn.disabled = busy;
    }

    async function sendMessage(text) {
        const trimmed = (text || '').trim();
        if (!trimmed) {
            return;
        }

        appendMessage('user', trimmed);
        inputEl.value = '';
        setBusy(true);
        appendTypingIndicator();

        try {
            const csrfToken = getCsrfToken();
            const headers = { 'Content-Type': 'application/json' };
            if (csrfToken) {
                headers['X-CSRFToken'] = csrfToken;
            }
            const response = await fetch(chatUrl, {
                method: 'POST',
                headers: headers,
                body: JSON.stringify({ message: trimmed }),
            });
            const data = await response.json();
            removeTypingIndicator();

            const replyText = data.reply || data.error || 'Unable to process your request right now.';
            appendMessage('assistant', replyText, data.rooms || []);
        } catch (err) {
            removeTypingIndicator();
            appendMessage('assistant', 'Network error while reaching the AI Concierge. Please try again.');
        } finally {
            setBusy(false);
            inputEl.focus();
        }
    }

    formEl.addEventListener('submit', function (e) {
        e.preventDefault();
        sendMessage(inputEl.value);
    });

    quickBtns.forEach(function (btn) {
        btn.addEventListener('click', function () {
            const promptText = btn.getAttribute('data-prompt') || btn.textContent;
            sendMessage(promptText);
        });
    });

    if (resetBtn && resetUrl) {
        resetBtn.addEventListener('click', async function () {
            try {
                const csrfToken = getCsrfToken();
                const headers = csrfToken ? { 'X-CSRFToken': csrfToken } : {};
                await fetch(resetUrl, { method: 'POST', headers: headers });
            } catch (err) {
                // Ignore network errors on reset and clear local transcript
            }
            messagesEl.innerHTML = '';
            appendMessage(
                'assistant',
                'Welcome to AVP Palace! Ask me to find available rooms for your dates, compare room tiers, or explore our dining menu.'
            );
        });
    }
});
