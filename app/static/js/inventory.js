// Authentication

let currentSession = null;

function redirectToLogin() {
    currentSession = null;

    document.getElementById("inventory-content").hidden = true;
    document.getElementById("session-info").hidden = true;

    document.getElementById("devices-table").replaceChildren();
    document.getElementById("logs-table").replaceChildren();

    window.location.replace("/ui/login.html");
}

async function authFetch(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = new Headers(options.headers || {});

    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
        if (!currentSession) {
            throw new Error("Sesión no disponible.");
        }

        headers.set("X-CSRF-Token", currentSession.csrf_token);
    }

    const response = await fetch(url, {
        ...options,
        headers,
        credentials: "same-origin",
        cache: "no-store",
    });

    if (response.status === 401) {
        redirectToLogin();
        throw new Error("La sesión ha expirado.");
    }

    return response;
}

const API = "/api/v1/devices";

const table = document.getElementById("devices-table");
const status = document.getElementById("api-status");
const message = document.getElementById("message");
const refresh = document.getElementById("refresh-button");

function renderDevices(devices) {
    table.replaceChildren();

    for (const device of devices) {
        const row = document.createElement("tr");

        const values = [
            device.id,
            device.hostname,
            device.device_type,
            device.ip_address,
            device.operating_system,
            device.cpu_cores,
            device.ram_mb == null
                ? null
                : `${device.ram_mb} MiB`
        ];

        for (const value of values) {
            const cell = document.createElement("td");
            cell.textContent = value ?? "—";
            row.appendChild(cell);
        }

        const actions = document.createElement("td");

        const editButton = document.createElement("button");
        editButton.type = "button";
        editButton.className = "button-secondary";
        editButton.textContent = "Editar";

        editButton.addEventListener("click", () => {
            openEditDevice(device);
        });

        const deleteButton = document.createElement("button");
        deleteButton.type = "button";
        deleteButton.className = "button-danger";
        deleteButton.textContent = "Eliminar";

        deleteButton.addEventListener("click", () => {
            deleteDevice(device);
        });

        const actionGroup = document.createElement("div");
        actionGroup.className = "table-actions";

        actionGroup.appendChild(editButton);
        actionGroup.appendChild(deleteButton);

        if (currentSession?.role === "admin") {
            actions.appendChild(actionGroup);
        } else {
            actions.textContent = "Solo lectura";
        }
        row.appendChild(actions);

        table.appendChild(row);
    }

    const cpu = devices.reduce(
        (sum, device) => sum + (device.cpu_cores ?? 0), 0
    );

    const ram = devices.reduce(
        (sum, device) => sum + (device.ram_mb ?? 0), 0
    );

    document.getElementById("total-devices").textContent =
        devices.length;

    document.getElementById("total-cpu").textContent = cpu;

    document.getElementById("total-ram").textContent =
        `${(ram / 1024).toFixed(2)} GiB`;

    message.textContent = devices.length === 1
        ? "1 equipo registrado"
        : devices.length
            ? `${devices.length} equipos registrados`
            : "No hay equipos registrados";
}

async function loadDevices() {
    refresh.disabled = true;
    status.textContent = "Conectando...";
    status.className = "status";

    try {
        const devices = [];

        for (let offset = 0; ; offset += 100) {
            const response = await authFetch(
                `${API}?offset=${offset}&limit=100`
            );

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const page = await response.json();
            devices.push(...page);

            if (page.length < 100) {
                break;
            }
        }

        renderDevices(devices);

        status.textContent = "API disponible";
        status.className = "status online";

    } catch (error) {
        status.textContent = "API no disponible";
        status.className = "status offline";
        message.textContent =
            `Error al consultar el inventario: ${error.message}`;
    } finally {
        refresh.disabled = false;
    }
}

refresh.addEventListener("click", loadDevices);

// Device registration

const deviceDialog = document.getElementById("device-dialog");
const deviceForm = document.getElementById("device-form");
const newDeviceButton = document.getElementById("new-device-button");
const cancelDeviceButton = document.getElementById("cancel-device-button");
const saveDeviceButton = document.getElementById("save-device-button");
const formMessage = document.getElementById("form-message");

