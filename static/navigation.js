(() => {
    const pages = ["analytics", "products", "history", "events", "sources"];
    const links = [...document.querySelectorAll("header nav a")];
    const overviewBlocks = [...document.querySelectorAll("main > .page-heading, main > .stats")];
    const sections = pages.map(id => document.getElementById(id));
    if (sections.some(section => !section)) return;

    function navigate() {
        const hash = location.hash.slice(1);
        const page = pages.includes(hash) ? hash : "overview";
        overviewBlocks.forEach(block => { block.hidden = page !== "overview"; });
        sections.forEach(section => {
            section.hidden = !(section.id === page || (page === "overview" && section.id === "analytics"));
        });
        links.forEach(link => {
            const active = link.getAttribute("href") === "#" + page;
            link.classList.toggle("nav-active", active);
            if (active) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        });
        document.body.classList.toggle("detail-view", page !== "overview");
        window.scrollTo({top: 0, behavior: "auto"});
        requestAnimationFrame(() => window.scrollTo({top: 0, behavior: "auto"}));
    }

    document.querySelectorAll('header a[href^="#"], main .primary-button[href^="#"]').forEach(link => {
        link.addEventListener("click", event => {
            event.preventDefault();
            const hash = link.getAttribute("href");
            if (location.hash !== hash) history.pushState(null, "", hash);
            navigate();
        });
    });
    window.addEventListener("hashchange", navigate);
    window.addEventListener("popstate", navigate);
    navigate();
})();
