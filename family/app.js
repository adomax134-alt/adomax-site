document.addEventListener("DOMContentLoaded", () => {
  const familyCodeInput = document.getElementById("family-code");
  const targetPhoneInput = document.getElementById("target-phone");
  const connectBtn = document.getElementById("connect-btn");
  const trackStatus = document.getElementById("track-status");
  const membersList = document.getElementById("members-list");

  const myNameInput = document.getElementById("my-name");
  const myPhoneInput = document.getElementById("my-phone");
  const consentCheck = document.getElementById("consent-check");
  const startBtn = document.getElementById("start-share-btn");
  const stopBtn = document.getElementById("stop-share-btn");
  const shareStatus = document.getElementById("share-status");

  const map = L.map("map").setView([30.0444, 31.2357], 11);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap",
    maxZoom: 19,
  }).addTo(map);

  const markers = {};
  const memberData = {};
  let hostPeer = null;
  let clientPeer = null;
  let watchId = null;
  let latestLocation = null;
  const activeConns = [];

  function cleanId(val) {
    return val.trim().toUpperCase().replace(/[^A-Z0-9]/g, "");
  }

  function makePeerId(code, phone) {
    return `adomax-fam-${cleanId(code)}-${cleanId(phone)}`;
  }

  function updateMemberCard(info) {
    memberData[info.phone] = info;
    if (markers[info.phone]) {
      markers[info.phone].setLatLng([info.lat, info.lng]);
    } else {
      markers[info.phone] = L.marker([info.lat, info.lng]).addTo(map);
    }
    markers[info.phone].bindPopup(`<b>${info.name}</b><br/>${info.phone}`).openPopup();
    map.setView([info.lat, info.lng], 15);

    membersList.innerHTML = "";
    Object.values(memberData).forEach((m) => {
      const item = document.createElement("div");
      item.className = "member-item";
      item.innerHTML = `
        <div>
          <strong>${m.name}</strong>
          <div class="member-meta">${m.phone}</div>
        </div>
        <span class="member-meta">متصل الآن</span>
      `;
      item.addEventListener("click", () => {
        map.setView([m.lat, m.lng], 15);
        markers[m.phone].openPopup();
      });
      membersList.appendChild(item);
    });
  }

  // --- Sibling (Sharer) Side ---
  startBtn.addEventListener("click", () => {
    const code = familyCodeInput.value.trim();
    const phone = myPhoneInput.value.trim();
    const name = myNameInput.value.trim() || phone;

    if (!code || !phone) {
      shareStatus.textContent = "يرجى إدخال كود العائلة ورقم الموبايل.";
      return;
    }
    if (!consentCheck.checked) {
      shareStatus.textContent = "يجب وضع علامة صح على الموافقة أولاً.";
      return;
    }
    if (!navigator.geolocation) {
      shareStatus.textContent = "المتصفح لا يدعم GPS.";
      return;
    }

    const peerId = makePeerId(code, phone);
    if (hostPeer) hostPeer.destroy();
    hostPeer = new Peer(peerId);

    hostPeer.on("open", () => {
      shareStatus.textContent = "تم تفعيل المشاركة! جاهز لاستقبال اتصال العائلة.";
    });

    hostPeer.on("error", () => {
      shareStatus.textContent = "تعذر الاتصال بخادم الإشارة، حاول مجدداً.";
    });

    hostPeer.on("connection", (conn) => {
      activeConns.push(conn);
      conn.on("open", () => {
        if (latestLocation) conn.send(latestLocation);
      });
    });

    if (watchId !== null) navigator.geolocation.clearWatch(watchId);
    watchId = navigator.geolocation.watchPosition(
      (pos) => {
        latestLocation = {
          name,
          phone,
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        };
        activeConns.forEach((c) => {
          if (c.open) c.send(latestLocation);
        });
        shareStatus.textContent = "موقعي يُشارك الآن بنجاح.";
      },
      () => {
        shareStatus.textContent = "تم رفض إذن الموقع (GPS) أو تعذر تحديده.";
      },
      { enableHighAccuracy: true, maximumAge: 10000, timeout: 15000 }
    );
  });

  stopBtn.addEventListener("click", () => {
    if (watchId !== null) {
      navigator.geolocation.clearWatch(watchId);
      watchId = null;
    }
    if (hostPeer) {
      hostPeer.destroy();
      hostPeer = null;
    }
    latestLocation = null;
    shareStatus.textContent = "تم إيقاف مشاركة موقعك.";
  });

  // --- Viewer Side ---
  connectBtn.addEventListener("click", () => {
    const code = familyCodeInput.value.trim();
    const phone = targetPhoneInput.value.trim();
    if (!code || !phone) {
      trackStatus.textContent = "اكتب كود العائلة ورقم الموبايل المطلوب أولاً.";
      return;
    }

    const targetId = makePeerId(code, phone);
    trackStatus.textContent = "جاري الاتصال بموبايل الفرد...";

    if (!clientPeer || clientPeer.destroyed) {
      clientPeer = new Peer();
      clientPeer.on("open", () => connectToTarget(targetId));
    } else {
      connectToTarget(targetId);
    }
  });

  function connectToTarget(targetId) {
    const conn = clientPeer.connect(targetId);
    conn.on("open", () => {
      trackStatus.textContent = "تم الاتصال! في انتظار إحداثيات الموقع...";
    });
    conn.on("data", (data) => {
      if (data && typeof data.lat === "number" && typeof data.lng === "number") {
        updateMemberCard(data);
        trackStatus.textContent = `تم تحديد موقع ${data.name} بنجاح.`;
      }
    });
    conn.on("error", () => {
      trackStatus.textContent = "تأكد أن الطرف الآخر فاتح التطبيق ومفعّل مشاركة الموقع بنفس الكود.";
    });
  }
});
