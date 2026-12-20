// Authentication

let currentSession = null;

function redirectToLogin() {
    currentSession = null;

    document.getElementById("inventory-content").hidden = true;
    document.getElementById("session-info").hidden = true;

    document.getElementById("devices-table").replaceChildren();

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

function renderMonitoringMetric(name, value) {
    const element = document.getElementById(
        `monitoring-${name}`
    );

    const bar = document.getElementById(
        `monitoring-${name}-bar`
    );

    const valid = Number.isFinite(value)
        && value >= 0 && value <= 100;

    element.textContent = valid
        ? `${value.toFixed(1)}%`
        : "—";

    bar.hidden = !valid;
    bar.value = valid ? value : 0;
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

        const host = result.hosts?.[0];

        if (!host) {
            monitoringMessage.textContent =
                "No hay equipos monitorizados.";
            return;
        }

        document.getElementById(
            "monitoring-hostname"
        ).textContent = host.hostname;

        const hostStatus = document.getElementById(
            "monitoring-status"
        );

        hostStatus.className = "status";

        if (host.status === "online") {
            hostStatus.textContent = "Online";
            hostStatus.classList.add("online");
        } else if (host.status === "offline") {
            hostStatus.textContent = "Offline";
            hostStatus.classList.add("offline");
        } else {
            hostStatus.textContent = "Desconocido";
        }

        renderMonitoringMetric("cpu", host.cpu_percent);
        renderMonitoringMetric("memory", host.memory_percent);
        renderMonitoringMetric("disk", host.disk_percent);

        document.getElementById(
            "monitoring-uptime"
        ).textContent = Number.isFinite(host.uptime_hours)
            ? `${host.uptime_hours.toFixed(2)} h`
            : "—";

        monitoringMessage.textContent =
            "Prometheus · Actualizado: " +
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
        void loadContainerMonitoring();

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

initializeDashboard();
