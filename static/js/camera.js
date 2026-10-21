// Auto-set the date picker to today's date at launch
window.addEventListener("DOMContentLoaded", () => {
  const dateInput = document.getElementById("record-date");
  if (dateInput) {
    const today = new Date().toISOString().split("T")[0];
    dateInput.value = today;
  }
});



const activeStreams = {};
const grids = {
  1: document.getElementById("grid1"),
  6: document.getElementById("grid6"),
  9: document.getElementById("grid9"),
};

let camerasData = [];

async function loadCameras() {
  const tbody = document.getElementById("cameraTableBody");
  tbody.innerHTML = "";

  try {
    const res = await fetch("/camera/allCamera");
    const data = await res.json();
    camerasData = data.cameras || [];

    const assignedIndexes = new Set();

    // --- Build rows ---
    for (const cam of camerasData) {
      const tr = document.createElement("tr");
      tr.className = "border-t dark:border-gray-700";

      // --- ID / Room / Status ---
      const idTd = document.createElement("td");
      idTd.className = "p-2";
      idTd.innerText = cam.id;

      const roomTd = document.createElement("td");
      roomTd.className = "p-2";
      roomTd.innerText = cam.room_id || "Unknown";

      const statusTd = document.createElement("td");
      statusTd.className = "p-2 flex items-center gap-2";
      const statusCircle = document.createElement("span");
      statusCircle.className = "w-3 h-3 rounded-full bg-red-500";
      statusTd.append(statusCircle, document.createTextNode("Stopped"));

      const accessTd = document.createElement("td");
      accessTd.className = "p-2";
      accessTd.innerText = cam.access_level;

      const motionTd = document.createElement("td");
      motionTd.className = "p-2";
      motionTd.innerText = cam.motion_record;

      // --- Actions ---
      const actionsTd = document.createElement("td");
      actionsTd.className = "p-2 flex items-center gap-2";

      // --- Frame index select ---
      const frameSelect = document.createElement("select");
      frameSelect.className =
          "px-2 py-1 rounded border border-gray-300 bg-white text-gray-700 " +
          "dark:border-gray-500 dark:bg-gray-700 dark:text-gray-300 " +
          "disabled:opacity-100 dark:disabled:text-gray-400";

      // keep reference to select in camera object
      cam.selectElement = frameSelect;

      const noneOption = document.createElement("option");
      noneOption.value = "";
      noneOption.innerText = "None";
      frameSelect.appendChild(noneOption);

      function updateFrameOptions() {
        const gridNumber = parseInt(document.getElementById("gridSelect")?.value || 1);
        const totalIndexes = gridNumber;

        // clear options except "None"
        frameSelect.innerHTML = "";
        frameSelect.appendChild(noneOption);

        for (let i = 0; i < totalIndexes; i++) {
          if (!assignedIndexes.has(i) || cam.assignedIndex === i) {
            const opt = document.createElement("option");
            opt.value = i;
            opt.innerText = `Index ${i}`;
            if (cam.assignedIndex === i) opt.selected = true;
            frameSelect.appendChild(opt);
          }
        }
      }

      updateFrameOptions();

      frameSelect.addEventListener("change", () => {
        const prevIndex = cam.assignedIndex;
        if (prevIndex != null) assignedIndexes.delete(prevIndex);

        cam.assignedIndex = frameSelect.value === "" ? null : parseInt(frameSelect.value);
        if (cam.assignedIndex != null) assignedIndexes.add(cam.assignedIndex);

        // Disable duplicates across all cameras
        document.querySelectorAll("select").forEach(select => {
          Array.from(select.options).forEach(opt => {
            const idx = parseInt(opt.value);
            if (!isNaN(idx)) {
              opt.disabled = assignedIndexes.has(idx) && idx !== cam.assignedIndex;
            }
          });
        });

        renderActiveStreams();
      });

      // --- Start/Stop button ---
      const startStopBtn = document.createElement("button");
      startStopBtn.className = "start-stop-btn p-2 rounded bg-gray-700 text-white flex items-center justify-center";
      startStopBtn.innerHTML = `
        <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" class="play-icon">
          <polygon points="5,3 19,12 5,21"></polygon>
        </svg>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" class="pause-icon hidden">
          <rect x="6" y="4" width="4" height="16"></rect>
          <rect x="14" y="4" width="4" height="16"></rect>
        </svg>
      `;

      let isPlaying = false;

startStopBtn.addEventListener("click", async () => {
  try {
    // ensure we reference the currently selected grid (same approach you used elsewhere)
    const gridNumber = parseInt(document.getElementById("gridSelect")?.value || 1);
    const grid = grids[gridNumber];
    if (!grid) return alert("Select a valid grid first");

    const frameIndex = cam.assignedIndex;
    if (frameIndex == null) return alert("Select a frame index first");

    const frame = grid.querySelector(`.camera-frame[data-index="${frameIndex}"]`);
    if (!frame) return;

    const img = frame.querySelector("img");
    const svg = frame.querySelector("svg");

    // --- Sync with backend status first (use your endpoints exactly) ---
    const statusRes = await fetch(`/camera/status/${cam.id}`);
    if (!statusRes.ok) return alert("Failed to get camera status");
    const statusData = await statusRes.json();
    isPlaying = Boolean(statusData.running);
    cam.isRunning = isPlaying;

    if (!isPlaying) {
      // start (using your original endpoint form)
      const res = await fetch(`/camera/start/${cam.id}`);
      if (!res.ok) return alert("Failed to start camera");

      // assume backend started it — update local state + UI
      isPlaying = true;
      cam.isRunning = true;

      startStopBtn.querySelector(".play-icon").classList.add("hidden");
      startStopBtn.querySelector(".pause-icon").classList.remove("hidden");

      statusCircle.classList.remove("bg-red-500");
      statusCircle.classList.add("bg-green-500");
      statusTd.lastChild.textContent = "Running";

      activeStreams[cam.id] = { gridId: grid.id, frameIndex };

      img.src = `/camera/stream/${cam.id}`;
      img.classList.remove("hidden");
      svg.classList.add("hidden");
    } else {
      // stop (using your original endpoint form)
      const res = await fetch(`/camera/stop/${cam.id}`);
      if (!res.ok) return alert("Failed to stop camera");

      // assume backend stopped it — update local state + UI
      isPlaying = false;
      cam.isRunning = false;

      startStopBtn.querySelector(".pause-icon").classList.add("hidden");
      startStopBtn.querySelector(".play-icon").classList.remove("hidden");

      statusCircle.classList.remove("bg-green-500");
      statusCircle.classList.add("bg-red-500");
      statusTd.lastChild.textContent = "Stopped";

      img.src = "";
      img.classList.add("hidden");
      svg.classList.remove("hidden");

      delete activeStreams[cam.id];
    }
  } catch (err) {
    console.error("Failed to toggle camera:", err.message || err);
    alert("Error toggling camera (see console)");
  }
});




      
      // --- Initial backend status sync ---
      const statusRes = await fetch(`/camera/status/${cam.id}`);
      const statusData = await statusRes.json();
      cam.isRunning = statusData.running;
      isPlaying = cam.isRunning;

      if (cam.isRunning && cam.assignedIndex != null) assignedIndexes.add(cam.assignedIndex);

      // update button & status
      function updateButtonStatus() {
        if (isPlaying) {
          startStopBtn.querySelector(".play-icon").classList.add("hidden");
          startStopBtn.querySelector(".pause-icon").classList.remove("hidden");
          statusCircle.classList.remove("bg-red-500");
          statusCircle.classList.add("bg-green-500");
          statusTd.lastChild.textContent = "Running";
        } else {
          startStopBtn.querySelector(".play-icon").classList.remove("hidden");
          startStopBtn.querySelector(".pause-icon").classList.add("hidden");
          statusCircle.classList.remove("bg-green-500");
          statusCircle.classList.add("bg-red-500");
          statusTd.lastChild.textContent = "Stopped";
        }
      }

      updateButtonStatus();

      actionsTd.append(startStopBtn, frameSelect);
      tr.append(idTd, roomTd, statusTd, accessTd, motionTd, actionsTd);
      tbody.appendChild(tr);
    }

    // --- Grid change handler ---
    const gridSelectEl = document.getElementById("gridSelect");
    gridSelectEl.addEventListener("change", () => {
      camerasData.forEach(cam => cam.selectElement && updateFrameOptionsForCam(cam));
      renderActiveStreams();
    });

    function updateFrameOptionsForCam(cam) {
      const prevIndex = cam.assignedIndex;
      const assignedIndexesLocal = new Set(camerasData.map(c => c.assignedIndex).filter(i => i != null));
      const gridNumber = parseInt(document.getElementById("gridSelect")?.value || 1);
      const totalIndexes = gridNumber;
      const select = cam.selectElement;
      if (!select) return;

      select.innerHTML = "";
      const noneOption = document.createElement("option");
      noneOption.value = "";
      noneOption.innerText = "None";
      select.appendChild(noneOption);

      for (let i = 0; i < totalIndexes; i++) {
        if (!assignedIndexesLocal.has(i) || cam.assignedIndex === i) {
          const opt = document.createElement("option");
          opt.value = i;
          opt.innerText = `Index ${i}`;
          if (cam.assignedIndex === i) opt.selected = true;
          select.appendChild(opt);
        }
      }
    }

    // --- Render active streams automatically ---
    function renderActiveStreams() {
      const gridNumber = parseInt(document.getElementById("gridSelect")?.value || 1);
      const grid = grids[gridNumber];

      Object.values(grids).forEach(g => {
        g.querySelectorAll(".camera-frame").forEach(frame => {
            const img = frame.querySelector("img");
            img.classList.add("hidden");
            img.src = ""; // <-- release memory / stop network requests
            frame.querySelector("svg").classList.remove("hidden");
        });
    });



      camerasData.forEach(cam => {
        if (!cam.isRunning || cam.assignedIndex == null) return;
        if (!grid) return;

        const frame = grid.querySelector(`.camera-frame[data-index="${cam.assignedIndex}"]`);
        if (!frame) return;

        const img = frame.querySelector("img");
        const svg = frame.querySelector("svg");
        img.src = `/camera/stream/${cam.id}`;
        img.classList.remove("hidden");
        svg.classList.add("hidden");
      });
    }

    // small delay to let all statuses fetch
    setTimeout(renderActiveStreams, 200);

    if (!camerasData.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-gray-500">No cameras found</td></tr>`;
    }
  } catch (err) {
    console.error("Failed to load cameras:", err);
    tbody.innerHTML = `<tr><td colspan="6" class="text-center text-red-500">Failed to load cameras</td></tr>`;
  }
}