let savingDevice = false;
let editingDeviceId = null;

const dialogTitle = document.getElementById("dialog-title");

function openEditDevice(device) {
    if (currentSession?.role !== "admin") {
        return;
    }

    if (!Number.isSafeInteger(device.id) || device.id <= 0) {
        message.textContent = "Identificador no válido.";
        return;
    }

    editingDeviceId = device.id;

    deviceForm.reset();
    formMessage.textContent = "";

    dialogTitle.textContent = "Editar equipo";

    const fields = [
        "hostname",
        "device_type",
        "ip_address",
        "operating_system",
        "cpu_cores",
        "ram_mb",
        "description",
    ];

    for (const field of fields) {
        deviceForm.elements.namedItem(field).value =
            device[field] ?? "";
    }

    deviceDialog.showModal();
}

newDeviceButton.addEventListener("click", () => {
    if (currentSession?.role !== "admin") {
        return;
    }

    editingDeviceId = null;
    dialogTitle.textContent = "Registrar equipo";
    deviceForm.reset();
    formMessage.textContent = "";
    deviceDialog.showModal();
});

cancelDeviceButton.addEventListener("click", () => {
    deviceDialog.close();
});

deviceDialog.addEventListener("cancel", (event) => {
    if (savingDevice) {
        event.preventDefault();
    }
});

deviceForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (savingDevice) {
        return;
    }

    const data = new FormData(deviceForm);

    const optionalText = (name) =>
        data.get(name).trim() || null;

    const optionalNumber = (name) => {
        const value = data.get(name);

        return value === "" ? null : Number(value);
    };

    const payload = {
        hostname: data.get("hostname").trim().toLowerCase(),
        device_type: data.get("device_type"),
        ip_address: optionalText("ip_address"),
        operating_system: optionalText("operating_system"),
        cpu_cores: optionalNumber("cpu_cores"),
        ram_mb: optionalNumber("ram_mb"),
        description: optionalText("description"),
    };

    savingDevice = true;
    saveDeviceButton.disabled = true;
    cancelDeviceButton.disabled = true;
    saveDeviceButton.textContent = "Guardando...";
    formMessage.textContent = "";

    try {
        const isEditing = editingDeviceId !== null;

        const url = isEditing
            ? `${API}/${editingDeviceId}`
            : API;

        const response = await authFetch(url, {
            method: isEditing ? "PATCH" : "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify(payload),
        });

        if (response.status === 409) {
            throw new Error("El hostname ya esta registrado.");
        }

        if (response.status === 422) {
            const result = await response.json();

            const errors = Array.isArray(result.detail)
                ? result.detail.map(error =>
                    `${error.loc.join(".")}: ${error.msg}`
                )
                : ["Datos invalidos"];

            throw new Error(errors.join(" | "));
        }

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        deviceDialog.close();

        await loadDevices();

        if (status.classList.contains("online")) {
            message.textContent =
                isEditing
                    ? "Equipo actualizado correctamente."
                    : "Equipo registrado correctamente.";
        }

    } catch (error) {
        formMessage.textContent =
            `Error al guardar el equipo: ${error.message}`;

    } finally {
        savingDevice = false;
        saveDeviceButton.disabled = false;
        cancelDeviceButton.disabled = false;
        saveDeviceButton.textContent = "Guardar equipo";
    }
});


let deletingDevice = false;

