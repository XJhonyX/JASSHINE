(() => {
  const form = document.querySelector("[data-auth-action]");
  const message = document.getElementById("auth-message");
  if (!form || !message) return;

  const showMessage = (text, kind = "error") => {
    message.textContent = text;
    message.className = `flash ${kind}`;
    message.hidden = false;
  };

  const send = async (payload) => {
    const response = await fetch(form.dataset.apiUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    return { response, result };
  };

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;

    const action = form.dataset.authAction;
    const data = new FormData(form);
    let payload;
    if (action === "login") {
      const selectedRole = form.querySelector('[name="rol"]:checked');
      if (!selectedRole) {
        showMessage("Por favor selecciona tu tipo de usuario antes de ingresar.", "info");
        return;
      }
      payload = {
        usuario: data.get("email"),
        clave: data.get("password"),
        tipoUsuario: selectedRole.value,
        recordarDispositivo: data.has("recordarDispositivo"),
      };
    } else if (action === "registro") {
      payload = {
        tipoUsuario: "cliente",
        nombreCompleto: data.get("nombre"),
        documento: data.get("documento"),
        correo: data.get("email"),
        clave: data.get("password"),
        confirmarClave: data.get("confirmar"),
      };
    } else if (action === "recuperar") {
      payload = { correo: data.get("email") };
    } else if (action === "restablecer") {
      payload = {
        token: data.get("token") || new URLSearchParams(location.search).get("token") || "",
        nuevaClave: data.get("password"),
        confirmarClave: data.get("confirmar"),
      };
    } else {
      return;
    }

    const button = form.querySelector('[type="submit"]');
    if (button) button.disabled = true;
    try {
      const { result } = await send(payload);
      if (!result.exito) {
        showMessage(result.mensaje || "No fue posible completar la solicitud.");
        return;
      }

      if (action === "login") {
        const token = result.datos && result.datos.token;
        if (!token) {
          showMessage("El servidor no devolvió un token de acceso.");
          return;
        }
        sessionStorage.setItem("sigaToken", token);
        const profileResponse = await fetch(form.dataset.profileUrl, {
          headers: { Authorization: `Bearer ${token}` },
          credentials: "same-origin",
        });
        const profile = await profileResponse.json();
        if (!profile.exito) {
          sessionStorage.removeItem("sigaToken");
          showMessage(profile.mensaje || "No se pudo validar la sesión.");
          return;
        }
        window.location.assign("/inicio/");
        return;
      }

      if (action === "restablecer") {
        form.hidden = true;
        document.getElementById("reset-title").textContent = "¡Contraseña actualizada!";
        history.replaceState(null, "", window.location.pathname);
        showMessage(result.mensaje, "ok");
        return;
      }

      showMessage(result.mensaje, "ok");
      if (action === "registro") {
        sessionStorage.removeItem("sigaToken");
        window.location.assign("/inicio/");
      }
    } catch (error) {
      showMessage("No se pudo conectar con el servidor. Inténtalo de nuevo.");
    } finally {
      if (button) button.disabled = false;
    }
  });
})();