async function loadPlaybackCameras() {
  const tbody = document.getElementById("cameraTableBody");
  tbody.innerHTML = "";

  try {
    // Fetch playback cameras
    const res = await fetch("/camera/allCamera");
    const data = await res.json();
    camerasData = data.cameras || [];

    const assignedIndexes = new Set();

    // --- Build rows ---
    for (const cam of camerasData) {
      const tr = document.createElement("tr");
      tr.className = "border-t dark:border-gray-700";

      // --- ID / Room / Status ---
      const idTd = document.createElement("td");
      idTd.className = "p-2";
      idTd.innerText = cam.id;

      const roomTd = document.createElement("td");
      roomTd.className = "p-2";
      roomTd.innerText = cam.room_id || "Unknown";

      const statusTd = document.createElement("td");
      statusTd.className = "p-2 flex items-center gap-2";
      const statusCircle = document.createElement("span");
      statusCircle.className = "w-3 h-3 rounded-full bg-gray-500";
      statusTd.append(statusCircle, document.createTextNode("Stopped"));

      const accessTd = document.createElement("td");
      accessTd.className = "p-2";
      accessTd.innerText = cam.access_level;

      const motionTd = document.createElement("td");
      motionTd.className = "p-2";
      motionTd.innerText = cam.motion_record;

      // --- Actions ---
      const actionsTd = document.createElement("td");
      actionsTd.className = "p-2 flex items-center gap-2";

      // --- Frame index select ---
      const frameSelect = document.createElement("select");
      frameSelect.className =
          "px-2 py-1 rounded border border-gray-300 bg-white text-gray-700 " +
          "dark:border-gray-500 dark:bg-gray-700 dark:text-gray-300 " +
          "disabled:opacity-100 dark:disabled:text-gray-400";
      cam.selectElement = frameSelect;

      const noneOption = document.createElement("option");
      noneOption.value = "";
      noneOption.innerText = "None";
      frameSelect.appendChild(noneOption);

      function updateFrameOptions() {
        const gridNumber = parseInt(document.getElementById("gridSelect")?.value || 1);
        const totalIndexes = gridNumber;

        frameSelect.innerHTML = "";
        frameSelect.appendChild(noneOption);

        for (let i = 0; i < totalIndexes; i++) {
          if (!assignedIndexes.has(i) || cam.assignedIndex === i) {
            const opt = document.createElement("option");
            opt.value = i;
            opt.innerText = `Index ${i}`;
            if (cam.assignedIndex === i) opt.selected = true;
            frameSelect.appendChild(opt);
          }
        }
      }

      updateFrameOptions();

      frameSelect.addEventListener("change", () => {
        const prevIndex = cam.assignedIndex;
        if (prevIndex != null) assignedIndexes.delete(prevIndex);

        cam.assignedIndex = frameSelect.value === "" ? null : parseInt(frameSelect.value);
        if (cam.assignedIndex != null) assignedIndexes.add(cam.assignedIndex);

        document.querySelectorAll("select").forEach(select => {
          Array.from(select.options).forEach(opt => {
            const idx = parseInt(opt.value);
            if (!isNaN(idx)) {
              opt.disabled = assignedIndexes.has(idx) && idx !== cam.assignedIndex;
            }
          });
        });

        renderPlaybackStreams();
      });

      // --- Start/Stop button ---
      const startStopBtn = document.createElement("button");
      startStopBtn.className = "start-stop-btn p-2 rounded bg-gray-700 text-white flex items-center justify-center";
      startStopBtn.innerHTML = `
        <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" class="play-icon">
          <polygon points="5,3 19,12 5,21"></polygon>
        </svg>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" class="pause-icon hidden">
          <rect x="6" y="4" width="4" height="16"></rect>
          <rect x="14" y="4" width="4" height="16"></rect>
        </svg>
      `;

      let isPlaying = false;

      startStopBtn.addEventListener("click", async () => {
        try {
          const frameIndex = cam.assignedIndex;
          if (frameIndex == null) return alert("Select a frame index first");

          const gridNumber = parseInt(document.getElementById("gridSelect")?.value || 1);
          const grid = grids[gridNumber];
          if (!grid) return alert("Select a valid grid first");

          const frame = grid.querySelector(`.camera-frame[data-index="${frameIndex}"]`);
          if (!frame) return;
          const img = frame.querySelector("img");
          const svg = frame.querySelector("svg");

          const statusRes = await fetch(`/camera/playback/status/${cam.id}`);
          if (!statusRes.ok) return alert("Failed to get playback status");
          const statusData = await statusRes.json();
          isPlaying = Boolean(statusData.running);
          cam.isPlaying = isPlaying;

          const dateInput = document.getElementById("record-date");
          const selectedDate = dateInput?.value || new Date().toISOString().split("T")[0];

          if (!isPlaying) {
            // Start playback
            const res = await fetch(`/camera/playback/start/${cam.id}?date=${selectedDate}`);
            if (!res.ok) return alert("Failed to start playback");

            isPlaying = true;
            cam.isPlaying = true;

            startStopBtn.querySelector(".play-icon").classList.add("hidden");
            startStopBtn.querySelector(".pause-icon").classList.remove("hidden");

            statusCircle.classList.remove("bg-gray-500");
            statusCircle.classList.add("bg-green-500");
            statusTd.lastChild.textContent = "Playing";

            renderPlaybackStreams();
          } else {
            // Stop playback
            const res = await fetch(`/camera/playback/stop/${cam.id}`);
            if (!res.ok) return alert("Failed to stop playback");

            isPlaying = false;
            cam.isPlaying = false;

            startStopBtn.querySelector(".pause-icon").classList.add("hidden");
            startStopBtn.querySelector(".play-icon").classList.remove("hidden");

            statusCircle.classList.remove("bg-green-500");
            statusCircle.classList.add("bg-gray-500");
            statusTd.lastChild.textContent = "Stopped";

            renderPlaybackStreams();
          }
        } catch (err) {
          console.error("Failed to toggle playback:", err.message || err);
          alert("Error toggling playback (see console)");
        }
      });

      // --- Initial backend status sync ---
      const statusRes = await fetch(`/camera/playback/status/${cam.id}`);
      const statusData = await statusRes.json();
      cam.isPlaying = statusData.running;
      isPlaying = cam.isPlaying;
      if (cam.isPlaying && cam.assignedIndex != null) assignedIndexes.add(cam.assignedIndex);

      function updateButtonStatus() {
        if (isPlaying) {
          startStopBtn.querySelector(".play-icon").classList.add("hidden");
          startStopBtn.querySelector(".pause-icon").classList.remove("hidden");
          statusCircle.classList.remove("bg-gray-500");
          statusCircle.classList.add("bg-green-500");
          statusTd.lastChild.textContent = "Playing";
        } else {
          startStopBtn.querySelector(".play-icon").classList.remove("hidden");
          startStopBtn.querySelector(".pause-icon").classList.add("hidden");
          statusCircle.classList.remove("bg-green-500");
          statusCircle.classList.add("bg-gray-500");
          statusTd.lastChild.textContent = "Stopped";
        }
      }

      updateButtonStatus();
      actionsTd.append(startStopBtn, frameSelect);
      tr.append(idTd, roomTd, statusTd, accessTd, motionTd, actionsTd);
      tbody.appendChild(tr);
    }

    const gridSelectEl = document.getElementById("gridSelect");
    gridSelectEl.addEventListener("change", () => {
      camerasData.forEach(cam => cam.selectElement && updateFrameOptionsForCam(cam));
      renderPlaybackStreams();
    });

    function updateFrameOptionsForCam(cam) {
      const prevIndex = cam.assignedIndex;
      const assignedIndexesLocal = new Set(camerasData.map(c => c.assignedIndex).filter(i => i != null));
      const gridNumber = parseInt(document.getElementById("gridSelect")?.value || 1);
      const totalIndexes = gridNumber;
      const select = cam.selectElement;
      if (!select) return;

      select.innerHTML = "";
      const noneOption = document.createElement("option");
      noneOption.value = "";
      noneOption.innerText = "None";
      select.appendChild(noneOption);

      for (let i = 0; i < totalIndexes; i++) {
        if (!assignedIndexesLocal.has(i) || cam.assignedIndex === i) {
          const opt = document.createElement("option");
          opt.value = i;
          opt.innerText = `Index ${i}`;
          if (cam.assignedIndex === i) opt.selected = true;
          select.appendChild(opt);
        }
      }
    }

    function renderPlaybackStreams() {
      const gridNumber = parseInt(document.getElementById("gridSelect")?.value || 1);
      const grid = grids[gridNumber];
      if (!grid) return;

      Object.values(grids).forEach(g => {
        g.querySelectorAll(".camera-frame").forEach(frame => {
          const img = frame.querySelector("img");
          img.classList.add("hidden");
          img.src = "";
          frame.querySelector("svg").classList.remove("hidden");
        });
      });

      camerasData.forEach(cam => {
        if (!cam.isPlaying || cam.assignedIndex == null) return;
        const frame = grid.querySelector(`.camera-frame[data-index="${cam.assignedIndex}"]`);
        if (!frame) return;
        const img = frame.querySelector("img");
        const svg = frame.querySelector("svg");

        const dateInput = document.getElementById("record-date");
        const selectedDate = dateInput?.value || new Date().toISOString().split("T")[0];

        // Updated: use streaming endpoint
        img.src = `/camera/playback/stream/${cam.id}?date=${selectedDate}`;
        img.classList.remove("hidden");
        svg.classList.add("hidden");
      });
    }

    setTimeout(renderPlaybackStreams, 200);

    if (!camerasData.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-gray-500">No playback cameras found</td></tr>`;
    }
  } catch (err) {
    console.error("Failed to load playback cameras:", err);
    tbody.innerHTML = `<tr><td colspan="6" class="text-center text-red-500">Failed to load playback cameras</td></tr>`;
  }
}