async function deleteDevice(device) {
    if (currentSession?.role !== "admin") {
        return;
    }

    if (deletingDevice || savingDevice || refresh.disabled) {
        return;
    }

    if (!Number.isSafeInteger(device.id) || device.id <= 0) {
        message.textContent = "Identificador de equipo no valido.";
        return;
    }

    const confirmed = window.confirm(
        `Eliminar ${device.hostname} (ID ${device.id}) del inventario?\n\n` +
        "Esta accion no se puede deshacer."
    );

    if (!confirmed) {
        return;
    }

    deletingDevice = true;
    refresh.disabled = true;
    newDeviceButton.disabled = true;

    const buttons = table.querySelectorAll("button");
    buttons.forEach(button => button.disabled = true);

    message.textContent = "Eliminando equipo...";

    try {
        const response = await authFetch(`${API}/${device.id}`, {
            method: "DELETE",
        });

        if (response.status === 404) {
            throw new Error("El equipo ya no existe.");
        }

        if (response.status !== 204) {
            throw new Error(`HTTP ${response.status}`);
        }

        await loadDevices();

        if (status.classList.contains("online")) {
            message.textContent =
                "Equipo eliminado correctamente.";
        }

    } catch (error) {
        message.textContent =
            `Error al eliminar el equipo: ${error.message}`;
    } finally {
        deletingDevice = false;
        refresh.disabled = false;
        newDeviceButton.disabled = false;

        buttons.forEach(button => button.disabled = false);
    }
}



// Infrastructure monitoring

const monitoringRefresh = document.getElementById(
    "monitoring-refresh"
);

const monitoringMessage = document.getElementById(
    "monitoring-message"
);

const monitoringHost = document.getElementById(
    "monitoring-host"
);

function renderMonitoringMetric(card, name, value) {
    const element = card.querySelector(`[data-field="${name}"]`);
    const bar = card.querySelector(`[data-field="${name}-bar"]`);

    const valid = Number.isFinite(value)
        && value >= 0 && value <= 100;

    element.textContent = valid ? `${value.toFixed(1)}%` : "—";
    bar.hidden = !valid;
    bar.value = valid ? value : 0;
}

function renderMonitoredHost(host) {
    const template = document.getElementById("monitoring-host-template");
    const card = template.content.cloneNode(true);

    card.querySelector('[data-field="hostname"]').textContent =
        host.hostname;

    const status = card.querySelector('[data-field="status"]');

    if (host.status === "online") {
        status.textContent = "Online";
        status.classList.add("online");
    } else if (host.status === "offline") {
        status.textContent = "Offline";
        status.classList.add("offline");
    } else {
        status.textContent = "Desconocido";
    }

    renderMonitoringMetric(card, "cpu", host.cpu_percent);
    renderMonitoringMetric(card, "memory", host.memory_percent);
    renderMonitoringMetric(card, "disk", host.disk_percent);

    card.querySelector('[data-field="uptime"]').textContent =
        Number.isFinite(host.uptime_hours)
            ? `${host.uptime_hours.toFixed(2)} h`
            : "—";

    return card;
}

async function loadMonitoring() {
    if (!currentSession || monitoringRefresh.disabled) {
        return;
    }

    monitoringRefresh.disabled = true;
    monitoringHost.hidden = true;

    monitoringMessage.textContent =
        "Consultando Prometheus...";

    try {
        const response = await authFetch(
            "/api/v1/monitoring/hosts"
        );

        if (!response.ok) {
            throw new Error("Monitoreo no disponible");
        }

        const result = await response.json();

        if (!currentSession) {
            return;
        }

        if (result.status === "disabled") {
            monitoringMessage.textContent =
                "Monitoreo deshabilitado en este entorno.";
            return;
        }

        if (!Array.isArray(result.hosts) || !result.hosts.length) {
            monitoringMessage.textContent =
                "No hay equipos monitorizados.";
            return;
        }

        monitoringHost.replaceChildren();

        for (const host of result.hosts) {
            monitoringHost.appendChild(renderMonitoredHost(host));
        }

        monitoringMessage.textContent =
            `${result.hosts.length} equipos monitorizados · Prometheus · ` +
            new Date().toLocaleTimeString("es-AR");

        monitoringHost.hidden = false;

    } catch (error) {
        monitoringHost.hidden = true;

        monitoringMessage.textContent =
            "No se pudieron obtener las métricas de Prometheus.";

    } finally {
        monitoringRefresh.disabled = false;
    }
}

monitoringRefresh.addEventListener("click", loadMonitoring);


// Docker container monitoring

const containersRefresh = document.getElementById(
    "containers-refresh"
);

const containersMessage = document.getElementById(
    "containers-message"
);

