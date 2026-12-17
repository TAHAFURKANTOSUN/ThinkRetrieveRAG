const API_BASE = "";


/* ============================================================
   ELEMENTS
   ============================================================ */

const fileInput =
    document.getElementById("fileInput");

const selectButton =
    document.getElementById("selectButton");

const dropZone =
    document.getElementById("dropZone");

const selectedFiles =
    document.getElementById("selectedFiles");

const fileList =
    document.getElementById("fileList");

const clearFiles =
    document.getElementById("clearFiles");

const startUpload =
    document.getElementById("startUpload");

const uploadButton =
    document.getElementById("uploadButton");

const refreshButton =
    document.getElementById("refreshButton");

const documentTable =
    document.getElementById("documentTable");

const documentCount =
    document.getElementById("documentCount");

const systemStatus =
    document.getElementById("systemStatus");

const toast =
    document.getElementById("toast");


let files = [];


/* ============================================================
   TOAST
   ============================================================ */

function showToast(message) {

    toast.textContent = message;

    toast.classList.add("show");

    setTimeout(() => {

        toast.classList.remove("show");

    }, 3000);
}


/* ============================================================
   NAVIGATION
   ============================================================ */

document
    .querySelectorAll(".nav-item")
    .forEach(button => {

        button.addEventListener(
            "click",
            () => {

                const page =
                    button.dataset.page;

                switchPage(page);

            }
        );

    });


function switchPage(page) {

    document
        .querySelectorAll(".nav-item")
        .forEach(button => {

            button.classList.toggle(
                "active",
                button.dataset.page === page
            );

        });


    document
        .querySelectorAll(".page")
        .forEach(pageElement => {

            pageElement.classList.remove(
                "active"
            );

        });


    if (page === "chat") {

        document
            .getElementById("chatPage")
            .classList.add("active");

        document.getElementById(
            "pageTitle"
        ).textContent = "Chat";

        document.getElementById(
            "pageDescription"
        ).textContent =
            "Ask questions about your uploaded documents.";

        refreshChatWarning();

        const input =
            document.getElementById("chatInput");

        if (input) {
            input.focus();
        }

    }


    if (page === "documents") {

        document
            .getElementById("documentsPage")
            .classList.add("active");

        document.getElementById(
            "pageTitle"
        ).textContent = "Documents";

        document.getElementById(
            "pageDescription"
        ).textContent =
            "Manage documents in the RAG system.";

    }


    if (page === "upload") {

        document
            .getElementById("uploadPage")
            .classList.add("active");

        document.getElementById(
            "pageTitle"
        ).textContent =
            "Upload Documents";

        document.getElementById(
            "pageDescription"
        ).textContent =
            "Add new documents to the RAG system.";

    }


    if (page === "memory") {

        document
            .getElementById("memoryPage")
            .classList.add("active");

        document.getElementById(
            "pageTitle"
        ).textContent = "Example Memory";

        document.getElementById(
            "pageDescription"
        ).textContent =
            "Manage the question and answer examples used to refine draft answers.";

        loadMemory();

    }

}


/* ============================================================
   UPLOAD BUTTON
   ============================================================ */

uploadButton.addEventListener(
    "click",
    () => {

        switchPage("upload");

    }
);


selectButton.addEventListener(
    "click",
    () => {

        fileInput.click();

    }
);


fileInput.addEventListener(
    "change",
    event => {

        addFiles(
            Array.from(event.target.files)
        );

    }
);


/* ============================================================
   DRAG & DROP
   ============================================================ */

[
    "dragenter",
    "dragover"
].forEach(eventName => {

    dropZone.addEventListener(
        eventName,
        event => {

            event.preventDefault();

            dropZone.classList.add(
                "dragover"
            );

        }
    );

});


[
    "dragleave",
    "drop"
].forEach(eventName => {

    dropZone.addEventListener(
        eventName,
        event => {

            event.preventDefault();

            dropZone.classList.remove(
                "dragover"
            );

        }
    );

});


dropZone.addEventListener(
    "drop",
    event => {

        const droppedFiles =
            Array.from(
                event.dataTransfer.files
            );

        addFiles(droppedFiles);

    }
);


/* ============================================================
   ADD FILES
   ============================================================ */

function addFiles(newFiles) {

    for (const file of newFiles) {

        const allowed = [
            "application/pdf",
            "text/plain",

            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",

            "text/markdown"
        ];


        const extension =
            file.name
                .split(".")
                .pop()
                .toLowerCase();


        // Backend (main.py) ile ayni liste. ".doc" kabul edilip
        // sunucuda reddediliyordu.
        const allowedExtensions = [
            "pdf",
            "txt",
            "md",
            "docx"
        ];


        if (
            !allowed.includes(file.type)
            &&
            !allowedExtensions.includes(extension)
        ) {

            showToast(
                `${file.name}: unsupported file format`
            );

            continue;
        }


        const exists =
            files.some(
                existing =>
                    existing.name === file.name
                    &&
                    existing.size === file.size
            );


        if (!exists) {

            files.push(file);

        }

    }


    renderFiles();

}


/* ============================================================
   RENDER FILES
   ============================================================ */

