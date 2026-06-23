import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter, RouterLink, RouterView } from "vue-router";
import { authState, clearAuth } from "./auth.js";
import { modeState, setModes, setSelectedModeKey } from "./mode.js";
import { toastState } from "./toast.js";
import { api } from "./api.js";

function formatNow(timestamp) {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(timestamp);
}

export default {
  name: "App",
  components: { RouterLink, RouterView },
  setup() {
    const route = useRoute();
    const router = useRouter();
    const isAuthPage = computed(() => ["/login", "/register"].includes(route.path));
    const currentModel = ref("");
    const nowText = ref(formatNow(Date.now()));
    let timer = null;

    const logout = () => {
      clearAuth();
      router.push("/login");
    };

    const loadMeta = async () => {
      if (isAuthPage.value || !authState.token) {
        currentModel.value = "";
        setModes([]);
        return;
      }

      try {
        const r = await api("/chat/meta");
        if (r.code === 0) {
          currentModel.value = r.data?.model || "";
          setModes(r.data?.modes || []);
          const availableKeys = new Set((r.data?.modes || []).map((item) => item.mode_key));
          const nextMode = availableKeys.has(modeState.selectedModeKey)
            ? modeState.selectedModeKey
            : r.data?.default_mode || "general";
          setSelectedModeKey(nextMode);
        }
      } catch {
        currentModel.value = "";
        setModes([]);
      }
    };

    onMounted(() => {
      timer = window.setInterval(() => {
        nowText.value = formatNow(Date.now());
      }, 1000);
      loadMeta();
    });

    onBeforeUnmount(() => {
      if (timer) window.clearInterval(timer);
    });

    watch(() => route.path, loadMeta);
    watch(() => authState.token, loadMeta);

    return { authState, isAuthPage, logout, toastState, currentModel, nowText, modeState, setSelectedModeKey };
  },
  template: `
    <div class="app-shell">
      <header v-if="!isAuthPage" class="topbar">
        <RouterLink to="/dashboard" class="brand-block">
          <div class="brand-mark">Q</div>
          <div class="brand-copy">
            <div class="brand">Qlearner</div>
            <div class="brand-sub">Course-aware AI study workspace</div>
          </div>
        </RouterLink>

        <nav class="tabs" aria-label="主导航">
          <RouterLink class="tab-link" to="/dashboard">首页</RouterLink>
          <RouterLink class="tab-link" to="/materials">课程资料</RouterLink>
          <RouterLink class="tab-link" to="/chat">资料问答</RouterLink>
          <RouterLink class="tab-link" to="/wrong-book">错题</RouterLink>
          <RouterLink class="tab-link" to="/review">复习</RouterLink>
          <RouterLink class="tab-link" to="/history">历史</RouterLink>
        </nav>

        <div class="toolbar">
          <div v-if="currentModel" class="toolbar-chip model-chip">
            <span class="chip-label">Model</span>
            <strong>{{ currentModel }}</strong>
          </div>
          <label class="toolbar-chip mode-chip">
            <span class="chip-label">Mode</span>
            <select class="mode-select" :value="modeState.selectedModeKey" @change="setSelectedModeKey($event.target.value)">
              <option v-for="item in modeState.modes" :key="item.mode_key" :value="item.mode_key">
                {{ item.mode_name }}
              </option>
            </select>
          </label>
          <div class="toolbar-chip clock-chip">{{ nowText }}</div>
          <button class="btn btn-ghost btn-sm" @click="logout">退出</button>
        </div>
      </header>

      <main class="app">
        <RouterView />
      </main>

      <div class="toast-stack" role="status" aria-live="polite">
        <div v-for="item in toastState.items" :key="item.id" class="toast-item" :class="item.type">
          <span class="toast-dot"></span>
          <span>{{ item.message }}</span>
        </div>
      </div>
    </div>
  `,
};
