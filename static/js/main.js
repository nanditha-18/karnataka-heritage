// Karnataka Heritage Archive — Vanilla JavaScript (DOM + fetch)

document.addEventListener("DOMContentLoaded", () => {
    setupPlacesFilters();
    setupArticlesFilters();
    setupPlaceForm();
    setupArticleForm();
    setupPhotoUpload({
        formId: "place-photo-form",
        inputId: "update-place-image",
        buttonId: "place-photo-btn",
        statusId: "place-photo-status",
        mediaContainerId: "place-media-container",
        headingId: "place-photo-heading",
        updatedHeadingText: "Update Place Photo",
        itemKey: "place",
    });
    setupPhotoUpload({
        formId: "article-photo-form",
        inputId: "update-article-image",
        buttonId: "article-photo-btn",
        statusId: "article-photo-status",
        mediaContainerId: "article-media-container",
        headingId: "article-photo-heading",
        updatedHeadingText: "Update Cover Image",
        itemKey: "article",
    });
});

// Small helper to delay search requests until typing pauses
function debounce(fn, delayMs) {
    let timerId = null;
    return (...args) => {
        clearTimeout(timerId);
        timerId = setTimeout(() => fn(...args), delayMs);
    };
}

// Safely create an element with optional className and textContent (prevents XSS)
function makeEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) {
        el.className = className;
    }
    if (text !== undefined && text !== null) {
        el.textContent = String(text);
    }
    return el;
}

// Show a status banner above a form, optionally with a safe link to the created entry
function showFormStatus(box, isError, message, linkHref, linkLabel) {
    box.textContent = "";
    box.classList.remove("is-hidden", "is-error", "is-success");
    box.classList.add(isError ? "is-error" : "is-success");

    const textSpan = makeEl("span", "", message);
    box.appendChild(textSpan);

    if (linkHref && linkLabel) {
        const link = makeEl("a", "", linkLabel);
        link.href = linkHref;
        box.appendChild(link);
    }
}

// ---------------------------------------------------------------------------
// 1. Live Search & Filtering for Places (/places -> GET /api/places)
// ---------------------------------------------------------------------------

function buildPlaceCard(place) {
    const article = makeEl("article", "heritage-card");
    const link = makeEl("a", "card-link-wrap");
    link.href = `/places/${encodeURIComponent(place.id)}`;

    if (place.image_url) {
        const media = makeEl("div", "card-media");
        const img = document.createElement("img");
        img.src = place.image_url;
        img.alt = place.name;
        img.loading = "lazy";
        media.appendChild(img);
        link.appendChild(media);
    } else {
        const plate = makeEl("div", "card-plate");
        plate.appendChild(makeEl("span", "plate-region", place.region));
        plate.appendChild(makeEl("span", "plate-district", `${place.district} District`));
        link.appendChild(plate);
    }

    const body = makeEl("div", "card-body");
    const meta = makeEl("div", "card-meta");
    meta.appendChild(makeEl("span", "meta-tag", place.category));
    meta.appendChild(makeEl("span", "meta-sep", "·"));
    meta.appendChild(makeEl("span", "meta-district", place.district));

    body.appendChild(meta);
    body.appendChild(makeEl("h2", "card-title", place.name));
    body.appendChild(makeEl("p", "card-era", place.era));
    body.appendChild(makeEl("p", "card-summary", place.short_summary));

    link.appendChild(body);
    article.appendChild(link);
    return article;
}