const toggle = document.getElementById('streamToggle');
const knob = document.getElementById('toggleKnob');

toggle.addEventListener('change', () => {
  if (toggle.checked) {
    // Live is active
    knob.style.transform = 'translateX(28px)'; // move knob to right
    console.log('Active mode: Live');

    // Call the live camera loader
    loadCameras();
  } else {
    // Playback is active
    knob.style.transform = 'translateX(0px)'; // move knob to left
    console.log('Active mode: Playback');

    // Call the playback camera loader
    loadPlaybackCameras();
  }
});

// Initial load depending on the toggle state
if (toggle.checked) {
  loadCameras();
} else {
  loadPlaybackCameras();
}









const speedButtons = document.querySelectorAll('.speed-btn');


// Function to update speed buttons
function updateSpeedButtons() {
  const disabled = toggle.checked; // true = Live
  speedButtons.forEach(btn => {
    btn.disabled = disabled;

    if (disabled) {
      // Disable all buttons
      btn.classList.add('bg-gray-300', 'dark:bg-gray-600', 'text-gray-400', 'cursor-not-allowed');
      btn.classList.remove('bg-blue-600', 'text-white', 'active-speed');

      // Ensure 1x button is always active in Live mode
      if (btn.dataset.speed === "1") {
        btn.classList.add('bg-blue-600', 'text-white', 'active-speed');
        btn.classList.remove('bg-gray-300', 'dark:bg-gray-600', 'text-gray-400', 'cursor-not-allowed');
      }
    } else {
      // Enable all buttons
      btn.classList.remove('bg-gray-300', 'dark:bg-gray-600', 'text-gray-400', 'cursor-not-allowed');
      btn.classList.add('bg-gray-200', 'dark:bg-gray-700', 'text-gray-800', 'dark:text-gray-200');

      // Keep currently active button highlighted
      if (btn.classList.contains('active-speed')) {
        btn.classList.add('bg-blue-600', 'text-white');
        btn.classList.remove('bg-gray-200', 'dark:bg-gray-700', 'text-gray-800', 'dark:text-gray-200');
      }
    }
  });
}

