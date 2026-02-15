<template>
  <div class="container">
    <div class="card">
      <div class="header">
        <div class="title-marquee" ref="marqueeContainerRef">
          <div class="title marquee" ref="marqueeRef" @mouseenter="triggerRewind">
            <span class="glass-title ripple-text">Regart|未及</span>
          </div>
          <div class="marquee-indicator" ref="indicatorRef">
            <span class="indicator-dot"></span>
            <span class="indicator-line"></span>
          </div>
        </div>
      </div>

      <div class="grid">
        <section class="panel">
          <h3 class="glass-title">高光时刻</h3>
          <p class="hint">可用于本地预览，分享将上传当前预览选中的视频。</p>
          <div class="preview-layout">
            <aside class="preview-card">
              <div class="preview-header">预览</div>
              <div class="preview-row">
                <div class="preview-media">
                  <div v-if="previewUrl" class="preview preview-fixed">
                    <video :src="previewUrl" controls :style="{ filter: currentFilter }"></video>
                  </div>
                  <div v-else class="preview-placeholder">选择视频后显示预览</div>
                </div>
                <div class="filter-group">
                  <label>滤镜风格</label>
                  <select v-model="selectedFilter">
                    <option value="none">原片</option>
                    <option value="kodak-red">柯达红色</option>
                    <option value="mono-film">黑白电影</option>
                    <option value="warm-vintage">暖色复古</option>
                    <option value="cool-blue">冷调蓝</option>
                  </select>
                  <div class="tool-row">
                    <button class="ghost" disabled>手动剪辑</button>
                    <button class="ghost" disabled>AI剪辑</button>
                  </div>
                </div>
              </div>
            </aside>

            <div class="panel-content">
              <div class="small-hint">
                当前本地文件夹：{{ localFolderPath || "未选择" }}
              </div>
              <input
                ref="fileInput"
                type="file"
                accept="video/mp4"
                multiple
                webkitdirectory
                @change="handleFilePick"
                class="hidden-input"
              />
              <div class="actions">
                <button @click="openPicker">打开视频文件夹</button>
                <button :disabled="!pickedFiles.length" @click="clearPicked">清空选择</button>
              </div>

              <div class="divider">自动监听</div>
              <div class="share-settings">
                <div class="share-row">
                  <label>HTTP 视频流地址</label>
                  <input v-model="streamUrl" placeholder="例如：http://ip/stream" />
                </div>
                <div class="actions">
                  <button class="ghost" :disabled="streamRunning" @click="startStream">开始监听</button>
                  <button class="ghost" :disabled="!streamRunning" @click="stopStream">停止监听</button>
                </div>
                <div v-if="streamStatus" class="status">
                  <div><strong>监听状态：</strong>{{ streamStatus.status }}</div>
                  <div v-if="streamStatus.output"><strong>输出：</strong>{{ streamStatus.output }}</div>
                </div>
              </div>

              <div v-if="displayFiles.length" class="list">
                <strong>已选择视频（本地预览）：</strong>
                <div
                  v-for="item in displayFiles"
                  :key="item.name"
                  class="list-item"
                  :class="{ selected: item.name === selectedVideo }"
                  @click="previewFile(item)"
                >
                  {{ item.name }}
                </div>
              </div>

              <div class="divider">一键分享（上传抖音）</div>
              <div class="share-settings">
                <div class="share-row">
                  <label>发布方式</label>
                  <select v-model="scheduleMode">
                    <option value="realtime">实时发布</option>
                    <option value="scheduled">定时发布</option>
                  </select>
                </div>
                <div v-if="scheduleMode === 'scheduled'" class="share-row">
                  <label>定时日期</label>
                  <input v-model="scheduleDatetime" type="datetime-local" />
                </div>
              </div>
              <div v-if="status" class="status">
                <div><strong>任务状态：</strong>{{ status.status }}</div>
                <div><strong>消息：</strong>{{ status.message }}</div>
                <div v-if="status.jobId"><strong>任务 ID：</strong>{{ status.jobId }}</div>
              </div>
            </div>
          </div>
        </section>
      </div>
      <div class="share-card">
        <button class="primary" :disabled="uploading" @click="startUpload">
          一键分享（上传抖音）
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

