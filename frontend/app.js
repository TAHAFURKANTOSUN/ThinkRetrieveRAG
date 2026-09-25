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
        ).textContent = "Sohbet";

        document.getElementById(
            "pageDescription"
        ).textContent =
            "Yüklediğiniz belgeler üzerinden soru sorun.";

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
        ).textContent = "Belgeler";

        document.getElementById(
            "pageDescription"
        ).textContent =
            "RAG sistemindeki belgeleri yönetin.";

    }


    if (page === "upload") {

        document
            .getElementById("uploadPage")
            .classList.add("active");

        document.getElementById(
            "pageTitle"
        ).textContent =
            "Belge Yükle";

        document.getElementById(
            "pageDescription"
        ).textContent =
            "RAG sistemine yeni belgeler ekleyin.";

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
                `${file.name}: desteklenmeyen format`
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
                "Önce bir belge seçin."
            );

            return;

        }


        startUpload.disabled = true;

        startUpload.textContent =
            "Belgeler işleniyor...";


        try {

            for (const file of files) {

                await uploadFile(file);

            }


            showToast(
                "Belgeler başarıyla işlendi."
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
                "Belge yükleme sırasında hata oluştu."
            );

        }
        finally {

            startUpload.disabled = false;

            startUpload.innerHTML =
                "⬆ Belgeleri İşle";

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
                    Henüz belge yüklenmedi.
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
                        Hazır
                    </span>

                </td>

                <td>

                    <button
                        class="text-button"
                        onclick="deleteDocument('${item.id}')"
                    >
                        Sil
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
            "Bu belgeyi silmek istediğinize emin misiniz?"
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
            "Belge silindi."
        );


        await loadDocuments();

    }
    catch (error) {

        console.error(error);

        showToast(
            "Belge silinemedi."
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
                "Sistem aktif";

        }
        else {

            systemStatus.textContent =
                "Backend hatası";

        }

    }
    catch {

        systemStatus.textContent =
            "Backend'e ulaşılamıyor";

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
    avatar.textContent = role === "user" ? "S" : "R";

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
        `${sources.length} kaynak`;

    details.appendChild(summary);

    sources.forEach((source, index) => {

        const item =
            document.createElement("div");

        item.className = "source-item";

        const score =
            source.rerank_score ?? source.score;

        const tags = [];

        if (source.page !== null && source.page !== undefined) {
            tags.push(`s. ${source.page}`);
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
            `${index + 1}. ${escapeHtml(source.document || "Bilinmeyen belge")}` +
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
    send.title = "Durdur";

    const { body, bubble } = addMessage("bot", "");

    setStatus(body, "Bağlanılıyor...");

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
                            `İlk token ${event.meta.first_token_seconds} sn · ` +
                            `toplam ${event.meta.total_seconds} sn`;

                        body.appendChild(meta);
                    }

                    // Tunnel koptu ama kismi cevap elde: sil
                    // degil, isaretle.
                    if (event.meta && event.meta.truncated) {

                        const note =
                            document.createElement("div");

                        note.className = "message-status";

                        note.textContent =
                            "Bağlantı kesildi, cevap eksik olabilir.";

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
                        addNote(body, "Ara cevap benzer örneklerle gözden geçirildi.");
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
                "Model boş cevap döndü.";
        }

    }
    catch (error) {

        setStatus(body, "");

        if (error.name === "AbortError") {

            bubble.textContent =
                answer
                    ? answer + "\n\n[durduruldu]"
                    : "[durduruldu]";

        }
        else {

            console.error(error);

            if (body.parentElement) {
                body.parentElement.classList.add("error");
            }

            const message =
                "Hata: " + (error.message || String(error));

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
        sendButton.title = "Gönder";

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
        text: "Kaynaklarla doğrulandı",
        className: "verdict-pass"
    },
    NEED_REVISION: {
        text: "Düzeltildi",
        className: "verdict-revision"
    },
    FAIL: {
        text: "Belgelerde yeterli bilgi yok",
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
        `Benzer ${examples.length} örnek bulundu`;

    details.appendChild(summary);

    const list = document.createElement("ol");

    for (const example of examples) {

        const item = document.createElement("li");

        const similarity =
            typeof example.similarity === "number"
                ? ` (benzerlik ${example.similarity.toFixed(2)})`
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
        addNote(body, "Örneklerle gözden geçirme başarısız oldu; ara cevap gösteriliyor.");
    }

    if (qa.stored) {
        addNote(body, "Doğrulanan bu cevap örnek hafızasına eklendi.");
        return;
    }

    // Elle onay: cevabi ornek hafizasina ekle
    const button = document.createElement("button");

    button.type = "button";
    button.className = "message-status";
    button.textContent = "👍 Bu cevabı örneklere ekle";
    button.title =
        "Benzer sorularda yöntem/biçim örneği olarak kullanılır; bilgi kaynağı sayılmaz.";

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

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            button.textContent = "✓ Örneklere eklendi";
        }
        catch (error) {

            console.error(error);

            button.disabled = false;
            button.textContent = "Eklenemedi, tekrar dene";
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
                "Doğrulama kapalı",
            not_configured:
                "Doğrulama yapılandırılmamış (.env: GLM_API_URL / GLM_MODEL)",
            unavailable:
                "Doğrulama servisine ulaşılamadı",
            invalid_json:
                "Doğrulama servisi geçersiz JSON döndürdü",
            truncated:
                "Doğrulama cevabı kesildi (GLM_MAX_TOKENS yetersiz)",
            empty_answer:
                "Doğrulanacak cevap boş"
        };

        let label =
            LABELS[status] || `Doğrulama durumu: ${status}`;

        if (verification.error) {
            label += ` — ${verification.error}`;
        }

        badge.textContent = label;
        badge.title =
            "Ayrıntı için: python tools/check_glm.py";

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
                text: "Düzeltildi ve doğrulandı",
                className: "verdict-pass"
            };
        }
        else if (verification.verdict === "NEED_REVISION") {
            info = {
                text: "Düzeltildi, hâlâ kısmen desteksiz",
                className: "verdict-revision"
            };
        }
    }
    else if (verification.verdict === "NEED_REVISION") {

        // Revizyon yapilmadi (MAX_REVISIONS=0 ya da T1 hatasi):
        // gosterilen cevap taslagin kendisi.
        info = {
            text: "Kısmen doğrulandı",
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