function setupPlacesFilters() {
    const form = document.getElementById("places-filter-form");
    const grid = document.getElementById("places-grid");
    if (!form || !grid) return;

    const searchInput = document.getElementById("place-search");
    const categorySelect = document.getElementById("place-category");
    const regionSelect = document.getElementById("place-region");
    const resetBtn = document.getElementById("places-reset-btn");
    const countLabel = document.getElementById("places-count");
    const emptyBox = document.getElementById("places-empty");

    async function fetchFilteredPlaces() {
        const params = new URLSearchParams();
        const q = searchInput.value.trim();
        const category = categorySelect.value;
        const region = regionSelect.value;

        if (q) params.set("q", q);
        if (category) params.set("category", category);
        if (region) params.set("region", region);

        const queryString = params.toString();
        const apiUrl = queryString ? `/api/places?${queryString}` : "/api/places";

        // Keep browser URL in sync so filtered views can be bookmarked
        const pageUrl = queryString ? `/places?${queryString}` : "/places";
        window.history.replaceState(null, "", pageUrl);

        try {
            const response = await fetch(apiUrl);
            if (!response.ok) return;
            const data = await response.json();

            grid.textContent = "";
            for (const place of data.places) {
                grid.appendChild(buildPlaceCard(place));
            }

            const noun = data.count === 1 ? "place" : "places";
            countLabel.textContent = `Showing ${data.count} heritage ${noun}`;
            emptyBox.classList.toggle("is-hidden", data.count > 0);
        } catch (err) {
            console.error("Could not load places:", err);
        }
    }

    const debouncedFetch = debounce(fetchFilteredPlaces, 220);
    searchInput.addEventListener("input", debouncedFetch);
    categorySelect.addEventListener("change", fetchFilteredPlaces);
    regionSelect.addEventListener("change", fetchFilteredPlaces);

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        fetchFilteredPlaces();
    });

    resetBtn.addEventListener("click", () => {
        searchInput.value = "";
        categorySelect.value = "";
        regionSelect.value = "";
        fetchFilteredPlaces();
    });
}

// ---------------------------------------------------------------------------
// 2. Live Search & Filtering for Articles (/articles -> GET /api/articles)
// ---------------------------------------------------------------------------

function buildArticleCard(article) {
    const card = makeEl("article", "journal-card");
    const link = makeEl("a", "card-link-wrap");
    link.href = `/articles/${encodeURIComponent(article.id)}`;

    if (article.image_url) {
        const media = makeEl("div", "card-media");
        const img = document.createElement("img");
        img.src = article.image_url;
        img.alt = article.title;
        img.loading = "lazy";
        media.appendChild(img);
        link.appendChild(media);
    }

    const body = makeEl("div", "card-body");
    const meta = makeEl("div", "card-meta");
    meta.appendChild(makeEl("span", "meta-tag", article.topic));
    meta.appendChild(makeEl("span", "meta-sep", "·"));
    meta.appendChild(makeEl("span", "", article.author));

    body.appendChild(meta);
    body.appendChild(makeEl("h2", "card-title", article.title));

    if (article.subtitle) {
        body.appendChild(makeEl("p", "card-summary", article.subtitle));
    }
    if (article.related_place) {
        body.appendChild(makeEl("p", "card-related", `Site focus: ${article.related_place}`));
    }

    link.appendChild(body);
    card.appendChild(link);
    return card;
}

function setupArticlesFilters() {
    const form = document.getElementById("articles-filter-form");
    const grid = document.getElementById("articles-grid");
    if (!form || !grid) return;

    const searchInput = document.getElementById("article-search");
    const topicSelect = document.getElementById("article-topic");
    const resetBtn = document.getElementById("articles-reset-btn");
    const countLabel = document.getElementById("articles-count");
    const emptyBox = document.getElementById("articles-empty");

    async function fetchFilteredArticles() {
        const params = new URLSearchParams();
        const q = searchInput.value.trim();
        const topic = topicSelect.value;

        if (q) params.set("q", q);
        if (topic) params.set("topic", topic);

        const queryString = params.toString();
        const apiUrl = queryString ? `/api/articles?${queryString}` : "/api/articles";
        const pageUrl = queryString ? `/articles?${queryString}` : "/articles";
        window.history.replaceState(null, "", pageUrl);

        try {
            const response = await fetch(apiUrl);
            if (!response.ok) return;
            const data = await response.json();

            grid.textContent = "";
            for (const item of data.articles) {
                grid.appendChild(buildArticleCard(item));
            }

            const noun = data.count === 1 ? "article" : "articles";
            countLabel.textContent = `Showing ${data.count} ${noun}`;
            emptyBox.classList.toggle("is-hidden", data.count > 0);
        } catch (err) {
            console.error("Could not load articles:", err);
        }
    }

    const debouncedFetch = debounce(fetchFilteredArticles, 220);
    searchInput.addEventListener("input", debouncedFetch);
    topicSelect.addEventListener("change", fetchFilteredArticles);

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        fetchFilteredArticles();
    });

    resetBtn.addEventListener("click", () => {
        searchInput.value = "";
        topicSelect.value = "";
        fetchFilteredArticles();
    });
}