const containersContent = document.getElementById(
    "containers-content"
);

const containersTable = document.getElementById(
    "containers-table"
);

function containerNumber(value, unit) {
    return Number.isFinite(value) && value >= 0
        ? `${value.toFixed(1)} ${unit}`
        : "—";
}

function renderContainers(containers) {
    containersTable.replaceChildren();

    const ordered = [...containers].sort(
        (a, b) => (b.memory_mib ?? -1) - (a.memory_mib ?? -1)
    );

    for (const container of ordered) {
        const row = document.createElement("tr");

        const values = [
            container.name,
            containerNumber(container.cpu_percent, "%"),
            containerNumber(container.memory_mib, "MiB"),
            containerNumber(container.last_seen_seconds, "s"),
        ];

        for (const value of values) {
            const cell = document.createElement("td");
            cell.textContent = value ?? "—";
            row.appendChild(cell);
        }

        containersTable.appendChild(row);
    }
}

async function loadContainerMonitoring() {
    if (!currentSession || containersRefresh.disabled) {
        return;
    }

    containersRefresh.disabled = true;
    containersContent.hidden = true;
    containersTable.replaceChildren();

    containersMessage.textContent =
        "Consultando cAdvisor...";

    try {
        const response = await authFetch(
            "/api/v1/monitoring/containers"
        );

        if (!response.ok) {
            throw new Error("Monitoreo no disponible");
        }

        const result = await response.json();

        if (!currentSession) {
            return;
        }

        if (result.status === "disabled") {
            containersMessage.textContent =
                "Monitoreo deshabilitado en este entorno.";
            return;
        }

        if (!Array.isArray(result.containers)) {
            throw new Error("Respuesta inválida");
        }

        renderContainers(result.containers);

        containersMessage.textContent =
            `${result.containers.length} contenedores monitorizados` +
            " · cAdvisor · " +
            new Date().toLocaleTimeString("es-AR");

        containersContent.hidden = false;

    } catch (error) {
        containersMessage.textContent =
            "No se pudieron obtener las métricas de contenedores.";

        containersContent.hidden = true;

    } finally {
        containersRefresh.disabled = false;
    }
}

containersRefresh.addEventListener(
    "click",
    loadContainerMonitoring
);

// Session initialization

async function initializeDashboard() {
    const logoutButton = document.getElementById("logout-button");

    try {
        const response = await authFetch("/api/v1/auth/me");

        if (!response.ok) {
            throw new Error("No se pudo comprobar la sesión.");
        }

        currentSession = await response.json();

        document.getElementById("current-username").textContent =
            currentSession.username;

        document.getElementById("current-role").textContent =
            currentSession.role === "admin"
                ? "Administrador"
                : "Solo lectura";

        document.getElementById("session-info").hidden = false;
        document.getElementById("inventory-content").hidden = false;

        logoutButton.hidden = false;

        newDeviceButton.hidden = currentSession.role !== "admin";
        assistantPanel.hidden = currentSession.role !== "admin";

        await loadDevices();
        await loadMonitoring();
        await loadContainerMonitoring();
        void loadHistory();
        void loadAlerts();
        void loadApplicationLogs();

    } catch (error) {
        status.textContent = "Error de sesión. Recargá la página.";
        status.className = "status offline";
    }
}

document.getElementById("logout-button").addEventListener(
    "click",
    async () => {
        const button = document.getElementById("logout-button");

        if (savingDevice || deletingDevice || button.disabled) {
            return;
        }

        button.disabled = true;

        try {
            const response = await authFetch("/api/v1/auth/logout", {
                method: "POST",
            });

            if (response.status !== 204) {
                throw new Error("No se pudo cerrar la sesión.");
            }

            redirectToLogin();

        } catch (error) {
            message.textContent = error.message;
            button.disabled = false;
        }
    }
);

window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
        window.location.reload();
    }
});


// AI infrastructure assistant

const assistantPanel = document.getElementById(
    "assistant-panel"
);

const assistantButton = document.getElementById(
    "assistant-analyze"
);

const assistantMessage = document.getElementById(
    "assistant-message"
);