// Initial update
updateSpeedButtons();

// Handle speed button clicks
speedButtons.forEach(btn => {
  btn.addEventListener('click', () => {
    if (toggle.checked) return; // Ignore clicks if Live is active

    // Remove active from all
    speedButtons.forEach(b => b.classList.remove('bg-blue-600', 'text-white', 'active-speed'));

    // Activate clicked
    btn.classList.add('bg-blue-600', 'text-white', 'active-speed');
    btn.classList.remove('bg-gray-200', 'dark:bg-gray-700', 'text-gray-800', 'dark:text-gray-200');

    console.log('Selected speed:', btn.dataset.speed);
  });
});

// Update buttons when toggle changes
toggle.addEventListener('change', () => {
  console.log('Active mode:', toggle.checked ? 'Live' : 'Playback');
  updateSpeedButtons();
});




const timeline = document.getElementById('timelineBar');
const labelsContainer = document.getElementById('timelineLabels');
const cursor = document.getElementById('timelineCursor');

let isDragging = false;
let currentHour = 0;

// Create 24 segments and labels
for (let i = 0; i < 24; i++) {
  const segment = document.createElement('div');
  segment.className = 'flex-1 border-r border-gray-300 dark:border-gray-600';
  timeline.appendChild(segment);

  const label = document.createElement('span');
  label.className = 'flex-1 text-center';
  label.textContent = i;
  labelsContainer.appendChild(label);
}
timeline.lastElementChild.classList.remove('border-r');