function renderFiles() {

    selectedFiles.innerHTML = "";


    if (files.length === 0) {

        fileList.classList.add(
            "hidden"
        );

        return;

    }


    fileList.classList.remove(
        "hidden"
    );


    files.forEach(
        (file, index) => {

            const element =
                document.createElement(
                    "div"
                );

            element.className =
                "file-item";


            element.innerHTML = `

                <div class="file-icon">
                    📄
                </div>

                <div class="file-info">

                    <div class="file-name">
                        ${escapeHtml(file.name)}
                    </div>

                    <div class="file-size">
                        ${formatBytes(file.size)}
                    </div>

                </div>

                <button
                    class="remove-file"
                    data-index="${index}"
                >
                    ×
                </button>

            `;


            selectedFiles.appendChild(
                element
            );

        }
    );


    document
        .querySelectorAll(".remove-file")
        .forEach(button => {

            button.addEventListener(
                "click",
                () => {

                    const index =
                        Number(
                            button.dataset.index
                        );

                    files.splice(
                        index,
                        1
                    );

                    renderFiles();

                }
            );

        });

}


/* ============================================================
   CLEAR
   ============================================================ */

clearFiles.addEventListener(
    "click",
    () => {

        files = [];

        fileInput.value = "";

        renderFiles();

    }
);


/* ============================================================
   UPLOAD
   ============================================================ */

startUpload.addEventListener(
    "click",
    async () => {

        if (files.length === 0) {

            showToast(
                "Select a document first."
            );

            return;

        }


        startUpload.disabled = true;

        startUpload.textContent =
            "Processing documents...";


        try {

            for (const file of files) {

                await uploadFile(file);

            }


            showToast(
                "Documents processed successfully."
            );


            files = [];

            fileInput.value = "";

            renderFiles();

            await loadDocuments();

            await refreshChatWarning();

            switchPage("documents");

        }
        catch (error) {

            console.error(error);

            // Sunucu 409 (zaten yuklu) / 413 (cok buyuk) gibi
            // anlamli bir sebep dondurduyse onu goster.
            showToast(
                error.message ||
                "Could not upload documents."
            );

        }
        finally {

            startUpload.disabled = false;

            startUpload.innerHTML =
                "⬆ Process Documents";

        }

    }
);


/* ============================================================
   UPLOAD SINGLE FILE
   ============================================================ */

async function uploadFile(file) {

    const formData =
        new FormData();

    formData.append(
        "file",
        file
    );


    const response =
        await fetch(
            `${API_BASE}/api/v1/documents/upload`,
            {
                method: "POST",
                body: formData
            }
        );


    if (!response.ok) {

        const text =
            await response.text();

        let detail = text;

        try {
            detail = JSON.parse(text).detail || text;
        }
        catch {
            // duz metin
        }

        throw new Error(
            `${file.name}: ${String(detail).slice(0, 200)}`
        );

    }


    return response.json();

}


/* ============================================================
   LOAD DOCUMENTS
   ============================================================ */

async function loadDocuments() {

    try {

        const response =
            await fetch(
                `${API_BASE}/api/v1/documents`
            );


        if (!response.ok) {

            throw new Error(
                "Document API error"
            );

        }


        const data =
            await response.json();


        renderDocuments(
            data.documents || []
        );

    }
    catch (error) {

        console.error(error);

    }

}


/* ============================================================
   RENDER DOCUMENTS
   ============================================================ */

function renderDocuments(documents) {

    documentCount.textContent =
        documents.length;


    documentTable.innerHTML = "";


    if (documents.length === 0) {

        documentTable.innerHTML = `

            <tr>

                <td
                    colspan="5"
                    class="empty"
                >
                    No documents uploaded yet.
                </td>

            </tr>

        `;

        return;

    }


    documents.forEach(
        item => {

            const row =
                globalThis.document.createElement(
                    "tr"
                );


            row.innerHTML = `

                <td>

                    <strong>
                        ${escapeHtml(
                            item.name
                        )}
                    </strong>

                </td>

                <td>
                    ${escapeHtml(
                        item.type || "-"
                    )}
                </td>

                <td>
                    ${formatBytes(
                        item.size || 0
                    )}
                </td>

                <td>

                    <span
                        class="badge badge-success"
                    >
                        Ready
                    </span>

                </td>

                <td>

                    <button
                        class="text-button"
                        onclick="deleteDocument('${item.id}')"
                    >
                        Delete
                    </button>

                </td>

            `;


            documentTable.appendChild(
                row
            );

        }
    );

}


/* ============================================================
   DELETE
   ============================================================ */

async function deleteDocument(id) {

    if (
        !confirm(
            "Delete this document?"
        )
    ) {

        return;

    }


    try {

        const response =
            await fetch(
                `${API_BASE}/api/v1/documents/${id}`,
                {
                    method: "DELETE"
                }
            );


        if (!response.ok) {

            throw new Error(
                "Delete failed"
            );

        }


        showToast(
            "Document deleted."
        );


        await loadDocuments();

    }
    catch (error) {

        console.error(error);

        showToast(
            "Could not delete the document."
        );

    }

}
/* ============================================================
   HEALTH CHECK
   ============================================================ */

async function checkHealth() {

    try {

        const response =
            await fetch(
                `${API_BASE}/health`
            );


        if (response.ok) {

            systemStatus.textContent =
                "System online";

        }
        else {

            systemStatus.textContent =
                "Server error";

        }

    }
    catch {

        systemStatus.textContent =
            "Server unavailable";

    }

}


/* ============================================================
   HELPERS
   ============================================================ */

function formatBytes(bytes) {

    if (bytes === 0) {

        return "0 B";

    }


    const units = [
        "B",
        "KB",
        "MB",
        "GB"
    ];


    const index =
        Math.floor(
            Math.log(bytes)
            /
            Math.log(1024)
        );


    return (
        parseFloat(
            (
                bytes
                /
                Math.pow(1024, index)
            ).toFixed(2)
        )
        +
        " "
        +
        units[index]
    );

}


function escapeHtml(value) {

    return String(value)

        .replaceAll(
            "&",
            "&amp;"
        )

        .replaceAll(
            "<",
            "&lt;"
        )

        .replaceAll(
            ">",
            "&gt;"
        )

        .replaceAll(
            '"',
            "&quot;"
        )

        .replaceAll(
            "'",
            "&#039;"
        );

}


