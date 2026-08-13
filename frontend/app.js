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

            "application/msword",

            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",

            "text/markdown"
        ];


        const extension =
            file.name
                .split(".")
                .pop()
                .toLowerCase();


        const allowedExtensions = [
            "pdf",
            "txt",
            "md",
            "doc",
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

            switchPage("documents");

        }
        catch (error) {

            console.error(error);

            showToast(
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

        throw new Error(text);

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
        document => {

            const row =
                document.createElement(
                    "tr"
                );


            row.innerHTML = `

                <td>

                    <strong>
                        ${escapeHtml(
                            document.name
                        )}
                    </strong>

                </td>

                <td>
                    ${escapeHtml(
                        document.type || "-"
                    )}
                </td>

                <td>
                    ${formatBytes(
                        document.size || 0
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
                        onclick="deleteDocument('${document.id}')"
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
async function sendMessage(message) {

    const response = await fetch(
        "/api/v1/chat",
        {
            method: "POST",

            headers: {
                "Content-Type":
                    "application/json"
            },

            body: JSON.stringify({
                message: message,
                top_k: 5
            })
        }
    );


    if (!response.ok) {

        const error =
            await response.text();

        throw new Error(error);
    }


    return response.json();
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

        await checkHealth();

        await loadDocuments();

    }
);