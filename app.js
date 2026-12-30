const tg = window.Telegram?.WebApp;
if (tg) { tg.ready(); tg.expand(); }

const initData = tg?.initData || "";
const $ = (id) => document.getElementById(id);
let state = {coins:0, energy:1000, max_energy:1000, total_taps:0};
let pending = 0, sending = false, lastEnergyTick = Date.now();

function showMessage(text) {
  $("message").textContent = text;
  $("message").classList.add("show");
  setTimeout(() => $("message").classList.remove("show"), 1800);
}
function render() {
  $("coins").textContent = Number(state.coins).toLocaleString("en-US");
  $("energyText").textContent = `${Math.floor(state.energy)} / ${state.max_energy}`;
  $("energyBar").style.width = `${Math.max(0, state.energy / state.max_energy * 100)}%`;
  $("taps").textContent = Number(state.total_taps).toLocaleString("en-US");
}
async function api(path, payload={}) {
  const response = await fetch(path, {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({...payload, initData})
  });
  const data = await response.json().catch(()=>({}));
  if (!response.ok) throw new Error(data.detail || "Server xatosi");
  return data;
}
async function loadState() {
  if (!initData) {
    showMessage("O‘yinni Telegram ichidan oching");
    $("coin").disabled = true;
    $("daily").disabled = true;
    return;
  }
  try { state = await api("/api/state"); render(); }
  catch(e) { showMessage(e.message); }
}
$("coin").addEventListener("pointerdown", (event) => {
  event.preventDefault();
  if (state.energy <= 0) return showMessage("Energy tugadi!");
  const amount = Math.min(1, Math.floor(state.energy));
  pending += amount;
  state.energy -= amount;
  state.coins += amount;
  state.total_taps += amount;
  render();
  if (navigator.vibrate) navigator.vibrate(12);
  sendTaps();
});
async function sendTaps() {
  if (sending || pending <= 0) return;
  sending = true;
  while (pending > 0) {
    const batch = Math.min(50, pending);
    pending -= batch;
    try {
      const result = await api("/api/tap", {count:batch});
      state.coins = result.coins;
      state.energy = result.energy;
      state.total_taps = result.total_taps;
      render();
    } catch(e) {
      showMessage(e.message);
      await loadState();
      pending = 0;
    }
  }
  sending = false;
}
$("daily").addEventListener("click", async () => {
  $("daily").disabled = true;
  try {
    const result = await api("/api/daily");
    state.coins = result.coins;
    render();
    showMessage(`🎉 +${result.bonus} UZC olindi!`);
  } catch(e) { showMessage(e.message.includes("already") ? "Bugungi bonus olingan" : e.message); }
  finally { $("daily").disabled = false; }
});
setInterval(() => {
  if (state.energy < state.max_energy) {
    state.energy = Math.min(state.max_energy, state.energy + 0.2);
    render();
  }
}, 1000);
loadState();
