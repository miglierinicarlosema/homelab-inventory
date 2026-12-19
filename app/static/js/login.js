const form = document.getElementById("login-form");
const button = document.getElementById("login-button");
const message = document.getElementById("login-message");
const password = document.getElementById("password");

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (button.disabled) {
        return;
    }

    button.disabled = true;
    button.textContent = "Ingresando...";
    message.textContent = "";

    try {
        const data = new FormData(form);

        const response = await fetch("/api/v1/auth/login", {
            method: "POST",
            credentials: "same-origin",
            cache: "no-store",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                username: data.get("username"),
                password: data.get("password"),
            }),
        });

        if (response.status === 401) {
            throw new Error("Usuario o contraseña incorrectos.");
        }

        if (response.status === 429) {
            throw new Error("Intenta nuevamente en unos segundos.");
        }

        if (!response.ok) {
            throw new Error("No se pudo iniciar sesión.");
        }

        password.value = "";
        window.location.replace("/ui/");

    } catch (error) {
        message.textContent = error.message;
        password.value = "";

    } finally {
        button.disabled = false;
        button.textContent = "Ingresar";
    }
});