/* ============================================================
   INITIALIZATION
   ============================================================ */

document.addEventListener(
    "DOMContentLoaded",
    async () => {

        setupChat();

        setupMemory();

        await checkHealth();

        await loadDocuments();

        await refreshChatWarning();

    }
);

/* ============================================================
   CHAT
   ============================================================ */

let chatBusy = false;
let chatAbort = null;
let indexEmpty = false;


function chatElements() {

    return {

        list:
            document.getElementById("chatMessages"),

        empty:
            document.getElementById("chatEmpty"),

        input:
            document.getElementById("chatInput"),

        send:
            document.getElementById("chatSend"),

        clear:
            document.getElementById("chatClear"),

        topK:
            document.getElementById("topK"),

        warning:
            document.getElementById("chatWarning"),

    };
}


/* ------------------------------------------------------------
   Index bos mu?
   ------------------------------------------------------------ */

async function refreshChatWarning() {

    const { warning } = chatElements();

    if (!warning) {
        return;
    }

    try {

        const response =
            await fetch(`${API_BASE}/api/v1/stats`);

        const stats = await response.json();

        indexEmpty =
            !stats.index_exists || stats.children === 0;

        warning.classList.toggle("hidden", !indexEmpty);

        const chunkCount =
            document.getElementById("chunkCount");

        if (chunkCount) {
            chunkCount.textContent =
                stats.children ?? "-";
        }

    }
    catch {

        indexEmpty = false;

        warning.classList.add("hidden");
    }
}


/* ------------------------------------------------------------
   Mesaj balonu olustur
   ------------------------------------------------------------ */

function addMessage(role, text) {

    const { list, empty } = chatElements();

    if (empty) {
        empty.classList.add("hidden");
    }

    const message =
        document.createElement("div");

    message.className = `message ${role}`;

    const avatar =
        document.createElement("div");

    avatar.className = "message-avatar";
    avatar.textContent = role === "user" ? "U" : "R";

    const body =
        document.createElement("div");

    body.className = "message-body";

    const bubble =
        document.createElement("div");

    bubble.className = "message-bubble";
    bubble.textContent = text || "";

    body.appendChild(bubble);

    message.appendChild(avatar);
    message.appendChild(body);

    list.appendChild(message);

    scrollChat();

    return { message, body, bubble };
}


function scrollChat() {

    const { list } = chatElements();

    list.scrollTop = list.scrollHeight;
}


/* ------------------------------------------------------------
   "yaziyor" satiri
   ------------------------------------------------------------ */

function setStatus(body, text) {

    let status =
        body.querySelector(".message-status");

    if (!text) {

        if (status) {
            status.remove();
        }

        return;
    }

    if (!status) {

        status = document.createElement("div");
        status.className = "message-status";

        body.insertBefore(status, body.firstChild);
    }

    status.innerHTML =
        `<span class="dots"><span></span><span></span><span></span></span>` +
        `<span>${escapeHtml(text)}</span>`;

    scrollChat();
}


/* ------------------------------------------------------------
   Kaynak kartlari
   ------------------------------------------------------------ */

function renderSources(body, sources) {

    if (!sources || !sources.length) {
        return;
    }

    const details =
        document.createElement("details");

    details.className = "sources";

    const summary =
        document.createElement("summary");

    summary.textContent =
        `Sources (${sources.length})`;

    details.appendChild(summary);

    sources.forEach((source, index) => {

        const item =
            document.createElement("div");

        item.className = "source-item";

        const score =
            source.rerank_score ?? source.score;

        const tags = [];

        if (source.page !== null && source.page !== undefined) {
            tags.push(`p. ${source.page}`);
        }

        if (source.section && source.section !== "-") {
            tags.push(source.section);
        }

        if (typeof score === "number") {
            tags.push(score.toFixed(3));
        }

        item.innerHTML =
            `<div class="source-head">` +
            `<span class="source-name">` +
            `${index + 1}. ${escapeHtml(source.document || "Unknown document")}` +
            `</span>` +
            tags
                .map(t => `<span class="source-tag">${escapeHtml(String(t))}</span>`)
                .join("") +
            `</div>` +
            `<div class="source-preview">${escapeHtml(source.preview || "")}</div>`;

        details.appendChild(item);

    });

    body.appendChild(details);

    scrollChat();
}


/* ------------------------------------------------------------
   Gonder
   ------------------------------------------------------------ */

