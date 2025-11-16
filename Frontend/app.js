document.addEventListener('DOMContentLoaded', () => {
    const uploadForm = document.getElementById('upload-form');
    const uploadStatus = document.getElementById('upload-status');
    const chatSection = document.getElementById('chat-section');
    const chatForm = document.getElementById('chat-form');
    const chatInput = document.getElementById('chat-input');
    const chatMessages = document.getElementById('chat-messages');

    // Make sure this matches the port your FastAPI server is running on
    const API_URL = 'http://127.0.0.1:8000';
    let currentTopicId = null;
    

    // --- 1. Handle PDF Upload ---
    uploadForm.addEventListener('submit', async (e) => {
    console.log("1. Upload button CLICKED!"); // <-- LOG 1
    e.preventDefault();
    
    const fileInput = document.getElementById('pdf-file');
    if (!fileInput.files.length) {
        uploadStatus.textContent = 'Please select a PDF file.';
        return;
    }

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);

    uploadStatus.textContent = 'Uploading and processing... This may take a moment.';
    
    try {
        console.log("2. Sending request to backend at:", API_URL); // <-- LOG 2
        
        const response = await fetch(`${API_URL}/upload`, {
            method: 'POST',
            body: formData,
        });

        console.log("3. Backend response RECEIVED."); // <-- LOG 3 (Yeh nahin dikhega)

        if (!response.ok) {
            throw new Error(`Server error: ${response.statusText}`);
        }

        const data = await response.json();
        console.log("4. JSON data parsed:", data); // <-- LOG 4
        currentTopicId = data.topicId;

        uploadStatus.textContent = `✅ ${data.message}`;
        chatSection.classList.remove('hidden');
        addMessage('ai', 'PDF processed! You can now ask questions about it.');

    } catch (error) {
        // YAHIN PAR ERROR AA RAHA HAI
        console.error("!!! FETCH FAILED (CORS ERROR) !!!", error); // <-- LOG 5
        uploadStatus.textContent = `❌ Upload failed: ${error.message}. Check console for CORS error.`;
    }
});

    // --- 2. Handle Chat ---
    chatForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const query = chatInput.value.trim();
        if (!query || !currentTopicId) return;

        // Add user message to UI
        addMessage('user', query);
        chatInput.value = ''; // Clear input

        // Add a "typing" indicator
        const typingIndicatorId = 'typing-' + Date.now();
        addMessage('ai', 'Thinking...', typingIndicatorId);

        try {
            const response = await fetch(`${API_URL}/chat`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    topicId: currentTopicId,
                    query: query,
                }),
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Server error');
            }

            const data = await response.json(); // { answer: "...", image_url: "..." }
            
            // Remove typing indicator
            const typingIndicator = document.getElementById(typingIndicatorId);
            if (typingIndicator) {
                typingIndicator.remove();
            }
            
            // Add the final AI message with image
            addMessage('ai', data.answer, null, data.image_url);

        } catch (error) {
            console.error('Chat failed:', error);
            // Replace typing indicator with error
            const typingIndicator = document.getElementById(typingIndicatorId);
            if (typingIndicator) {
                typingIndicator.textContent = `Error: ${error.message}`;
            } else {
                addMessage('ai', `Error: ${error.message}`);
            }
        }
    });

    // --- Helper Function to Add Messages to UI ---
    function addMessage(sender, text, id = null, imageUrl = null) {
        const messageElement = document.createElement('div');
        messageElement.classList.add('message', sender);
        if (id) {
            messageElement.id = id;
        }

        // Use innerText to prevent XSS (HTML injection)
        // Then, replace newlines with <br> for formatting
        const textElement = document.createElement('div');
        textElement.innerText = text;
        textElement.innerHTML = textElement.innerHTML.replace(/\n/g, '<br>');
        messageElement.appendChild(textElement);

        // Add image if URL is provided
        if (imageUrl) {
            const imgElement = document.createElement('img');
            imgElement.src = imageUrl;
            imgElement.alt = 'Relevant Diagram';
            messageElement.appendChild(imgElement);
        }
        
        chatMessages.appendChild(messageElement);
        chatMessages.scrollTop = chatMessages.scrollHeight; // Auto-scroll
    }
});