// ---------------------------------------------------------------------------
// 3. Submit Add Place Form (/places/add -> POST /api/places)
// ---------------------------------------------------------------------------

function setupPlaceForm() {
    const form = document.getElementById("add-place-form");
    if (!form) return;

    const statusBox = document.getElementById("place-form-status");
    const submitBtn = document.getElementById("place-submit-btn");

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        submitBtn.disabled = true;
        submitBtn.textContent = "Saving...";

        const formData = new FormData(form);

        try {
            const response = await fetch("/api/places", {
                method: "POST",
                body: formData,
            });
            const data = await response.json();

            if (!response.ok) {
                showFormStatus(statusBox, true, data.error || "Could not save place.");
                return;
            }

            form.reset();
            showFormStatus(
                statusBox,
                false,
                "Heritage place saved to the archive.",
                `/places/${encodeURIComponent(data.place.id)}`,
                "View place page"
            );
        } catch (err) {
            showFormStatus(statusBox, true, "Network error while saving. Please try again.");
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = "Save Heritage Place";
        }
    });
}

// ---------------------------------------------------------------------------
// 4. Submit Write Article Form (/articles/write -> POST /api/articles)
// ---------------------------------------------------------------------------

function setupArticleForm() {
    const form = document.getElementById("write-article-form");
    if (!form) return;

    const statusBox = document.getElementById("article-form-status");
    const submitBtn = document.getElementById("article-submit-btn");

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        submitBtn.disabled = true;
        submitBtn.textContent = "Publishing...";

        const formData = new FormData(form);

        try {
            const response = await fetch("/api/articles", {
                method: "POST",
                body: formData,
            });
            const data = await response.json();

            if (!response.ok) {
                showFormStatus(statusBox, true, data.error || "Could not publish article.");
                return;
            }

            form.reset();
            showFormStatus(
                statusBox,
                false,
                "Article published to the journal.",
                `/articles/${encodeURIComponent(data.article.id)}`,
                "Read published article"
            );
        } catch (err) {
            showFormStatus(statusBox, true, "Network error while publishing. Please try again.");
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = "Publish Article";
        }
    });
}

// ---------------------------------------------------------------------------
// 5. Add or Update Image for Existing Places & Articles
// ---------------------------------------------------------------------------

function setupPhotoUpload(config) {
    const form = document.getElementById(config.formId);
    if (!form) return;

    const fileInput = document.getElementById(config.inputId);
    const submitBtn = document.getElementById(config.buttonId);
    const statusBox = document.getElementById(config.statusId);
    const mediaContainer = document.getElementById(config.mediaContainerId);
    const heading = document.getElementById(config.headingId);
    const defaultLabel = submitBtn.textContent;

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        if (!fileInput.files || fileInput.files.length === 0) {
            showFormStatus(statusBox, true, "Please choose a JPG, PNG, or WEBP image first.");
            return;
        }

        submitBtn.disabled = true;
        submitBtn.textContent = "Uploading...";

        const formData = new FormData(form);

        try {
            const response = await fetch(form.dataset.endpoint, {
                method: "POST",
                body: formData,
            });
            const data = await response.json();

            if (!response.ok) {
                showFormStatus(statusBox, true, data.error || "Could not upload image.");
                return;
            }

            const record = data[config.itemKey];
            if (record && record.image_url && mediaContainer) {
                const figure = makeEl("figure", "detail-figure fade-in");
                const img = document.createElement("img");
                img.src = record.image_url;
                img.alt = form.dataset.alt || "Uploaded heritage photograph";
                figure.appendChild(img);

                mediaContainer.textContent = "";
                mediaContainer.appendChild(figure);
            }

            if (heading && config.updatedHeadingText) {
                heading.textContent = config.updatedHeadingText;
            }

            form.reset();
            showFormStatus(statusBox, false, data.message || "Image saved.");
        } catch (err) {
            showFormStatus(statusBox, true, "Network error while uploading image.");
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = defaultLabel;
        }
    });
}