const assistantResult = document.getElementById(
    "assistant-result"
);

const assistantReferences = document.getElementById(
    "assistant-references"
);

const assistantReferenceList = document.getElementById(
    "assistant-reference-list"
);


async function analyzeInfrastructure() {
    if (
        currentSession?.role !== "admin"
        || assistantButton.disabled
    ) {
        return;
    }

    const confirmed = window.confirm(
        "Se enviarán métricas de CPU, RAM, disco, "
        + "uptime y contenedores sin nombres ni IP "
        + "al servicio externo del CCAD. "
        + "¿Deseás continuar?"
    );

    if (!confirmed) {
        return;
    }

    const session = currentSession;

    assistantButton.disabled = true;
    assistantButton.textContent = "Analizando...";

    assistantMessage.textContent =
        "Consultando el modelo de inteligencia artificial...";

    assistantResult.hidden = true;
    assistantResult.textContent = "";

    assistantReferences.hidden = true;
    assistantReferenceList.replaceChildren();

    try {
        const response = await authFetch(
            "/api/v1/assistant/diagnose",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    confirm_external_processing: true
                })
            }
        );

        if (currentSession !== session) {
            return;
        }

        if (response.status === 429) {
            const retry = Number(
                response.headers.get("Retry-After")
            );

            assistantMessage.textContent =
                Number.isFinite(retry) && retry > 0
                    ? `Esperá ${retry} segundos para volver a consultar.`
                    : "Ya hay un diagnóstico en ejecución.";

            return;
        }

        if (response.status === 503) {
            assistantMessage.textContent =
                "El asistente no está habilitado "
                + "o no se encuentra disponible.";

            return;
        }

        if (response.status === 403) {
            assistantMessage.textContent =
                "No tenés permisos para realizar esta consulta.";

            return;
        }

        if (!response.ok) {
            throw new Error("Diagnosis unavailable");
        }

        const data = await response.json();

        if (currentSession !== session) {
            return;
        }

        if (typeof data.diagnosis !== "string") {
            throw new Error("Invalid diagnosis");
        }

        assistantResult.textContent = data.diagnosis;
        assistantResult.hidden = false;

        const references = data.container_references;

        if (Array.isArray(references)) {
            for (const item of references) {
                const entry = document.createElement("li");

                entry.textContent =
                    `${item.reference}: ${item.name}`;

                assistantReferenceList.appendChild(entry);
            }

            assistantReferences.hidden =
                references.length === 0;
        }

        assistantMessage.textContent =
            "Diagnóstico generado · " + data.model
            + " · " + new Date().toLocaleTimeString("es-AR");

    } catch (error) {
        if (currentSession === session) {
            assistantMessage.textContent =
                "No se pudo obtener el diagnóstico.";
        }

    } finally {
        assistantButton.disabled = false;
        assistantButton.textContent =
            "Analizar infraestructura";
    }
}

assistantButton.addEventListener(
    "click",
    analyzeInfrastructure
);


// Historical infrastructure monitoring

const historyHost = document.getElementById("history-host");
const historyPeriod = document.getElementById("history-period");
const historyRefresh = document.getElementById("history-refresh");
const historyMessage = document.getElementById("history-message");
const historyContent = document.getElementById("history-content");
const historyChart = document.getElementById("history-chart");
const historyStatistics = document.getElementById("history-statistics");

const historicalMetrics = [
    { key: "cpu_percent", label: "CPU", color: "#60a5fa" },
    { key: "memory_percent", label: "RAM", color: "#c084fc" },
    { key: "disk_percent", label: "Disco", color: "#4ade80" }
];

let currentHistory = null;


function historyPercent(value) {
    return Number.isFinite(value)
        ? `${value.toFixed(1)}%`
        : "—";
}


function renderHistoryStatistics(data) {
    historyStatistics.replaceChildren();

    for (const metric of historicalMetrics) {
        const series = data.series[metric.key];
        const stats = series?.statistics || {};

        const row = document.createElement("tr");

        const values = [
            metric.label,
            historyPercent(stats.min),
            historyPercent(stats.max),
            historyPercent(stats.avg),
            `${stats.samples ?? 0}/${series?.points?.length ?? 0}`
        ];

        for (const value of values) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.appendChild(cell);
        }

        historyStatistics.appendChild(row);
    }
}