// Convert x position to hour
// Convert x position to fractional hour (0.0 - 24.0)
function getHourFromPosition(x) {
  const rect = timeline.getBoundingClientRect();
  let relativeX = x - rect.left;
  if (relativeX < 0) relativeX = 0;
  if (relativeX > rect.width) relativeX = rect.width;
  return (relativeX / rect.width) * 24; // fractional hour
}

// Convert x position to fractional hour (0–24)
function getHourFromPosition(x) {
  const rect = timeline.getBoundingClientRect();
  let relativeX = x - rect.left;
  if (relativeX < 0) relativeX = 0;
  if (relativeX > rect.width) relativeX = rect.width;
  return (relativeX / rect.width) * 24;
}

// Update cursor visually
function updateCursor(hour) {
  const timelineWidth = timeline.clientWidth;
  const position = (hour / 24) * timelineWidth;
  cursor.style.left = `${position}px`;
}

// Start dragging
cursor.addEventListener("mousedown", (e) => {
  if (toggle.checked) return; // Disable dragging in Live mode
  isDragging = true;
  document.body.style.userSelect = "none"; // prevent text selection
  e.preventDefault();
});

// Move cursor dynamically
document.addEventListener("mousemove", (e) => {
  if (!isDragging) return;
  currentHour = getHourFromPosition(e.clientX);
  updateCursor(currentHour);
  console.log("Dragging hour:", currentHour.toFixed(2));
});