async function sendChat() {

    const { input, send, topK } = chatElements();

    if (chatBusy) {

        // akis surerken buton "durdur" gorevi goruyor
        if (chatAbort) {
            chatAbort.abort();
        }

        return;
    }

    const question = input.value.trim();

    if (!question) {
        return;
    }

    addMessage("user", question);

    input.value = "";
    input.style.height = "auto";

    chatBusy = true;
    send.textContent = "■";
    send.title = "Stop";

    const { body, bubble } = addMessage("bot", "");

    setStatus(body, "Connecting...");

    let answer = "";
    let gotDelta = false;

    chatAbort = new AbortController();

    try {

        const response = await fetch(
            `${API_BASE}/api/v1/chat/stream`,
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    message: question,
                    top_k: Number(topK.value) || 5
                }),

                signal: chatAbort.signal
            }
        );

        if (!response.ok) {

            const detail = await response.text();

            throw new Error(
                `HTTP ${response.status}: ${detail.slice(0, 300)}`
            );
        }

        const reader =
            response.body.getReader();

        const decoder =
            new TextDecoder("utf-8");

        let buffer = "";

        while (true) {

            const { done, value } =
                await reader.read();

            if (done) {
                break;
            }

            buffer += decoder.decode(value, { stream: true });

            const lines = buffer.split("\n");

            // son parca yarim kalmis olabilir
            buffer = lines.pop();

            for (const line of lines) {

                if (!line.startsWith("data:")) {
                    continue;
                }

                const raw = line.slice(5).trim();

                if (raw === "[DONE]") {
                    continue;
                }

                let event;

                try {
                    event = JSON.parse(raw);
                }
                catch {
                    continue;
                }

                if (event.type === "status") {

                    setStatus(body, event.message);

                }
                else if (event.type === "sources") {

                    renderSources(body, event.sources);

                }
                else if (event.type === "delta") {

                    if (!gotDelta) {
                        gotDelta = true;
                        setStatus(body, "");
                    }

                    answer += event.content;

                    bubble.innerHTML =
                        escapeHtml(answer) +
                        '<span class="caret">▌</span>';

                    scrollChat();

                }
                else if (event.type === "done") {

                    if (event.meta && event.meta.cleaned_answer) {
                        answer = event.meta.cleaned_answer;
                    }

                    bubble.textContent = answer;

                    setStatus(body, "");

                    if (event.meta && event.meta.first_token_seconds) {

                        const meta =
                            document.createElement("div");

                        meta.className = "message-status";

                        meta.textContent =
                            `First token in ${event.meta.first_token_seconds} s · ` +
                            `total ${event.meta.total_seconds} s`;

                        body.appendChild(meta);
                    }

                    // Tunnel koptu ama kismi cevap elde: sil
                    // degil, isaretle.
                    if (event.meta && event.meta.truncated) {

                        const note =
                            document.createElement("div");

                        note.className = "message-status";

                        note.textContent =
                            "The connection was interrupted. The answer may be incomplete.";

                        body.appendChild(note);

                        if (body.parentElement) {
                            body.parentElement.classList.add("truncated");
                        }
                    }

                }
                else if (event.type === "verification") {

                    renderVerdict(body, event.verification);

                }
                else if (event.type === "examples") {

                    renderExamples(body, event.examples);

                }
                else if (event.type === "replace") {

                    // refine: ara cevap benzer orneklerle gozden
                    // gecirildi. revision / insufficient: GLM.
                    answer = event.content;

                    bubble.textContent = answer;

                    if (event.reason === "insufficient_context") {
                        body.parentElement.classList.add("insufficient");
                    }

                    if (event.reason === "refine") {
                        addNote(body, event.step > 1
                            ? `The answer was refined again using a new example in step ${event.step}.`
                            : "The draft answer was refined using similar examples.");
                    }

                    scrollChat();

                }
                else if (event.type === "qa") {

                    renderQaFooter(body, question, () => answer, event.qa);

                }
                else if (event.type === "error") {

                    throw new Error(event.message);

                }
            }
        }

        // stream deltasiz bitti
        if (!answer) {

            bubble.textContent =
                "The model returned an empty answer.";
        }

    }
    catch (error) {

        setStatus(body, "");

        if (error.name === "AbortError") {

            bubble.textContent =
                answer
                    ? answer + "\n\n[stopped]"
                    : "[stopped]";

        }
        else {

            console.error(error);

            if (body.parentElement) {
                body.parentElement.classList.add("error");
            }

            const message =
                "Error: " + (error.message || String(error));

            // Kismi cevap varsa ezme; altina hatayi ekle.
            if (answer) {

                bubble.textContent = answer;

                const note =
                    document.createElement("div");

                note.className = "message-status";
                note.textContent = message;

                body.appendChild(note);
            }
            else {

                bubble.textContent = message;
            }
        }

    }
    finally {

        chatBusy = false;
        chatAbort = null;

        const { send: sendButton, input: inputElement } =
            chatElements();

        sendButton.textContent = "➤";
        sendButton.title = "Send";

        inputElement.focus();

        scrollChat();
    }
}


/* ------------------------------------------------------------
   Kurulum
   ------------------------------------------------------------ */

function setupChat() {

    const { input, send, clear } = chatElements();

    if (!input) {
        return;
    }

    send.addEventListener("click", sendChat);

    input.addEventListener("keydown", event => {

        if (event.key === "Enter" && !event.shiftKey) {

            event.preventDefault();

            sendChat();
        }

    });

    // otomatik yukseklik
    input.addEventListener("input", () => {

        input.style.height = "auto";

        input.style.height =
            Math.min(input.scrollHeight, 180) + "px";

    });

    clear.addEventListener("click", () => {

        if (chatBusy && chatAbort) {
            chatAbort.abort();
        }

        const { list, empty } = chatElements();

        list
            .querySelectorAll(".message")
            .forEach(node => node.remove());

        if (empty) {
            empty.classList.remove("hidden");
        }

    });

    document
        .querySelectorAll(".suggestion")
        .forEach(button => {

            button.addEventListener("click", () => {

                input.value = button.textContent.trim();

                sendChat();

            });

        });

    document
        .querySelectorAll('.link-button[data-page]')
        .forEach(button => {

            button.addEventListener("click", () => {

                switchPage(button.dataset.page);

            });

        });
}


/* ------------------------------------------------------------
   GLM dogrulama rozeti
   ------------------------------------------------------------ */

const VERDICT_LABELS = {
    PASS: {
        text: "Verified against sources",
        className: "verdict-pass"
    },
    NEED_REVISION: {
        text: "Revised",
        className: "verdict-revision"
    },
    FAIL: {
        text: "Insufficient information in the documents",
        className: "verdict-fail"
    }
};


// ============================================================
// SORU-CEVAP HAFIZASI
// ============================================================