const folder = ref("videoFile");
const uploading = ref(false);
const status = ref(null);
const pickedFiles = ref([]);
const cachedFiles = ref([]);
const cachedSelectedVideo = ref("");
const previewUrl = ref("");
const fileInput = ref(null);
const selectedVideo = ref("");
const selectedFilter = ref("none");
const scheduleMode = ref("realtime");
const scheduleDatetime = ref("");
const localFolderPath = ref("");
const streamUrl = ref("");
const streamStatus = ref(null);
const streamId = ref("");
const streamRunning = computed(() => streamStatus.value?.status === "running");
const marqueeRef = ref(null);
const marqueeContainerRef = ref(null);
const indicatorRef = ref(null);

let marqueeRaf = 0;
let marqueePos = 0;
let marqueeSpeed = 120;
let rewindRemaining = 0;
let marqueeTextWidth = 0;
let marqueeContainerWidth = 0;
let lastTick = 0;

const filterMap = {
  none: "none",
  "kodak-red": "contrast(1.1) saturate(1.4) hue-rotate(-10deg)",
  "mono-film": "grayscale(1) contrast(1.15) brightness(0.95)",
  "warm-vintage": "sepia(0.25) saturate(1.2) contrast(1.05)",
  "cool-blue": "saturate(1.1) hue-rotate(15deg) brightness(1.02)"
};

const currentFilter = computed(() => filterMap[selectedFilter.value] || "none");

const displayFiles = computed(() => {
  if (pickedFiles.value.length) {
    return pickedFiles.value.map((file) => ({ name: file.name, file }));
  }
  return cachedFiles.value.map((name) => ({ name, file: null }));
});

const measureMarquee = () => {
  if (!marqueeRef.value || !marqueeContainerRef.value) return;
  marqueeTextWidth = marqueeRef.value.getBoundingClientRect().width;
  marqueeContainerWidth = marqueeContainerRef.value.getBoundingClientRect().width;
  if (!marqueePos || marqueePos > marqueeContainerWidth) {
    marqueePos = -marqueeTextWidth;
  }
};

const tickMarquee = (now) => {
  if (!lastTick) lastTick = now;
  const delta = (now - lastTick) / 1000;
  lastTick = now;

  if (rewindRemaining > 0) {
    const rewindSpeed = (marqueeContainerWidth * 0.3) / 0.2;
    const step = Math.min(rewindSpeed * delta, rewindRemaining);
    marqueePos -= step;
    rewindRemaining -= step;
    if (marqueePos < -marqueeTextWidth) marqueePos = -marqueeTextWidth;
  } else {
    marqueePos += marqueeSpeed * delta;
    if (marqueePos > marqueeContainerWidth) {
      marqueePos = -marqueeTextWidth;
    }
  }

  if (marqueeRef.value) {
    marqueeRef.value.style.transform = `translateX(${marqueePos}px)`;
  }

  if (indicatorRef.value) {
    const dotX = marqueePos + marqueeTextWidth;
    indicatorRef.value.style.opacity = rewindRemaining > 0 ? "1" : "0";
    indicatorRef.value.style.transform = `translateX(${Math.max(0, dotX)}px)`;
  }

  marqueeRaf = requestAnimationFrame(tickMarquee);
};

const triggerRewind = () => {
  rewindRemaining = marqueeContainerWidth * 0.3;
};

onMounted(() => {
  const storedFiles = localStorage.getItem("regart_files");
  const storedSelected = localStorage.getItem("regart_selected");
  const storedFolder = localStorage.getItem("regart_folder");
  if (storedFiles) {
    try {
      cachedFiles.value = JSON.parse(storedFiles);
    } catch {
      cachedFiles.value = [];
    }
  }
  if (storedSelected) {
    cachedSelectedVideo.value = storedSelected;
    selectedVideo.value = storedSelected;
  }
  if (storedFolder) {
    localFolderPath.value = storedFolder;
  }
  measureMarquee();
  window.addEventListener("resize", measureMarquee);
  marqueeRaf = requestAnimationFrame(tickMarquee);
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", measureMarquee);
  if (marqueeRaf) cancelAnimationFrame(marqueeRaf);
});

const openPicker = () => {
  if (fileInput.value) fileInput.value.click();
};

