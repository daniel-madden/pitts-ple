const key = "pitts-draft-v1";
const files = [
  "index.html",
  "style.css",
  "main.js",
  "three.js",
  "view.js",
  "deliver.js",
  "offline.js",
  "icon.png",
  "icon512.png",
  "app.webmanifest",
];
self.addEventListener("install", (e) =>
  e.waitUntil(caches.open(key).then((c) => c.addAll(files))),
);
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (
    e.request.method !== "GET" ||
    !files.some((f) => new URL(f, self.registration.scope).href === url.href)
  )
    return;
  e.respondWith(
    fetch(e.request).catch(async () =>
      (await caches.open(key)).match(e.request),
    ),
  );
});