function addNote(body, text) {

    const note = document.createElement("div");

    note.className = "message-status";
    note.textContent = text;

    body.appendChild(note);
}


function renderExamples(body, examples) {

    if (!examples || !examples.length) {
        return;
    }

    const details = document.createElement("details");

    details.className = "message-status";

    const summary = document.createElement("summary");

    summary.textContent =
        `Similar examples found (${examples.length})`;

    details.appendChild(summary);

    const list = document.createElement("ol");

    for (const example of examples) {

        const item = document.createElement("li");

        const similarity =
            typeof example.similarity === "number"
                ? ` (similarity ${example.similarity.toFixed(2)})`
                : "";

        item.textContent = (example.question || "") + similarity;

        list.appendChild(item);
    }

    details.appendChild(list);

    body.appendChild(details);

    scrollChat();
}


function renderQaFooter(body, question, getAnswer, qa) {

    if (!qa) {
        return;
    }

    if (qa.refine_failed) {
        addNote(body, "Example-based refinement failed. Showing the draft answer.");
    }

    if (qa.stored) {
        addNote(body, qa.stored_pending
            ? "This verified answer was added to Example Memory. Approve it there to make it available for use."
            : "This verified answer was added to Example Memory.");
        return;
    }

    // Elle onay: cevabi ornek hafizasina ekle
    const button = document.createElement("button");

    button.type = "button";
    button.className = "message-status";
    button.textContent = "👍 Add this answer to examples";
    button.title =
        "Guides the approach and format for answers to similar questions.";

    button.addEventListener("click", async () => {

        button.disabled = true;

        try {

            const response = await fetch(`${API_BASE}/api/v1/qa`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    question: question,
                    answer: getAnswer()
                })
            });

            if (response.status === 409) {
                button.textContent = "✓ Already in examples";
                return;
            }

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            button.textContent = "✓ Added to examples";
        }
        catch (error) {

            console.error(error);

            button.disabled = false;
            button.textContent = "Could not add the example. Try again.";
        }
    });

    body.appendChild(button);

    scrollChat();
}


function renderVerdict(body, verification) {

    // "doğrulanıyor..." satirini kaldir
    setStatus(body, "");

    if (!verification) {
        return;
    }

    const badge =
        document.createElement("div");

    const status = verification.verifier_status;

    if (status && status !== "ok") {

        badge.className = "verdict verdict-unknown";

        // Durumu ozellestir - "yanit vermedi" tek basina
        // teshise yaramiyor
        const LABELS = {
            disabled:
                "Verification is disabled",
            not_configured:
                "Verification is not configured (.env: GLM_API_URL / GLM_MODEL)",
            unavailable:
                "Verification service unavailable",
            rate_limited:
                "Verification skipped because the model hit its rate limit",
            invalid_json:
                "The verification service returned invalid JSON",
            truncated:
                "The verification response exceeded GLM_MAX_TOKENS",
            empty_answer:
                "The answer to verify is empty"
        };

        let label =
            LABELS[status] || `Verification status: ${status}`;

        if (verification.error) {
            label += ` — ${verification.error}`;
        }

        badge.textContent = label;
        badge.title =
            "Run python tools/check_glm.py for details";

        body.appendChild(badge);

        scrollChat();

        return;
    }

    let info =
        VERDICT_LABELS[verification.verdict];

    if (!info) {
        return;
    }

    // Revizyon yapildiysa etiket revizyonun SONUCUNU soylemeli.
    // Eskiden final verdict hala NEED_REVISION iken "Duzeltildi"
    // yaziyordu; aslinda "duzeltildi ama hala kismen desteksiz".
    if (verification.revised) {

        if (verification.verdict === "PASS") {
            info = {
                text: "Revised and verified",
                className: "verdict-pass"
            };
        }
        else if (verification.verdict === "NEED_REVISION") {
            info = {
                text: "Revised with some claims still unsupported",
                className: "verdict-revision"
            };
        }
    }
    else if (verification.verdict === "NEED_REVISION") {

        // Revizyon yapilmadi (MAX_REVISIONS=0 ya da T1 hatasi):
        // gosterilen cevap taslagin kendisi.
        info = {
            text: "Partially verified",
            className: "verdict-revision"
        };
    }

    badge.className = `verdict ${info.className}`;

    let label = info.text;

    if (typeof verification.confidence === "number") {

        label +=
            ` · %${Math.round(verification.confidence * 100)}`;
    }

    badge.textContent = label;

    body.appendChild(badge);

    scrollChat();
}


/* ============================================================
   ORNEK HAFIZASI (admin)
   ============================================================ */

const MEM_SOURCE_LABELS = {
    verified: "Verified",
    manual: "Manual",
    generated: "Generated",
    benchmark: "Benchmark"
};

const memState = {
    page: 1,
    size: 25,
    total: 0,
    items: [],
    selected: new Set(),
    editing: null,          // null = yeni kayit, aksi halde qa_id
    searchTimer: null
};


function memEl(id) {
    return document.getElementById(id);
}


function memDate(epoch) {

    if (!epoch) {
        return "-";
    }

    const date = new Date(Number(epoch) * 1000);

    return date.toLocaleString("en-GB", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"
    });
}


async function memFetch(url, options = {}) {

    const response = await fetch(`${API_BASE}${url}`, {
        headers: { "Content-Type": "application/json" },
        ...options
    });

    let data = null;

    try {
        data = await response.json();
    }
    catch {
        data = null;
    }

    if (!response.ok) {
        const detail = data && data.detail
            ? (typeof data.detail === "string"
                ? data.detail
                : JSON.stringify(data.detail))
            : `HTTP ${response.status}`;
        throw new Error(detail);
    }

    return data;
}


