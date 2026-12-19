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

        actions.appendChild(actionGroup);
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
            const response = await fetch(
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
loadDevices();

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

        const response = await fetch(url, {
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
        const response = await fetch(`${API}/${device.id}`, {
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
