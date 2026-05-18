const uploadForm = document.getElementById("upload-form");
const chatForm = document.getElementById("chat-form");

const chatBox = document.getElementById("chat-box");

const uploadStatus = document.getElementById("upload-status");


// Upload PDF
uploadForm.addEventListener("submit", async (e) => {

    e.preventDefault();

    const formData = new FormData(uploadForm);

    uploadStatus.innerHTML = "Uploading...";

    try {
        const response = await fetch("/upload", {
            method: "POST",
            body: formData
        });

        if (!response.ok) {
            throw new Error("Upload failed");
        }

        const data = await response.json();
        
        // Track the active uploaded filename
        if (data.filename) {
            window.currentUploadedFilename = data.filename;
        }
        
        uploadStatus.innerHTML = `<span style="color: #10b981;">${data.message}</span>`;
    } catch (error) {
        console.error("Upload Error:", error);
        uploadStatus.innerHTML = `<span style="color: red;">Upload failed. Please try again.</span>`;
    }
});


// Chat
chatForm.addEventListener("submit", async (e) => {

    e.preventDefault();

    const questionInput = document.getElementById("question");

    const question = questionInput.value;

    if (question.trim() === "") return;

    // User message
    chatBox.innerHTML += `
        <div class="user-message">
            ${question}
        </div>
    `;

    questionInput.value = "";

    // AI loading
    chatBox.innerHTML += `
        <div class="bot-message thinking" id="loading">
            <div class="dots"><span>.</span><span>.</span><span>.</span></div> 
            AI is thinking...
        </div>
    `;

    chatBox.scrollTop = chatBox.scrollHeight;

    const formData = new FormData();

    formData.append("question", question);
    
    // Pass the active filename to restrict context
    if (window.currentUploadedFilename) {
        formData.append("filename", window.currentUploadedFilename);
    }

    try {
        const response = await fetch("/ask", {
            method: "POST",
            body: formData
        });

        if (!response.ok) {
            throw new Error(`Server returned ${response.status}`);
        }

        const data = await response.json();

        // Remove loading
        const loadingElement = document.getElementById("loading");
        if (loadingElement) loadingElement.remove();

        // AI response
        chatBox.innerHTML += `
            <div class="bot-message">
                ${data.answer}
            </div>
        `;
    } catch (error) {
        console.error("Error asking question:", error);
        const loadingElement = document.getElementById("loading");
        if (loadingElement) loadingElement.remove();
        
        chatBox.innerHTML += `
            <div class="bot-message" style="color: red;">
                Oops! Something went wrong connecting to the AI. Please try again.
            </div>
        `;
    }

    chatBox.scrollTop = chatBox.scrollHeight;
});