function drawHistoryChart() {
    if (!currentHistory || historyContent.hidden) {
        return;
    }

    const data = currentHistory;
    const width = historyChart.clientWidth;
    const height = historyChart.clientHeight;

    if (width < 100 || height < 100) {
        return;
    }

    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    historyChart.width = Math.round(width * dpr);
    historyChart.height = Math.round(height * dpr);

    const ctx = historyChart.getContext("2d");

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const left = 44;
    const right = 16;
    const top = 12;
    const bottom = 34;

    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;

    const x = timestamp =>
        left + (
            (timestamp - data.start)
            / (data.end - data.start)
        ) * plotWidth;

    const y = value =>
        top + (1 - value / 100) * plotHeight;

    ctx.font = "11px sans-serif";
    ctx.textBaseline = "middle";

    // Horizontal grid and percentage axis

    for (let value = 0; value <= 100; value += 25) {
        const py = y(value);

        ctx.strokeStyle = "#334155";
        ctx.lineWidth = 1;

        ctx.beginPath();
        ctx.moveTo(left, py);
        ctx.lineTo(width - right, py);
        ctx.stroke();

        ctx.fillStyle = "#94a3b8";
        ctx.textAlign = "right";
        ctx.fillText(`${value}%`, left - 7, py);
    }

    // Time axis

    const ticks = width < 500 ? 2 : 4;

    const formatter = new Intl.DateTimeFormat(
        "es-AR",
        data.period === "7d"
            ? { day: "2-digit", month: "2-digit" }
            : { hour: "2-digit", minute: "2-digit" }
    );

    for (let i = 0; i <= ticks; i++) {
        const timestamp = data.start
            + (data.end - data.start) * i / ticks;

        ctx.fillStyle = "#94a3b8";

        ctx.textAlign = i === 0
            ? "left"
            : i === ticks ? "right" : "center";

        ctx.fillText(
            formatter.format(new Date(timestamp * 1000)),
            x(timestamp),
            height - 14
        );
    }

    // Metric lines

    for (const metric of historicalMetrics) {
        const points = data.series[metric.key]?.points || [];

        ctx.strokeStyle = metric.color;
        ctx.lineWidth = 2;
        ctx.beginPath();

        let connected = false;

        for (const point of points) {
            const valid = Number.isFinite(point.value)
                && point.value >= 0
                && point.value <= 100;

            if (!valid) {
                connected = false;
                continue;
            }

            if (connected) {
                ctx.lineTo(x(point.timestamp), y(point.value));
            } else {
                ctx.moveTo(x(point.timestamp), y(point.value));
            }

            connected = true;
        }

        ctx.stroke();

        ctx.fillStyle = metric.color;

        for (const point of points) {
            if (
                !Number.isFinite(point.value)
                || point.value < 0
                || point.value > 100
            ) {
                continue;
            }

            ctx.beginPath();
            ctx.arc(
                x(point.timestamp),
                y(point.value),
                1.7,
                0,
                Math.PI * 2
            );
            ctx.fill();
        }
    }
}


