document.addEventListener("DOMContentLoaded", init);

const elements = {
    form: null,
    input: null,
    sendBtn: null,
    welcomeView: null,
    chatThread: null,
    schemeList: null,
    exampleBtns: null,
    sidebar: null,
    mobileMenuBtn: null,
    closeSidebarBtn: null
};

function init() {
    elements.form = document.getElementById("chat-form");
    elements.input = document.getElementById("chat-input");
    elements.sendBtn = document.getElementById("send-btn");
    elements.welcomeView = document.getElementById("welcome-view");
    elements.chatThread = document.getElementById("chat-thread");
    elements.schemeList = document.getElementById("scheme-list");
    elements.exampleBtns = document.querySelectorAll(".example-btn");
    elements.sidebar = document.getElementById("sidebar");
    elements.mobileMenuBtn = document.getElementById("mobile-menu-btn");
    elements.closeSidebarBtn = document.getElementById("close-sidebar-btn");

    elements.form.addEventListener("submit", handleSubmit);
    elements.exampleBtns.forEach(btn => btn.addEventListener("click", () => useExample(btn)));
    
    if (elements.mobileMenuBtn) {
        elements.mobileMenuBtn.addEventListener("click", () => {
            elements.sidebar.classList.remove("hidden");
        });
    }
    
    if (elements.closeSidebarBtn) {
        elements.closeSidebarBtn.addEventListener("click", () => {
            elements.sidebar.classList.add("hidden");
        });
    }

    loadSchemes();
}

async function loadSchemes() {
    try {
        const res = await fetch("/api/schemes");
        if (!res.ok) throw new Error("Failed to load schemes");
        const data = await res.json();
        
        elements.schemeList.innerHTML = "";
        data.schemes.forEach(scheme => {
            const div = document.createElement("a");
            div.href = scheme.groww_url;
            div.target = "_blank";
            div.className = "text-sm text-on-surface-variant px-3 py-1.5 hover:bg-surface-variant rounded-md cursor-pointer transition-colors block";
            div.textContent = scheme.name;
            elements.schemeList.appendChild(div);
        });
    } catch (e) {
        elements.schemeList.innerHTML = `<div class="text-sm text-error px-3 py-1.5">Failed to load schemes.</div>`;
    }
}

function useExample(btn) {
    const text = btn.querySelector("span:nth-child(2)").textContent;
    elements.input.value = text;
    elements.input.focus();
}

async function handleSubmit(event) {
    event.preventDefault();
    const text = elements.input.value.trim();
    if (!text) return;

    elements.input.value = "";
    elements.sendBtn.disabled = true;

    switchToThread();
    appendUserBubble(text);
    const loadingEl = appendLoadingBubble();

    try {
        const response = await sendQuery(text);
        removeLoadingBubble(loadingEl);
        renderResponse(response);
    } catch (err) {
        removeLoadingBubble(loadingEl);
        renderError(err.message);
    } finally {
        elements.sendBtn.disabled = false;
        elements.input.focus();
    }
}

async function sendQuery(text) {
    const res = await fetch("/api/query", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ query: text })
    });
    if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
    }
    return await res.json();
}

function switchToThread() {
    if (!elements.welcomeView.classList.contains("hidden")) {
        elements.welcomeView.classList.add("hidden");
        elements.chatThread.classList.remove("hidden");
    }
}

function appendUserBubble(text) {
    const wrapper = document.createElement("div");
    wrapper.className = "flex justify-end w-full mb-4";
    wrapper.innerHTML = `
        <div class="bg-primary-container text-white p-4 rounded-xl rounded-tr-none max-w-[85%] md:max-w-[80%] shadow-sm">
            <p class="text-body-md font-body-md">${escapeHTML(text)}</p>
        </div>
    `;
    elements.chatThread.appendChild(wrapper);
    scrollToBottom();
}

function appendLoadingBubble() {
    const wrapper = document.createElement("div");
    wrapper.className = "flex justify-start w-full mb-4";
    wrapper.innerHTML = `
        <div class="flex gap-3 max-w-[90%] md:max-w-[85%]">
            <div class="w-8 h-8 rounded-full bg-surface-variant flex items-center justify-center shrink-0 mt-1">
                <span class="material-symbols-outlined text-primary text-sm">robot_2</span>
            </div>
            <div class="bg-surface-container-low border border-surface-variant p-4 rounded-xl rounded-tl-none shadow-sm flex items-center justify-center h-12">
                <div class="w-5 h-5 border-[2px] border-primary/30 border-t-primary rounded-full animate-spin"></div>
            </div>
        </div>
    `;
    elements.chatThread.appendChild(wrapper);
    scrollToBottom();
    return wrapper;
}

function removeLoadingBubble(el) {
    if (el && el.parentNode) {
        el.parentNode.removeChild(el);
    }
}

function renderResponse(response) {
    if (response.status === "success") {
        renderAnswer(response);
    } else if (response.status === "rejected") {
        renderRejection(response);
    } else if (response.status === "fallback") {
        renderFallback(response);
    } else {
        renderError("Unknown response status.");
    }
}