// Stop dragging
document.addEventListener("mouseup", () => {
  if (!isDragging) return;
  isDragging = false;
  document.body.style.userSelect = ""; // restore selection
  console.log("Selected hour:", currentHour.toFixed(2));
});

// Freeze cursor in Live mode
toggle.addEventListener("change", () => {
  if (toggle.checked) {
    currentHour = new Date().getHours();
    updateCursor(currentHour);
  }
});



// Jump cursor to clicked position
timeline.addEventListener("click", async (e) => {
  if (toggle.checked) return; // Disable in Live mode

  const clickedHour = getHourFromPosition(e.clientX);
  currentHour = clickedHour;
  updateCursor(currentHour);
  updateTimeLabel(currentHour);
  console.log("Jumped to hour:", currentHour.toFixed(2));

  // --- Convert hour to HH:MM:SS ---
  const hh = Math.floor(currentHour);
  const mm = Math.floor((currentHour % 1) * 60);
  const ss = Math.floor((((currentHour % 1) * 60) % 1) * 60);
  const timeStr = `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;

  // --- Call backend to jump all streams ---
  try {
    const res = await fetch("/camera/playback/jump", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ time: timeStr })
    });

    if (!res.ok) {
      console.error("Failed to jump all playback streams");
    } else {
      console.log(`All playback streams jumped to ${timeStr}`);
    }
  } catch (err) {
    console.error("Error jumping playback:", err);
  }
});

document.addEventListener("DOMContentLoaded", () => {
  const dateInput = document.getElementById("record-date");

  // Date picker: only runs when in Playback mode
  dateInput.addEventListener("change", async (event) => {
    // Only trigger if toggle is in Playback mode
    if (toggle.checked) return; // checked = Live, unchecked = Playback

    const selectedDate = event.target.value;
    if (!selectedDate) return;

    try {
      const response = await fetch("/camera/playback/set_date", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ date: selectedDate })
      });

      const result = await response.json();

      if (response.ok) {
        console.log("Playback date updated:", result);
      } else {
        console.error("Error updating date:", result.error);
      }
    } catch (err) {
      console.error("Network or server error:", err);
    }
  });
});





// Create time label
const timeLabel = document.createElement("div");
timeLabel.className =
  "absolute bottom-[-6px] left-0 text-xs font-medium text-blue-600 dark:text-blue-400";
timeline.parentElement.appendChild(timeLabel);

// Convert fractional hour to HH:MM:SS
function hourToTimeString(hourFraction) {
  const totalSeconds = Math.floor(hourFraction * 3600);
  const hh = Math.floor(totalSeconds / 3600);
  const mm = Math.floor((totalSeconds % 3600) / 60);
  const ss = totalSeconds % 60;
  return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
}

// Update label position & text
function updateTimeLabel(hourFraction) {
  const timelineWidth = timeline.clientWidth;
  const position = (hourFraction / 24) * timelineWidth;
  timeLabel.style.left = `${position - 20}px`; // small offset so label centers near cursor
  timeLabel.textContent = hourToTimeString(hourFraction);
}

// Hook into drag and click updates
document.addEventListener("mousemove", (e) => {
  if (!isDragging) return;
  currentHour = getHourFromPosition(e.clientX);
  updateCursor(currentHour);
  updateTimeLabel(currentHour);
});

timeline.addEventListener("click", (e) => {
  if (toggle.checked) return;
  const clickedHour = getHourFromPosition(e.clientX);
  currentHour = clickedHour;
  updateCursor(currentHour);
  updateTimeLabel(currentHour);
});

// Also show label when switching to Live mode
toggle.addEventListener("change", () => {
  if (toggle.checked) {
    currentHour = new Date().getHours();
    updateCursor(currentHour);
    updateTimeLabel(currentHour);
  }
});








// --- Poll backend for current playback time ---
async function pollPlaybackTime() {
  if (toggle.checked) return; // live mode = ignore

  if (!isDragging) { // higher priority to mouse dragging
    try {
      const res = await fetch("/camera/playback/current_time");
      if (!res.ok) throw new Error("Failed to fetch playback time");

      const data = await res.json();
      const cursorTime = new Date(data.current_time);
      const hourFraction = cursorTime.getHours() + cursorTime.getMinutes() / 60 + cursorTime.getSeconds() / 3600;

      currentHour = hourFraction;
      updateCursor(currentHour);
      updateTimeLabel(currentHour);
    } catch (err) {
      console.error("Error fetching playback time:", err);
    }
  }

  setTimeout(pollPlaybackTime, 500); // poll every 500ms
}

// Start polling
pollPlaybackTime();









const playPauseBtn = document.getElementById("playPauseBtn");
const playIcon = document.getElementById("playIcon");
const pauseIcon = document.getElementById("pauseIcon");
const backBtn = document.getElementById("backBtn");
const forwardBtn = document.getElementById("forwardBtn");

let isPlaying = false;

// Function to lock/unlock playback controls
function updatePlaybackLock() {
  const locked = toggle.checked; // Live mode = locked
  [playPauseBtn, backBtn, forwardBtn].forEach(btn => {
    btn.disabled = locked;
    if (locked) {
      btn.classList.add("bg-gray-300", "dark:bg-gray-600", "text-gray-400", "cursor-not-allowed");
      btn.classList.remove("bg-blue-600", "text-white");
    } else {
      btn.classList.remove("bg-gray-300", "dark:bg-gray-600", "text-gray-400", "cursor-not-allowed");
      btn.classList.add("bg-blue-600", "text-white");
    }
  });

  // If locked, pause playback automatically
  if (locked && isPlaying) {
    isPlaying = false;
    pauseIcon.classList.add("hidden");
    playIcon.classList.remove("hidden");
    console.log("⏸️ Playback locked due to Live mode");
  }
}

// Initial check
updatePlaybackLock();



// Skip backward 30 seconds
backBtn.addEventListener("click", () => {
  if (toggle.checked) return; // locked in Live
  const deltaHours = 30 / 3600; // 30 seconds
  currentHour = Math.max(0, currentHour - deltaHours);
  updateCursor(currentHour);
  updateTimeLabel(currentHour);
  console.log("⏪  Back 30s →", currentHour.toFixed(4));
});

// Skip forward 30 seconds
forwardBtn.addEventListener("click", () => {
  if (toggle.checked) return; // locked in Live
  const deltaHours = 30 / 3600;
  currentHour = Math.min(24, currentHour + deltaHours);
  updateCursor(currentHour);
  updateTimeLabel(currentHour);
  console.log("⏩  Forward 30s →", currentHour.toFixed(4));
});

// Update lock state when toggle changes
toggle.addEventListener("change", () => {
  updatePlaybackLock();
});











// Remove the first play/pause handler entirely

// Only this one remains
playPauseBtn.addEventListener("click", async () => {
  if (toggle.checked) return; // locked in Live mode
  isPlaying = !isPlaying;

  try {
    if (isPlaying) {
      const res = await fetch("/camera/playback/resume_all");
      if (!res.ok) throw new Error("Failed to resume playback");

      playIcon.classList.add("hidden");
      pauseIcon.classList.remove("hidden");
      console.log("▶️ Playback started for all cameras");
    } else {
      const res = await fetch("/camera/playback/pause_all");
      if (!res.ok) throw new Error("Failed to pause playback");

      pauseIcon.classList.add("hidden");
      playIcon.classList.remove("hidden");
      console.log("⏸️ Playback paused for all cameras");
    }
  } catch (err) {
    console.error("Error toggling playback:", err.message);
    isPlaying = !isPlaying; // revert state if backend fails
  }
});

speedButtons.forEach(btn => {
  btn.addEventListener("click", async () => {
    if (toggle.checked) return; // Ignore clicks if Live is active

    // Remove active from all
    speedButtons.forEach(b => b.classList.remove('bg-blue-600', 'text-white', 'active-speed'));

    // Activate clicked
    btn.classList.add('bg-blue-600', 'text-white', 'active-speed');
    btn.classList.remove('bg-gray-200', 'dark:bg-gray-700', 'text-gray-800', 'dark:text-gray-200');

    const selectedSpeed = parseFloat(btn.dataset.speed);

    try {
      const res = await fetch(`/camera/playback/speed_all?speed=${selectedSpeed}`);
      if (!res.ok) throw new Error("Failed to set playback speed");

      console.log(`⚡ Playback speed set to ${selectedSpeed}x for all cameras`);
    } catch (err) {
      console.error(err.message);
    }
  });
});














const gridSelect = document.getElementById("gridSelect");


let selectedFrame = 0;

function showGrid(size) {
  Object.values(grids).forEach(g => g.classList.add("hidden"));
  grids[size].classList.remove("hidden");

  // Reset selected frame
  selectedFrame = 0;
  updateSelection(grids[size]);
}

function updateSelection(grid) {
  const frames = grid.querySelectorAll(".camera-frame");
  frames.forEach((f, i) => {
    if (i === selectedFrame) {
      f.classList.add("border-4", "border-blue-600");
    } else {
      f.classList.remove("border-4", "border-blue-600");
      f.classList.add("border-2", "border-gray-400", "dark:border-gray-500");
    }

    f.onclick = () => {
      selectedFrame = i;
      updateSelection(grid);
    };
  });
}

// Initial grid
showGrid(parseInt(gridSelect.value));

// Update on dropdown change
gridSelect.addEventListener("change", () => showGrid(parseInt(gridSelect.value)));
















let selectedCam = null; // globally at the top of your JS file
// References
const humanLine = document.getElementById("humanLine");
const animalLine = document.getElementById("animalLine");
const carLine = document.getElementById("carLine");

const humanStatus = document.getElementById("humanStatus");
const animalStatus = document.getElementById("animalStatus");
const carStatus = document.getElementById("carStatus");

// Update detection panel
function updateDetectionPanel(detections) {
  // Human
  humanStatus.innerText = detections.human ? "True" : "False";
  humanLine.classList.toggle("bg-green-600", detections.human);
  humanLine.classList.toggle("text-white", detections.human);
  humanLine.classList.toggle("bg-gray-200", !detections.human);
  humanLine.classList.toggle("dark:bg-gray-700", !detections.human);

  // Animal
  animalStatus.innerText = detections.animal ? "True" : "False";
  animalLine.classList.toggle("bg-blue-600", detections.animal);
  animalLine.classList.toggle("text-white", detections.animal);
  animalLine.classList.toggle("bg-gray-200", !detections.animal);
  animalLine.classList.toggle("dark:bg-gray-700", !detections.animal);

  // Car
  carStatus.innerText = detections.car ? "True" : "False";
  carLine.classList.toggle("bg-yellow-500", detections.car);
  carLine.classList.toggle("text-white", detections.car);
  carLine.classList.toggle("bg-gray-200", !detections.car);
  carLine.classList.toggle("dark:bg-gray-700", !detections.car);
}

// Example: random updates for testing
setInterval(() => {
  if (!selectedCam) return;
  updateDetectionPanel({
    human: Math.random() > 0.5,
    animal: Math.random() > 0.5,
    car: Math.random() > 0.5
  });
}, 1000);