const handleFilePick = (event) => {
  const files = Array.from(event.target.files || []).filter((file) =>
    file.name.toLowerCase().endsWith(".mp4")
  );
  pickedFiles.value = files;
  cachedFiles.value = files.map((file) => file.name);
  previewUrl.value = files.length ? URL.createObjectURL(files[0]) : "";
  selectedVideo.value = files.length ? files[0].name : "";
  cachedSelectedVideo.value = selectedVideo.value;
  if (files.length) {
    const filePath = files[0].path || "";
    if (filePath) {
      const separator = filePath.includes("\\") ? "\\" : "/";
      localFolderPath.value = filePath.split(separator).slice(0, -1).join(separator);
    } else if (files[0].webkitRelativePath) {
      const folder = files[0].webkitRelativePath.split("/")[0];
      localFolderPath.value = folder;
    }
  }
  localStorage.setItem("regart_files", JSON.stringify(cachedFiles.value));
  localStorage.setItem("regart_selected", cachedSelectedVideo.value);
  localStorage.setItem("regart_folder", localFolderPath.value);
};

const previewFile = (item) => {
  if (!item.file) {
    status.value = { status: "failed", message: "请重新选择本地文件夹以恢复预览与上传" };
    return;
  }
  previewUrl.value = URL.createObjectURL(item.file);
  selectedVideo.value = item.file.name;
  cachedSelectedVideo.value = selectedVideo.value;
  localStorage.setItem("regart_selected", cachedSelectedVideo.value);
};

const clearPicked = () => {
  pickedFiles.value = [];
  cachedFiles.value = [];
  previewUrl.value = "";
  selectedVideo.value = "";
  cachedSelectedVideo.value = "";
  if (fileInput.value) fileInput.value.value = "";
  localStorage.removeItem("regart_files");
  localStorage.removeItem("regart_selected");
  localStorage.removeItem("regart_folder");
};

const startUpload = async () => {
  if (!selectedVideo.value) {
    status.value = { status: "failed", message: "请先选择要上传的视频" };
    return;
  }
  const selectedFile = pickedFiles.value.find((file) => file.name === selectedVideo.value);
  if (!selectedFile) {
    status.value = { status: "failed", message: "未找到选中的本地文件" };
    return;
  }
  uploading.value = true;
  status.value = null;
  try {
    console.info("upload start", {
      selected_file: selectedVideo.value
    });
    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("handle", "false");
    formData.append("schedule_mode", scheduleMode.value);
    if (scheduleMode.value === "scheduled") {
      formData.append("schedule_datetime", scheduleDatetime.value || "");
    }
    const res = await fetch("/api/upload/douyin/file", {
      method: "POST",
      body: formData
    });
    console.info("upload response status", res.status);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "上传失败");
    status.value = { jobId: data.job_id, status: data.status, message: "已提交" };
    await pollStatus(data.job_id);
  } catch (error) {
    console.error("upload failed", error);
    status.value = { status: "failed", message: error.message };
  } finally {
    uploading.value = false;
  }
};

const pollStatus = async (jobId) => {
  let tries = 0;
  while (tries < 120) {
    const res = await fetch(`/api/jobs/${jobId}`);
    const data = await res.json();
    if (res.ok) {
      status.value = { jobId, status: data.status, message: data.message };
      if (data.status !== "running") break;
    }
    tries += 1;
    await new Promise((r) => setTimeout(r, 2000));
  }
};

const startStream = async () => {
  if (!streamUrl.value) {
    streamStatus.value = { status: "failed", output: "" };
    return;
  }
  const res = await fetch("/api/stream/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ stream_url: streamUrl.value })
  });
  const data = await res.json();
  if (!res.ok) {
    streamStatus.value = { status: "failed", output: data.detail || "启动失败" };
    return;
  }
  streamId.value = data.stream_id;
  streamStatus.value = { status: data.status, output: data.output };
};

const stopStream = async () => {
  if (!streamId.value) return;
  const res = await fetch(`/api/stream/stop/${streamId.value}`, { method: "POST" });
  const data = await res.json();
  if (!res.ok) {
    streamStatus.value = { status: "failed", output: "停止失败" };
    return;
  }
  streamStatus.value = { status: data.status, output: streamStatus.value?.output };
};
</script>
