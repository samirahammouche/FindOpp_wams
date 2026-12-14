
document.addEventListener("DOMContentLoaded", () => {
    const SAVED_KEY = "findopp.saved";

    const saveButton = document.getElementById("save-event");
    const shareButton = document.getElementById("share-event");
    const toast = document.getElementById("event-toast");

    if (!saveButton) return;

    const eventId = Number(saveButton.dataset.eventId);

    function readSaved() {
        try {
            return JSON.parse(localStorage.getItem(SAVED_KEY)) || [];
        } catch {
            return [];
        }
    }

    function showToast(message) {
        if (!toast) return;

        toast.textContent = message;
        toast.hidden = false;

        clearTimeout(window.eventToastTimer);

        window.eventToastTimer = setTimeout(() => {
            toast.hidden = true;
        }, 2000);
    }

    function updateSaveButton(saved) {
        saveButton.classList.toggle("is-on", saved);
        saveButton.setAttribute("aria-pressed", String(saved));

        const label = saveButton.querySelector("span");
        if (label) {
            label.textContent = saved ? "Saved" : "Save";
        }
    }

    // Initialize saved state
    updateSaveButton(readSaved().includes(eventId));

    // Save / remove event
    saveButton.addEventListener("click", () => {
        const list = readSaved();

        const next = list.includes(eventId)
            ? list.filter(id => id !== eventId)
            : [...list, eventId];

        localStorage.setItem(SAVED_KEY, JSON.stringify(next));

        const saved = next.includes(eventId);

        updateSaveButton(saved);

        showToast(saved ? "Saved" : "Removed from saved");
    });

    // Share event
    if (shareButton) {
        shareButton.addEventListener("click", async () => {
            const data = {
                title: document.title,
                url: window.location.href
            };

            if (navigator.share) {
                try {
                    await navigator.share(data);
                } catch {
                    // User cancelled sharing.
                }

                return;
            }

            try {
                await navigator.clipboard.writeText(data.url);
                showToast("Link copied");
            } catch {
                showToast("Could not copy the link");
            }
        });
    }
});