async function loadHistory() {
    if (!currentSession || historyRefresh.disabled) {
        return;
    }

    const session = currentSession;
    const period = historyPeriod.value;
    const hostname = historyHost.value;

    historyRefresh.disabled = true;
    historyPeriod.disabled = true;
    historyHost.disabled = true;

    currentHistory = null;
    historyContent.hidden = true;

    historyMessage.textContent =
        "Consultando métricas históricas...";

    try {
        const response = await authFetch(
            "/api/v1/monitoring/history?period="
            + encodeURIComponent(period)
            + "&hostname=" + encodeURIComponent(hostname)
        );

        if (!response.ok) {
            throw new Error("History unavailable");
        }

        const data = await response.json();

        if (currentSession !== session) {
            return;
        }

        if (data.status === "disabled") {
            historyMessage.textContent =
                "Monitoreo histórico deshabilitado en este entorno.";
            return;
        }

        if (
            data.status !== "ok"
            || data.hostname !== hostname
            || !data.series
            || !Number.isFinite(data.start)
            || !Number.isFinite(data.end)
            || data.end <= data.start
        ) {
            throw new Error("Invalid history");
        }

        currentHistory = data;

        renderHistoryStatistics(data);

        historyContent.hidden = false;

        drawHistoryChart();

        historyMessage.textContent =
            `Prometheus · Intervalo: ${data.step_seconds} s`
            + " · Estadísticas de las muestras disponibles";

    } catch (error) {
        if (currentSession === session) {
            historyMessage.textContent =
                "No se pudieron obtener las métricas históricas.";
        }

    } finally {
        historyRefresh.disabled = false;
        historyPeriod.disabled = false;
        historyHost.disabled = false;
    }
}

historyRefresh.addEventListener("click", loadHistory);
historyPeriod.addEventListener("change", loadHistory);
historyHost.addEventListener("change", loadHistory);

window.addEventListener("resize", drawHistoryChart);


// Infrastructure alerts

const alertsRefresh = document.getElementById("alerts-refresh");
const alertsMessage = document.getElementById("alerts-message");
const alertsContent = document.getElementById("alerts-content");
const alertsEmpty = document.getElementById("alerts-empty");
const alertsDetails = document.getElementById("alerts-details");
const alertsTable = document.getElementById("alerts-table");

function renderAlerts(items) {
    const firing = items.filter(item => item.state === "firing");
    const pending = items.filter(item => item.state === "pending");

    document.getElementById("alerts-critical").textContent =
        firing.filter(item => item.severity === "critical").length;

    document.getElementById("alerts-warning").textContent =
        firing.filter(item => item.severity === "warning").length;

    document.getElementById("alerts-pending").textContent =
        pending.length;

    alertsTable.replaceChildren();

    for (const alert of items) {
        const row = document.createElement("tr");

        const severity = {
            critical: "Crítica",
            warning: "Advertencia",
            info: "Informativa",
            unknown: "Desconocida",
        }[alert.severity] || "Desconocida";

        const date = new Date(alert.active_at);

        const values = [
            alert.name,
            alert.job || "General",
            severity,
            alert.state === "firing" ? "Activa" : "Pendiente",
            alert.summary || "—",
            Number.isNaN(date.getTime())
                ? "—"
                : date.toLocaleString("es-AR"),
        ];

        for (const value of values) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.appendChild(cell);
        }

        alertsTable.appendChild(row);
    }

    alertsEmpty.hidden = items.length !== 0;
    alertsDetails.hidden = items.length === 0;

    alertsMessage.textContent =
        `Prometheus · ${firing.length} activas · `
        + `${pending.length} pendientes · `
        + new Date().toLocaleTimeString("es-AR");

    alertsContent.hidden = false;
}


async function loadAlerts() {
    if (!currentSession || alertsRefresh.disabled) {
        return;
    }

    const session = currentSession;

    alertsRefresh.disabled = true;
    alertsContent.hidden = true;
    alertsTable.replaceChildren();

    alertsMessage.textContent = "Consultando Prometheus...";

    try {
        const response = await authFetch(
            "/api/v1/monitoring/alerts"
        );

        if (!response.ok) {
            throw new Error("Alerts unavailable");
        }

        const data = await response.json();

        if (currentSession !== session) {
            return;
        }

        if (data.status === "disabled") {
            alertsMessage.textContent =
                "Alertas deshabilitadas en este entorno.";
            return;
        }

        if (
            data.status !== "ok"
            || !Array.isArray(data.alerts)
        ) {
            throw new Error("Invalid alerts response");
        }

        renderAlerts(data.alerts);

    } catch (error) {
        if (currentSession === session) {
            alertsContent.hidden = true;
            alertsMessage.textContent =
                "No se pudieron obtener las alertas de Prometheus.";
        }

    } finally {
        alertsRefresh.disabled = false;
    }
}