function setupMemory() {

    if (!memEl("memoryPage")) {
        return;
    }

    memEl("memRefresh").addEventListener("click", () => loadMemory());

    memEl("memSource").addEventListener("change", () => {
        memState.page = 1;
        loadMemoryList();
    });

    memEl("memStatus").addEventListener("change", () => {
        memState.page = 1;
        loadMemoryList();
    });

    memEl("memApproveSelected").addEventListener("click", approveSelectedExamples);

    memEl("memSort").addEventListener("change", () => {
        memState.page = 1;
        loadMemoryList();
    });

    memEl("memSearch").addEventListener("input", () => {
        clearTimeout(memState.searchTimer);
        memState.searchTimer = setTimeout(() => {
            memState.page = 1;
            loadMemoryList();
        }, 350);
    });

    memEl("memPrev").addEventListener("click", () => {
        if (memState.page > 1) {
            memState.page -= 1;
            loadMemoryList();
        }
    });

    memEl("memNext").addEventListener("click", () => {
        if (memState.page * memState.size < memState.total) {
            memState.page += 1;
            loadMemoryList();
        }
    });

    memEl("memSelectAll").addEventListener("change", event => {
        memState.items.forEach(item => {
            if (event.target.checked) {
                memState.selected.add(item.qa_id);
            } else {
                memState.selected.delete(item.qa_id);
            }
        });
        renderMemoryTable();
    });

    memEl("memDeleteSelected").addEventListener("click", deleteSelectedExamples);

    memEl("memNewButton").addEventListener("click", () => openMemoryModal(null));

    memEl("memSimilarButton").addEventListener("click", runSimilarityTest);

    memEl("memSimilarInput").addEventListener("keydown", event => {
        if (event.key === "Enter") {
            runSimilarityTest();
        }
    });

    // Tablo: olay yetkilendirme (inline onclick yok)
    memEl("memTable").addEventListener("click", event => {

        const target = event.target.closest("[data-action]");

        if (!target) {
            return;
        }

        const id = target.dataset.id;

        if (target.dataset.action === "edit") {
            openMemoryModal(id);
        }
        else if (target.dataset.action === "delete") {
            deleteExample(id);
        }
        else if (target.dataset.action === "approve") {
            approveExamples([id]);
        }
        else if (target.dataset.action === "toggle") {
            const row = memEl(`mem-answer-${target.dataset.index}`);
            if (row) {
                row.classList.toggle("hidden");
            }
        }
    });

    memEl("memTable").addEventListener("change", event => {

        if (!event.target.matches("input[data-select]")) {
            return;
        }

        const id = event.target.dataset.select;

        if (event.target.checked) {
            memState.selected.add(id);
        } else {
            memState.selected.delete(id);
        }

        updateMemorySelection();
    });

    // Benzerlik sonuclarindan duzenlemeye gecis
    memEl("memSimilarResults").addEventListener("click", event => {
        const target = event.target.closest("[data-action='edit']");
        if (target) {
            openMemoryModal(target.dataset.id);
        }
    });

    // Pencere
    memEl("memModalClose").addEventListener("click", closeMemoryModal);
    memEl("memModalCancel").addEventListener("click", closeMemoryModal);
    memEl("memModalSave").addEventListener("click", saveMemoryModal);
    memEl("memModalDelete").addEventListener("click", async () => {
        if (memState.editing) {
            const ok = await deleteExample(memState.editing);
            if (ok) {
                closeMemoryModal();
            }
        }
    });

    memEl("memModal").addEventListener("click", event => {
        if (event.target.id === "memModal") {
            closeMemoryModal();
        }
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !memEl("memModal").classList.contains("hidden")) {
            closeMemoryModal();
        }
    });
}


async function loadMemory() {
    await Promise.all([loadMemoryStats(), loadMemoryList()]);
}


async function loadMemoryStats() {

    try {

        const stats = await memFetch("/api/v1/qa/stats");

        memEl("memTotal").textContent = stats.total ?? 0;
        memEl("memUsed").textContent = stats.used_examples ?? 0;
        memEl("memUses").textContent = stats.total_uses ?? 0;
        memEl("memThreshold").textContent =
            typeof stats.min_similarity === "number"
                ? stats.min_similarity.toFixed(2)
                : "-";

        const box = memEl("memSources");

        box.innerHTML = "";

        const parts = [];

        Object.entries(stats.by_source || {}).forEach(([key, count]) => {
            parts.push(`<span class="mem-source mem-source-${escapeHtml(key)}">${escapeHtml(MEM_SOURCE_LABELS[key] || key)}: ${count}</span>`);
        });

        if (stats.enabled === false) {
            parts.push('<span class="badge badge-error">Example Memory is disabled (QA_ENABLED=false)</span>');
        }

        if (stats.pending) {
            parts.push(`<span class="badge badge-processing">Pending approval: ${stats.pending}</span>`);
        }

        if (stats.stale_vectors) {
            parts.push(`<span class="badge badge-error" title="Embeddings were generated in a different mode">Examples with outdated embeddings: ${stats.stale_vectors} → python -m app.qa_memory --reembed</span>`);
        }

        if (stats.query_mode) {
            parts.push(`<span class="mem-hint">Search: ${stats.query_mode === "qa" ? "question + draft answer (QA–QA)" : "question only"} · maximum steps: ${stats.max_steps}</span>`);
        }

        if (stats.auto_store) {
            parts.push(`<span class="mem-hint">Automatic saving enabled: GLM PASS + confidence ≥ ${stats.store_min_confidence}${stats.auto_approve ? "" : " (requires approval)"}</span>`);
        }

        if (stats.error) {
            parts.push(`<span class="badge badge-error">${escapeHtml(stats.error)}</span>`);
        }

        box.innerHTML = parts.join(" ");
    }
    catch (error) {
        console.error(error);
        showToast("Could not load Example Memory statistics: " + error.message);
    }
}


