// The two small behaviours of the user guide. Everything else is plain HTML
// and CSS, so the guide also works with JavaScript switched off.

// 1. Click a picture to see it large; click again (or press Escape) to close.
const zoom = document.querySelector(".zoom");
const zoomImage = zoom.querySelector("img");

document.querySelectorAll("figure img").forEach((picture) => {
  picture.addEventListener("click", () => {
    zoomImage.src = picture.src;
    zoom.hidden = false;
  });
});
zoom.addEventListener("click", () => { zoom.hidden = true; });
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") zoom.hidden = true;
});

// 2. Highlight in the list on the left the chapter that is on screen.
//    The browser tells us when a chapter enters the upper part of the window.
const links = new Map(); // chapter id -> its link in the list
document.querySelectorAll('.chapters a[href^="#"]').forEach((link) => {
  links.set(link.getAttribute("href").slice(1), link);
});

const watcher = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      links.forEach((link) => link.classList.remove("here"));
      links.get(entry.target.id)?.classList.add("here");
    });
  },
  { rootMargin: "-10% 0px -75% 0px" } // "on screen" = in the upper quarter
);
links.forEach((_, id) => {
  const chapter = document.getElementById(id);
  if (chapter) watcher.observe(chapter);
});

// 3. On a narrow screen the chapter list opens with a button and closes
//    again when a chapter is chosen.
const list = document.querySelector(".chapters");
document.querySelector(".menu-button").addEventListener("click", () => list.classList.toggle("open"));
list.addEventListener("click", (event) => {
  if (event.target.tagName === "A") list.classList.remove("open");
});
