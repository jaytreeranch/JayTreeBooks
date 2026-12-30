/* Auto-sync Short Mysteries episodes from data/youtube-sync.json (progressive enhancement). */
(() => {
  "use strict";
  const body = document.body;
  if (!body) return;
  const root = body.dataset.jtRoot || "";
  if (!/^https?:$/.test(location.protocol)) return;

  const syncUrl = root + "data/youtube-sync.json";
  const ALLOWED_YT_HOSTS = new Set(["www.youtube.com", "youtube.com", "youtu.be"]);

  function safeYoutubeUrl(raw, fallbackId) {
    try {
      const parsed = new URL(String(raw || ""));
      if (parsed.protocol === "https:" && ALLOWED_YT_HOSTS.has(parsed.hostname)) {
        return parsed.toString();
      }
    } catch (_) {}
    if (fallbackId && /^[A-Za-z0-9_-]{6,20}$/.test(fallbackId)) {
      return "https://youtube.com/shorts/" + fallbackId;
    }
    return "https://www.youtube.com/@JayTreeBooks";
  }

  function cleanEpisodeTitle(rawTitle, epNum) {
    const text = String(rawTitle || "").split("|")[0].trim();
    return text || ("Episode " + epNum);
  }

  function renderEpisodeCard(ep, showSlug) {
    const num = Number(ep.episode || ep.number || 0);
    const vid = String(ep.video_id || "");
    const href = safeYoutubeUrl(ep.url, vid);
    const title = cleanEpisodeTitle(ep.title, num);
    const thumb = ep.cover
      ? (root + String(ep.cover).replace(/^\/+/, ""))
      : (vid ? `https://i.ytimg.com/vi/${encodeURIComponent(vid)}/hqdefault.jpg` : "");

    const article = document.createElement("article");
    article.className = "jt-ep-card";
    article.dataset.episode = String(num);
    if (vid) article.dataset.videoId = vid;

    if (thumb) {
      const img = document.createElement("img");
      img.src = thumb;
      img.alt = `Season 1 Episode ${num}: ${title}`;
      img.width = 540;
      img.height = 960;
      img.loading = "lazy";
      img.decoding = "async";
      article.appendChild(img);
    }

    const header = document.createElement("header");
    const badge = document.createElement("small");
    badge.textContent = `Season 1 · Episode ${num}`;
    const h3 = document.createElement("h3");
    h3.textContent = title;
    header.append(badge, h3);
    article.appendChild(header);

    const p = document.createElement("p");
    p.textContent = ep.hook
      ? String(ep.hook)
      : `Watch Episode ${num} on @JayTreeBooks and subscribe for the next part.`;
    article.appendChild(p);

    const footer = document.createElement("div");
    footer.className = "jt-card-footer";
    const a = document.createElement("a");
    a.className = "jt-btn youtube";
    a.href = href;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.dataset.track = "short_mysteries_episode_click";
    a.dataset.book = showSlug;
    a.dataset.placement = `short_mysteries_s1e${String(num).padStart(2, "0")}`;
    a.textContent = `Watch Ep ${num} on YouTube`;
    footer.appendChild(a);
    article.appendChild(footer);

    return article;
  }

  function applySync(registry) {
    const shows = (registry && registry.short_mysteries) || {};
    if (!shows || typeof shows !== "object") return;

    Object.entries(shows).forEach(([slug, showData]) => {
      const s1 = showData && showData.seasons && (showData.seasons["1"] || showData.seasons[1]);
      const episodes = Array.isArray(s1 && s1.episodes) ? s1.episodes : [];
      if (!episodes.length) return;

      const sorted = [...episodes]
        .filter(ep => Number(ep.episode) > 0 && ep.video_id)
        .sort((a, b) => Number(a.episode) - Number(b.episode));
      if (!sorted.length) return;

      const count = sorted.length;
      const latest = sorted[sorted.length - 1];
      const latestNum = Number(latest.episode);
      const latestUrl = safeYoutubeUrl(latest.url, latest.video_id);
      const latestTitle = cleanEpisodeTitle(latest.title, latestNum);

      document.querySelectorAll(`[data-sm-count="${slug}"]`).forEach(el => {
        const planned = Number(el.dataset.smPlanned || 20);
        el.textContent = `${count} of ${planned} episodes live now`;
      });

      document.querySelectorAll(`[data-sm-next="${slug}"]`).forEach(el => {
        const planned = Number(el.dataset.smPlanned || 20);
        if (latestNum >= planned) {
          el.textContent = `All ${planned} Season 1 episodes are streaming now on YouTube.`;
        } else {
          el.textContent = `Episode ${latestNum + 1} of ${planned} is next — subscribe on YouTube so you don't miss the drop.`;
        }
      });

      document.querySelectorAll(`[data-sm-latest-link="${slug}"]`).forEach(el => {
        el.href = latestUrl;
        el.textContent = `Watch Latest (Ep ${latestNum}: ${latestTitle}) →`;
      });

      // Append any newly published episodes beyond what is statically rendered
      const grid = document.querySelector(`[data-sm-episode-grid="${slug}"]`);
      if (grid) {
        const existingNums = new Set(
          Array.from(grid.querySelectorAll("[data-episode]")).map(node => Number(node.dataset.episode))
        );
        for (const ep of sorted) {
          const num = Number(ep.episode);
          if (!existingNums.has(num)) {
            grid.appendChild(renderEpisodeCard(ep, slug));
            existingNums.add(num);
          }
        }
      }

      // If an upcoming realistic show now has live episodes, flip its badge & CTA
      const upcomingCard = document.querySelector(`[data-sm-upcoming="${slug}"]`);
      if (upcomingCard && count > 0) {
        const badge = upcomingCard.querySelector(".jt-watch-badge");
        if (badge) {
          badge.classList.remove("realistic");
          badge.classList.add("live");
          badge.textContent = `Realistic Look · ${count} Ep${count === 1 ? "" : "s"} Live Now`;
        }
        const cta = upcomingCard.querySelector("[data-sm-upcoming-cta]");
        if (cta) {
          cta.href = latestUrl;
          cta.textContent = `Watch Ep ${latestNum} on YouTube`;
        }
      }
    });
  }

  fetch(syncUrl, { cache: "no-cache" })
    .then(res => (res.ok ? res.json() : null))
    .then(data => { if (data) applySync(data); })
    .catch(() => { /* Static HTML remains complete offline. */ });
})();