async function loadMemoryList() {

    const params = new URLSearchParams({
        q: memEl("memSearch").value.trim(),
        source: memEl("memSource").value,
        sort: memEl("memSort").value,
        status: memEl("memStatus").value,
        page: String(memState.page),
        size: String(memState.size)
    });

    try {

        const data = await memFetch(`/api/v1/qa?${params}`);

        memState.items = data.items || [];
        memState.total = data.total || 0;

        renderMemoryTable();
    }
    catch (error) {

        console.error(error);

        memEl("memTable").innerHTML =
            `<tr><td colspan="8" class="empty">Could not load examples: ${escapeHtml(error.message)}</td></tr>`;
    }
}


function renderMemoryTable() {

    const tbody = memEl("memTable");

    const start = memState.total ? (memState.page - 1) * memState.size + 1 : 0;
    const end = Math.min(memState.page * memState.size, memState.total);

    memEl("memPageInfo").textContent =
        memState.total ? `${start}–${end} / ${memState.total}` : "0 results";

    memEl("memPrev").disabled = memState.page <= 1;
    memEl("memNext").disabled = memState.page * memState.size >= memState.total;

    if (!memState.items.length) {

        tbody.innerHTML =
            '<tr><td colspan="8" class="empty">No examples found.</td></tr>';

        updateMemorySelection();

        return;
    }

    tbody.innerHTML = memState.items.map((item, index) => {

        const checked = memState.selected.has(item.qa_id) ? "checked" : "";

        const confidence =
            typeof item.confidence === "number"
                ? item.confidence.toFixed(2)
                : "-";

        const docs = (item.documents || []).join(", ");

        return `
            <tr>
                <td class="mem-check">
                    <input type="checkbox" data-select="${escapeHtml(item.qa_id)}" ${checked}>
                </td>
                <td class="mem-question">
                    <button class="text-button mem-q" data-action="toggle" data-index="${index}" title="Show or hide answer">
                        ${escapeHtml(item.question)}
                    </button>
                    ${docs ? `<div class="mem-docs">📄 ${escapeHtml(docs)}</div>` : ""}
                </td>
                <td>
                    <span class="mem-source mem-source-${escapeHtml(item.source || "")}">
                        ${escapeHtml(MEM_SOURCE_LABELS[item.source] || item.source || "-")}
                    </span>
                    ${item.status === "pending" ? '<div><span class="badge badge-processing">Pending approval</span></div>' : ""}
                </td>
                <td>${confidence}</td>
                <td><strong>${item.use_count || 0}</strong></td>
                <td>${memDate(item.last_used_at)}</td>
                <td>${memDate(item.created_at)}${item.updated_at ? '<div class="mem-docs">edited</div>' : ""}</td>
                <td class="mem-actions">
                    ${item.status === "pending" ? `<button class="text-button" data-action="approve" data-id="${escapeHtml(item.qa_id)}">Approve</button>` : ""}
                    <button class="text-button" data-action="edit" data-id="${escapeHtml(item.qa_id)}">Edit</button>
                    <button class="text-button mem-danger-text" data-action="delete" data-id="${escapeHtml(item.qa_id)}">Delete</button>
                </td>
            </tr>
            <tr id="mem-answer-${index}" class="mem-answer-row hidden">
                <td></td>
                <td colspan="7"><div class="mem-answer">${escapeHtml(item.answer || "")}</div></td>
            </tr>
        `;
    }).join("");

    updateMemorySelection();
}


function updateMemorySelection() {

    const count = memState.selected.size;

    const button = memEl("memDeleteSelected");

    button.disabled = count === 0;
    button.textContent = count ? `🗑 Delete Selected (${count})` : "🗑 Delete Selected";

    const approve = memEl("memApproveSelected");

    approve.disabled = count === 0;
    approve.textContent = count ? `✓ Approve Selected (${count})` : "✓ Approve Selected";

    const pageIds = memState.items.map(item => item.qa_id);

    memEl("memSelectAll").checked =
        pageIds.length > 0 && pageIds.every(id => memState.selected.has(id));
}


async function deleteExample(id) {

    if (!confirm("Delete this example?")) {
        return false;
    }

    try {

        await memFetch(`/api/v1/qa/${encodeURIComponent(id)}`, { method: "DELETE" });

        memState.selected.delete(id);

        showToast("Example deleted.");

        await loadMemory();

        return true;
    }
    catch (error) {
        showToast("Could not delete: " + error.message);
        return false;
    }
}


async function approveExamples(ids) {

    try {

        const result = await memFetch("/api/v1/qa/approve", {
            method: "POST",
            body: JSON.stringify({ ids })
        });

        showToast(`Examples approved: ${result.approved}.`);

        await loadMemory();
    }
    catch (error) {
        showToast("Could not approve: " + error.message);
    }
}


async function approveSelectedExamples() {

    const ids = [...memState.selected];

    if (ids.length) {
        await approveExamples(ids);
    }
}


async function deleteSelectedExamples() {

    const ids = [...memState.selected];

    if (!ids.length) {
        return;
    }

    if (!confirm(`Delete selected examples (${ids.length})?`)) {
        return;
    }

    try {

        const result = await memFetch("/api/v1/qa/delete", {
            method: "POST",
            body: JSON.stringify({ ids })
        });

        memState.selected.clear();

        showToast(`Examples deleted: ${result.deleted}.`);

        await loadMemory();
    }
    catch (error) {
        showToast("Could not delete: " + error.message);
    }
}


