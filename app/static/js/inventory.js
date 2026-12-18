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

    message.textContent = devices.length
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
