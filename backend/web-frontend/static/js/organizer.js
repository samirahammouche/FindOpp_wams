/* Organizer space: the small behaviours of the pages (the pages themselves are rendered by Django). */
document.addEventListener("DOMContentLoaded", () => {
  const body = document.body;

  /* ---------- phone menu: the sidebar slides in from the left ---------- */
  const menuToggle = document.querySelector("[data-menu-toggle]");
  const backdrop = document.querySelector("[data-menu-backdrop]");
  const setMenu = (open) => {
    body.classList.toggle("menu-open", open);
    if (backdrop) backdrop.hidden = !open;
    if (menuToggle) menuToggle.setAttribute("aria-expanded", String(open));
  };
  if (menuToggle) menuToggle.addEventListener("click", () => setMenu(!body.classList.contains("menu-open")));
  if (backdrop) backdrop.addEventListener("click", () => setMenu(false));

  /* ---------- the ⋯ menu of a table row ---------- */
  const closeRowMenus = () =>
    document.querySelectorAll("[data-menu].is-open").forEach((menu) => {
      menu.classList.remove("is-open");
      menu.querySelector("[data-menu-button]").setAttribute("aria-expanded", "false");
    });
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-menu-button]");
    const wasOpen = button && button.closest("[data-menu]").classList.contains("is-open");
    closeRowMenus();
    if (button && !wasOpen) {
      button.closest("[data-menu]").classList.add("is-open");
      button.setAttribute("aria-expanded", "true");
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    closeRowMenus();
    setMenu(false);
  });

  /* ---------- confirmation before a delete ---------- */
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  /* ---------- filters of "My publications": the lists apply as soon as they change ---------- */
  document.querySelectorAll("[data-autosubmit]").forEach((select) => {
    select.addEventListener("change", () => select.form.submit());
  });

  /* ---------- messages (toasts) ---------- */
  document.querySelectorAll(".toast").forEach((toast) => {
    setTimeout(() => toast.remove(), 7000);
  });
  document.addEventListener("click", (event) => {
    const close = event.target.closest("[data-toast-close]");
    if (close) close.closest(".toast").remove();
  });

  /* ---------- Overview: the numbers count up ---------- */
  const spaced = (n) => String(Math.trunc(n)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  document.querySelectorAll("[data-count]").forEach((el) => {
    const target = Number(el.dataset.count);
    if (!Number.isFinite(target) || target <= 0 || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const start = performance.now();
    const step = (now) => {
      const progress = Math.min((now - start) / 700, 1);
      el.textContent = spaced(target * (1 - Math.pow(1 - progress, 3)));
      if (progress < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });

  /* ---------- publication form: toolbar, live preview, full view ---------- */
  const form = document.querySelector("[data-publication-form]");
  if (!form) return;

  const field = (name) => form.elements[name];
  const description = field("full_description");

  // small toolbar: simple markdown-like marks inside the text
  form.querySelectorAll("[data-format]").forEach((button) => {
    button.addEventListener("click", () => {
      const { selectionStart: start, selectionEnd: end, value } = description;
      const selected = value.slice(start, end);
      const mark = button.dataset.mark;
      let insert = selected;
      if (button.dataset.format === "wrap") insert = `${mark}${selected || "text"}${mark}`;
      if (button.dataset.format === "prefix") insert = `\n${mark}${selected}`;
      if (button.dataset.format === "link") {
        const url = window.prompt("Link address (https://…)");
        if (!url) return;
        insert = `[${selected || "link"}](${url})`;
      }
      description.value = value.slice(0, start) + insert + value.slice(end);
      description.focus();
      description.setSelectionRange(start + insert.length, start + insert.length);
      description.dispatchEvent(new Event("input", { bubbles: true }));
    });
  });

  const longDate = (iso, withYear = true) => {
    if (!iso) return "";
    const options = withYear ? { day: "numeric", month: "long", year: "numeric" } : { day: "numeric", month: "long" };
    return new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", options);
  };

  const card = document.querySelector("[data-preview-card]");
  const preview = (name) => card.querySelector(`[data-preview="${name}"]`);

  // what the form currently says, ready to display
  const current = () => {
    const checked = form.querySelector('input[name="category"]:checked');
    const amount = Number(field("amount").value);
    const plain = description.value.replace(/<[^>]*>/g, " ").trim();
    const start = field("start_date").value;
    const end = field("end_date").value;
    const deadline = field("application_deadline").value;
    return {
      category: checked ? checked.value : "hackathon",
      categoryLabel: checked ? checked.closest("label").querySelector("strong").textContent : "",
      title: field("title").value.trim() || "Publication title",
      plain,
      location: field("location").value.trim(),
      money: amount > 0 ? `${spaced(amount)} ${field("currency").value === "DZD" ? "DA" : field("currency").value}` : "",
      dates: start && end ? `${longDate(start, false)} – ${longDate(end)}` : longDate(start),
      deadline: deadline ? `Applications open until ${longDate(deadline)}` : "",
      image: field("image_url").value.trim(),
      link: field("application_link").value.trim(),
    };
  };

  let flash;
  const updatePreview = () => {
    const v = current();
    preview("category").className = `badge badge--${v.category}`;
    preview("category").textContent = v.categoryLabel;
    preview("title").textContent = v.title;
    preview("description").textContent = v.plain ? v.plain.slice(0, 160) : "Description";
    preview("location").textContent = v.location;
    preview("money").textContent = v.money;
    preview("dates").textContent = v.dates;
    preview("deadline").textContent = v.deadline;
    preview("cover").style.backgroundImage = v.image ? `url('${v.image.replace(/'/g, "%27")}')` : "";
    card.classList.add("is-updating");
    clearTimeout(flash);
    flash = setTimeout(() => card.classList.remove("is-updating"), 300);
  };
  form.querySelectorAll("[data-preview-input]").forEach((input) => {
    input.addEventListener("input", updatePreview);
    input.addEventListener("change", updatePreview);
  });
  updatePreview();

  // "View opportunity": the whole publication in a pop-up
  const dialog = document.querySelector("[data-dialog]");
  const open = document.querySelector("[data-open-dialog]");
  if (!dialog || !open) return;
  const dialogField = (name) => dialog.querySelector(`[data-dialog-field="${name}"]`);

  open.addEventListener("click", () => {
    const v = current();
    dialogField("category").className = `badge badge--${v.category}`;
    dialogField("category").textContent = v.categoryLabel;
    dialogField("title").textContent = v.title;
    dialogField("description").textContent = v.plain || "No description yet.";
    dialogField("location").textContent = v.location;
    dialogField("money").textContent = v.money;
    dialogField("dates").textContent = v.dates;
    dialogField("deadline").textContent = v.deadline;
    const cover = dialogField("cover");
    cover.style.backgroundImage = v.image ? `url('${v.image.replace(/'/g, "%27")}')` : "";
    cover.hidden = !v.image;
    const apply = dialogField("apply");
    apply.hidden = !/^https?:\/\//i.test(v.link);
    if (!apply.hidden) apply.href = v.link;
    const publicPage = dialogField("public");
    publicPage.hidden = !dialog.dataset.publicUrl;
    if (!publicPage.hidden) publicPage.href = dialog.dataset.publicUrl;
    dialog.showModal();
  });
  dialog.querySelector("[data-close-dialog]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();     // click on the dark background
  });
});