alertsRefresh.addEventListener("click", loadAlerts);


// Application logs

const logsRefresh = document.getElementById("logs-refresh");
const logsPeriod = document.getElementById("logs-period");
const logsSeverity = document.getElementById("logs-severity");
const logsHealth = document.getElementById("logs-health");
const logsAuto = document.getElementById("logs-auto");
const logsMessage = document.getElementById("logs-message");
const logsContent = document.getElementById("logs-content");
const logsDetails = document.getElementById("logs-details");
const logsEmpty = document.getElementById("logs-empty");
const logsTable = document.getElementById("logs-table");

function renderApplicationLogs(items) {
    logsTable.replaceChildren();

    for (const level of ["info", "warning", "error"]) {
        document.getElementById(`logs-${level}`).textContent =
            items.filter(item => item.severity === level).length;
    }

    for (const item of items) {
        const row = document.createElement("tr");
        const date = new Date(item.timestamp_ms);

        const severity = ["info", "warning", "error"].includes(
            item.severity
        ) ? item.severity : "unknown";

        const values = [
            Number.isNaN(date.getTime())
                ? "—"
                : date.toLocaleString("es-AR"),
            severity.toUpperCase(),
            item.method,
            item.route === "-" ? "—" : item.route,
            item.status,
            `${item.duration_ms} ms`,
        ];

        values.forEach((value, index) => {
            const cell = document.createElement("td");

            cell.textContent = value;

            if (index === 1) {
                cell.className = `log-${severity}`;
            }

            if (index === 4) {
                cell.className =
                    item.status >= 500 ? "log-error"
                    : item.status >= 400 ? "log-warning"
                    : "log-success";
            }

            row.appendChild(cell);
        });

        logsTable.appendChild(row);
    }

    logsEmpty.hidden = items.length !== 0;
    logsDetails.hidden = items.length === 0;
    logsContent.hidden = false;

    logsMessage.textContent =
        `Loki · ${items.length} registros (máximo 100) · `
        + new Date().toLocaleTimeString("es-AR");
}


async function loadApplicationLogs() {
    if (!currentSession || logsRefresh.disabled) {
        return;
    }

    const session = currentSession;

    logsRefresh.disabled = true;
    logsPeriod.disabled = true;
    logsSeverity.disabled = true;
    logsHealth.disabled = true;

    logsContent.hidden = true;
    logsTable.replaceChildren();
    logsMessage.textContent = "Consultando Loki...";

    const params = new URLSearchParams({
        period: logsPeriod.value,
        severity: logsSeverity.value,
        include_health: String(logsHealth.checked),
    });

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);

    try {
        const response = await authFetch(
            `/api/v1/monitoring/logs?${params}`,
            {signal: controller.signal}
        );

        if (!response.ok) {
            throw new Error("Logs unavailable");
        }

        const data = await response.json();

        if (currentSession !== session) {
            return;
        }

        if (data.status === "disabled") {
            logsAuto.checked = false;
            logsAuto.disabled = true;
            logsMessage.textContent =
                "Logs deshabilitados en este entorno.";
            return;
        }

        if (
            data.status !== "ok"
            || !Array.isArray(data.logs)
            || data.logs.length > 100
        ) {
            throw new Error("Invalid logs response");
        }

        logsAuto.disabled = false;
        renderApplicationLogs(data.logs);

    } catch (error) {
        if (currentSession === session) {
            logsContent.hidden = true;
            logsMessage.textContent =
                "No se pudieron obtener los logs de Loki.";
        }

    } finally {
        clearTimeout(timeout);

        logsRefresh.disabled = false;
        logsPeriod.disabled = false;
        logsSeverity.disabled = false;
        logsHealth.disabled = false;
    }
}

logsRefresh.addEventListener("click", loadApplicationLogs);

for (const control of [logsPeriod, logsSeverity, logsHealth]) {
    control.addEventListener("change", loadApplicationLogs);
}

setInterval(() => {
    if (currentSession && logsAuto.checked && !document.hidden) {
        void loadApplicationLogs();
    }
}, 30000);


initializeDashboard();