async function openMemoryModal(id) {

    memState.editing = id;

    memEl("memModalTitle").textContent = id ? "Edit Example" : "New Example";
    memEl("memModalDelete").classList.toggle("hidden", !id);
    memEl("memModalQuestion").value = "";
    memEl("memModalAnswer").value = "";
    memEl("memModalMeta").innerHTML = "";

    memEl("memModal").classList.remove("hidden");

    if (!id) {
        memEl("memModalMeta").innerHTML =
            '<span class="mem-hint">Source: Manually added</span>';
        memEl("memModalQuestion").focus();
        return;
    }

    try {

        const item = await memFetch(`/api/v1/qa/${encodeURIComponent(id)}`);

        memEl("memModalQuestion").value = item.question || "";
        memEl("memModalAnswer").value = item.answer || "";

        const meta = [
            `Source: ${MEM_SOURCE_LABELS[item.source] || item.source || "-"}`,
            `Confidence: ${typeof item.confidence === "number" ? item.confidence.toFixed(2) : "-"}`,
            `Uses: ${item.use_count || 0}`,
            `Last used: ${memDate(item.last_used_at)}`,
            `Added: ${memDate(item.created_at)}`,
            item.updated_at ? `Updated: ${memDate(item.updated_at)}` : null,
            (item.documents || []).length ? `Documents: ${item.documents.join(", ")}` : null,
            `Kimlik: ${item.qa_id}`
        ].filter(Boolean);

        memEl("memModalMeta").innerHTML =
            meta.map(m => `<span>${escapeHtml(m)}</span>`).join("");
    }
    catch (error) {
        showToast("Could not load example: " + error.message);
        closeMemoryModal();
    }
}


function closeMemoryModal() {
    memEl("memModal").classList.add("hidden");
    memState.editing = null;
}


async function saveMemoryModal() {

    const question = memEl("memModalQuestion").value.trim();
    const answer = memEl("memModalAnswer").value.trim();

    if (question.length < 8 || answer.length < 20) {
        showToast("The question must be at least 8 characters and the answer at least 20.");
        return;
    }

    const button = memEl("memModalSave");

    button.disabled = true;

    try {

        if (memState.editing) {

            const oldId = memState.editing;

            const updated = await memFetch(`/api/v1/qa/${encodeURIComponent(oldId)}`, {
                method: "PUT",
                body: JSON.stringify({ question, answer })
            });

            if (updated.qa_id !== oldId && memState.selected.has(oldId)) {
                memState.selected.delete(oldId);
            }

            showToast("Example updated.");
        }
        else {

            await memFetch("/api/v1/qa", {
                method: "POST",
                body: JSON.stringify({ question, answer })
            });

            showToast("Example added.");
        }

        closeMemoryModal();

        await loadMemory();
    }
    catch (error) {
        showToast("Could not save: " + error.message);
    }
    finally {
        button.disabled = false;
    }
}


async function runSimilarityTest() {

    const question = memEl("memSimilarInput").value.trim();

    const box = memEl("memSimilarResults");

    if (question.length < 3) {
        showToast("Enter a question to run the test.");
        return;
    }

    box.innerHTML = '<div class="mem-hint">Calculating...</div>';

    try {

        const draft = memEl("memSimilarDraft").value.trim();

        const data = await memFetch(
            `/api/v1/qa/similar?${new URLSearchParams({ q: question, k: "10", draft })}`
        );

        const results = data.results || [];

        if (!results.length) {
            box.innerHTML = '<div class="mem-hint">No matching examples.</div>';
            return;
        }

        const passing = results.filter(r => r.passes).length;
        const used = Math.min(passing, data.max_examples || 0);

        const mode = data.query_mode === "qa"
            ? (data.with_draft ? " Query uses the question and draft answer." : " Query uses the question only. Chat also includes the draft answer, which can affect scores.")
            : "";

        const summary = (passing
            ? `Examples meeting the threshold of ${data.threshold.toFixed(2)}: ${passing}. Chat uses the top ${used} in its second pass.`
            : `No examples meet the threshold of ${data.threshold.toFixed(2)}. Chat keeps the draft answer.`) + mode;

        box.innerHTML =
            `<div class="mem-hint">${escapeHtml(summary)}</div>` +
            results.map(r => {

                const pct = Math.max(0, Math.min(100, Math.round(r.similarity * 100)));
                const mark = Math.max(0, Math.min(100, Math.round(data.threshold * 100)));

                return `
                    <div class="mem-sim ${r.passes ? "mem-sim-pass" : ""}">
                        <div class="mem-sim-score">
                            <strong>${r.similarity.toFixed(3)}</strong>
                            <div class="mem-bar">
                                <div class="mem-bar-fill" style="width:${pct}%"></div>
                                <div class="mem-bar-mark" style="left:${mark}%"></div>
                            </div>
                        </div>
                        <div class="mem-sim-body">
                            <div>
                                ${r.passes ? '<span class="badge badge-success">Meets threshold</span>' : ""}
                                <span class="mem-source mem-source-${escapeHtml(r.source || "")}">${escapeHtml(MEM_SOURCE_LABELS[r.source] || r.source || "-")}</span>
                                <button class="text-button" data-action="edit" data-id="${escapeHtml(r.qa_id)}">Edit</button>
                            </div>
                            <div class="mem-sim-q">${escapeHtml(r.question)}</div>
                            <div class="mem-sim-a">${escapeHtml(r.answer || "")}</div>
                        </div>
                    </div>
                `;
            }).join("");
    }
    catch (error) {
        box.innerHTML = `<div class="mem-hint">Error: ${escapeHtml(error.message)}</div>`;
    }
}
