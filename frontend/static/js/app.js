(() => {
  document.querySelectorAll("[data-placa]").forEach((input) => {
    input.addEventListener("input", () => {
      const characters = input.value.toUpperCase().replace(/[^A-Z0-9]/g, "");
      let placa = "";

      for (const character of characters) {
        const esperaLetra = placa.length < 3 || placa.length === 5;
        if (esperaLetra ? /[A-Z]/.test(character) : /[0-9]/.test(character)) {
          placa += character;
        }
        if (placa.length === 6) break;
      }

      input.value = placa;
    });
  });

  const passwordForms = document.querySelectorAll("form");

  passwordForms.forEach((form) => {
    const password = form.querySelector('[name="password"], [name="nueva"], [name="clave"]');
    const confirmation = form.querySelector('[name="confirmar"], [name="confirmarClave"]');

    if (!password || !confirmation) return;

    const validateConfirmation = () => {
      const mismatch =
        confirmation.value !== "" && confirmation.value !== password.value;
      confirmation.setCustomValidity(
        mismatch ? "Las contraseñas no coinciden." : "",
      );

      if (mismatch) {
        confirmation.setAttribute("aria-invalid", "true");
      } else {
        confirmation.removeAttribute("aria-invalid");
      }
    };

    password.addEventListener("input", validateConfirmation);
    confirmation.addEventListener("input", validateConfirmation);
  });

  document.querySelectorAll("form.logout-form").forEach((form) => {
    form.addEventListener("submit", () => sessionStorage.removeItem("sigaToken"));
  });

  const notificationWrap = document.querySelector(".notification-wrap");
  if (notificationWrap) {
    const notificationButton = notificationWrap.querySelector(".notification-toggle");
    const notificationMenu = notificationWrap.querySelector(".notification-menu");
    const notificationList = notificationWrap.querySelector(".notification-list");
    const notificationCount = notificationWrap.querySelector(".notification-count");
    const endpoint = notificationWrap.dataset.notificationsUrl;

    const showMessage = (message) => {
      notificationList.replaceChildren();
      const paragraph = document.createElement("p");
      paragraph.className = "notification-message";
      paragraph.textContent = message;
      notificationList.append(paragraph);
    };

    const loadNotifications = async () => {
      try {
        const response = await fetch(endpoint, {
          headers: { Accept: "application/json" },
          credentials: "same-origin",
        });
        if (!response.ok) {
          throw new Error("No se pudieron cargar las notificaciones.");
        }
        const data = await response.json();
        const items = Array.isArray(data.notificaciones) ? data.notificaciones : [];
        notificationCount.textContent = data.total > 99 ? "99+" : String(data.total || 0);
        notificationCount.hidden = !data.total;
        if (!items.length) {
          showMessage("No tienes servicios pendientes o asignados.");
          return;
        }

        notificationList.replaceChildren();
        items.forEach((item) => {
          const link = document.createElement("a");
          link.className = "notification-item";
          link.href = item.url;

          const title = document.createElement("span");
          title.className = "notification-item-title";
          title.textContent = item.titulo;
          link.append(title);

          const detail = document.createElement("span");
          detail.className = "notification-item-detail";
          detail.textContent = item.detalle;
          link.append(detail);

          const meta = document.createElement("span");
          meta.className = "notification-item-meta";
          const state = document.createElement("span");
          state.textContent = item.estado;
          const date = document.createElement("time");
          date.dateTime = item.fecha;
          const parsedDate = new Date(item.fecha);
          date.textContent = Number.isNaN(parsedDate.getTime())
            ? ""
            : parsedDate.toLocaleString("es-CO", {
                day: "2-digit",
                month: "short",
                hour: "2-digit",
                minute: "2-digit",
              });
          meta.append(state, date);
          link.append(meta);
          notificationList.append(link);
        });
      } catch (error) {
        showMessage(error.message || "Ocurrió un error al cargar las notificaciones.");
      }
    };

    notificationButton.addEventListener("click", () => {
      const abrir = notificationButton.getAttribute("aria-expanded") !== "true";
      notificationButton.setAttribute("aria-expanded", String(abrir));
      notificationMenu.hidden = !abrir;
      if (abrir) loadNotifications();
    });

    document.addEventListener("click", (event) => {
      if (notificationWrap.contains(event.target)) return;
      notificationMenu.hidden = true;
      notificationButton.setAttribute("aria-expanded", "false");
    });

    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || notificationMenu.hidden) return;
      notificationMenu.hidden = true;
      notificationButton.setAttribute("aria-expanded", "false");
      notificationButton.focus();
    });

    loadNotifications();
  }

  const menu = document.getElementById("menu-state");
  if (!menu) return;

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !menu.checked) return;

    menu.checked = false;
    const toggle = document.querySelector('label.menu-toggle[for="menu-state"]');
    if (toggle) toggle.focus();
  });

  document.querySelectorAll(".sidebar a.nav-item").forEach((link) => {
    link.addEventListener("click", () => {
      menu.checked = false;
    });
  });
})();