function renderAnswer(response) {
    const wrapper = document.createElement("div");
    wrapper.className = "flex justify-start w-full mb-4";
    
    // Add date header if provided
    let dateHtml = "";
    if (response.last_updated) {
        dateHtml = `<div class="text-caption-sm text-on-surface-variant my-2 text-center w-full block">Last updated from sources: ${escapeHTML(response.last_updated)}</div>`;
    }

    wrapper.innerHTML = `
        <div class="flex flex-col w-full">
            ${dateHtml}
            <div class="flex gap-3 max-w-[95%] md:max-w-[85%]">
                <div class="w-8 h-8 rounded-full bg-surface-variant flex items-center justify-center shrink-0 mt-1">
                    <span class="material-symbols-outlined text-primary text-sm">robot_2</span>
                </div>
                <div class="bg-surface-container-low border-l-4 border-primary p-5 rounded-xl rounded-tl-none shadow-sm flex flex-col gap-3">
                    <p class="text-body-md font-body-md text-on-surface">${escapeHTML(response.answer)}</p>
                    ${response.source && response.source.url ? `
                    <div class="mt-2 pt-3 border-t border-surface-variant flex flex-wrap items-center justify-between gap-2">
                        <div class="flex items-center gap-2">
                            <span class="material-symbols-outlined text-outline text-sm">find_in_page</span>
                            <span class="text-caption-sm font-caption-sm text-on-surface-variant">Source: ${escapeHTML(response.source.title || "View Source")}</span>
                        </div>
                        <a href="${escapeHTML(response.source.url)}" target="_blank" class="inline-flex items-center gap-1 px-3 py-1.5 border border-surface-variant rounded-full text-caption-sm font-label-md text-primary hover:bg-primary/5 transition-colors">
                            View official source <span class="material-symbols-outlined text-xs">open_in_new</span>
                        </a>
                    </div>
                    ` : ""}
                </div>
            </div>
        </div>
    `;
    elements.chatThread.appendChild(wrapper);
    scrollToBottom();
}

function renderRejection(response) {
    const wrapper = document.createElement("div");
    wrapper.className = "flex justify-start w-full mb-4";
    
    let icon = "info";
    let borderColor = "border-outline";
    let iconColor = "text-on-surface-variant";
    let bgColor = "bg-surface-container-low";
    
    if (response.reason === "investment_advice") {
        icon = "balance";
        borderColor = "border-yellow-500";
        iconColor = "text-yellow-600";
        bgColor = "bg-yellow-50";
    } else if (response.reason === "out_of_scope") {
        icon = "block";
        borderColor = "border-orange-500";
        iconColor = "text-orange-600";
        bgColor = "bg-orange-50";
    } else if (response.reason === "pii_detected") {
        icon = "lock";
        borderColor = "border-red-500";
        iconColor = "text-red-600";
        bgColor = "bg-red-50";
    } else if (response.reason === "performance_comparison") {
        icon = "bar_chart";
        borderColor = "border-blue-500";
        iconColor = "text-blue-600";
        bgColor = "bg-blue-50";
    }

    wrapper.innerHTML = `
        <div class="flex gap-3 max-w-[95%] md:max-w-[85%]">
            <div class="w-8 h-8 rounded-full ${bgColor} flex items-center justify-center shrink-0 mt-1 border ${borderColor}">
                <span class="material-symbols-outlined ${iconColor} text-sm">${icon}</span>
            </div>
            <div class="bg-surface-container-low border border-surface-variant border-l-4 ${borderColor} p-4 rounded-xl rounded-tl-none shadow-sm flex flex-col gap-2">
                <p class="text-body-md font-body-md text-on-surface">${escapeHTML(response.message)}</p>
            </div>
        </div>
    `;
    elements.chatThread.appendChild(wrapper);
    scrollToBottom();
}

function renderFallback(response) {
    const wrapper = document.createElement("div");
    wrapper.className = "flex justify-start w-full mb-4";
    wrapper.innerHTML = `
        <div class="flex gap-3 max-w-[95%] md:max-w-[85%]">
            <div class="w-8 h-8 rounded-full bg-surface-container-high flex items-center justify-center shrink-0 mt-1 border border-surface-variant">
                <span class="material-symbols-outlined text-on-surface-variant text-sm">search</span>
            </div>
            <div class="bg-surface-container-low border border-surface-variant p-4 rounded-xl rounded-tl-none shadow-sm">
                <p class="text-body-md font-body-md text-on-surface">${escapeHTML(response.message)}</p>
            </div>
        </div>
    `;
    elements.chatThread.appendChild(wrapper);
    scrollToBottom();
}

function renderError(detail) {
    const wrapper = document.createElement("div");
    wrapper.className = "flex justify-start w-full mb-4";
    wrapper.innerHTML = `
        <div class="flex gap-3 max-w-[95%] md:max-w-[85%]">
            <div class="w-8 h-8 rounded-full bg-error-container flex items-center justify-center shrink-0 mt-1 border border-error">
                <span class="material-symbols-outlined text-error text-sm">error</span>
            </div>
            <div class="bg-surface-container-low border-l-4 border-error p-4 rounded-xl rounded-tl-none shadow-sm">
                <p class="text-body-md font-body-md text-on-surface">An error occurred while processing your request.</p>
                <p class="text-caption-sm text-error mt-1">${escapeHTML(detail)}</p>
            </div>
        </div>
    `;
    elements.chatThread.appendChild(wrapper);
    scrollToBottom();
}

function scrollToBottom() {
    elements.chatThread.scrollTop = elements.chatThread.scrollHeight;
}

function escapeHTML(str) {
    if (!str) return "";
    return str.replace(/[&<>'"]/g, 
        tag => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            "'": '&#39;',
            '"': '&quot;'
        }[tag] || tag)
    );
}
