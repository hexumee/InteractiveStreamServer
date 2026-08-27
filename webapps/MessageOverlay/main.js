const messagesContainer = document.getElementById('messages');
const sound = document.getElementById('message-sound');

var socket = io('http://127.0.0.1:5000');

socket.on('show_overlay_message', (msg) => {
    const messageElement = document.createElement('div');
    messageElement.classList.add('message');

    const messageText = document.createElement('span');
    messageText.textContent = msg.message;
    messageElement.appendChild(messageText);

    sound.volume = 0.5;
    sound.play();

    messagesContainer.prepend(messageElement);

    setTimeout(() => {
        messageElement.style.opacity = '0';
        setTimeout(() => {
            messageElement.remove();
        }, 1000);
    }, 7000);
});

document.addEventListener("DOMContentLoaded", () => {
    socket.on('connect', function() {
        console.log('Connected to the server');
    });
});
