import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { RouterLink } from "vue-router";
import { api, friendlyErrorMessage } from "../api.js";
import { authState } from "../auth.js";
import { modeState } from "../mode.js";
import { showToast } from "../toast.js";

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatMessage(value) {
  const escaped = escapeHtml(value || "");
  const withCode = escaped.replace(/```([\s\S]*?)```/g, "<pre><code>$1</code></pre>");
  return withCode
    .split(/\n{2,}/)
    .map((block) => {
      if (block.startsWith("<pre>")) return block;
      return `<p>${block.replace(/\n/g, "<br>")}</p>`;
    })
    .join("");
}

async function readEventStream(response, handlers) {
  const reader = response.body?.getReader();
  if (!reader) throw new Error("当前环境不支持流式回答");

  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let terminalEventReceived = false;

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      boundary = buffer.indexOf("\n\n");

      const lines = block.split("\n").map((line) => line.trim()).filter(Boolean);
      if (!lines.length) continue;

      let eventName = "message";
      let dataText = "";
      for (const line of lines) {
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        if (line.startsWith("data:")) dataText += line.slice(5).trim();
      }
      if (!dataText) continue;

      let data = {};
      try {
        data = JSON.parse(dataText);
      } catch {
        data = { message: dataText };
      }

      if (eventName === "delta" && handlers.onDelta) await handlers.onDelta(data);
      if (eventName === "done") {
        terminalEventReceived = true;
        if (handlers.onDone) await handlers.onDone(data);
      }
      if (eventName === "error") {
        terminalEventReceived = true;
        if (handlers.onError) await handlers.onError(data);
      }
    }

    if (done) break;
  }

  return terminalEventReceived;
}

export default {
  name: "ChatPage",
  components: { RouterLink },
  setup() {
    const records = ref([]);
    const courses = ref([]);
    const form = reactive({
      subject: "通用",
      question: "",
      course_id: "",
      use_knowledge: true,
    });
    const loading = ref(false);
    const message = ref("");
    const errorMessage = ref("");
    const chatBox = ref(null);
    const modelName = ref("");
    const abortController = ref(null);

    const selectedCourse = computed(() =>
      courses.value.find((course) => String(course.id) === String(form.course_id)) || null
    );
    const questionLength = computed(() => form.question.trim().length);
    const readyToAsk = computed(() => questionLength.value > 0 && (!form.use_knowledge || form.course_id));

    const currentMode = computed(() => modeState.modes.find((item) => item.mode_key === modeState.selectedModeKey) || null);
    const currentModeLabel = computed(() => currentMode.value?.mode_name || "通用模式");

    const scrollBottom = async () => {
      await nextTick();
      if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight;
    };

    const loadMeta = async () => {
      const r = await api("/chat/meta");
      if (r.code === 0) modelName.value = r.data?.model || "";
    };

    const loadCourses = async () => {
      const r = await api("/courses");
      if (r.code === 0) {
        courses.value = r.data || [];
        if (!form.course_id && courses.value.length) form.course_id = String(courses.value[0].id);
      }
    };

    const loadHistory = async () => {
      message.value = "";
      const r = await api("/chat/history?page=1&page_size=50");
      if (r.code === 0) {
        records.value = (r.data || []).slice().reverse();
        await scrollBottom();
      } else {
        message.value = r.message || "加载历史失败";
      }
    };

    const send = async () => {
      const question = form.question.trim();
      if (!question || loading.value) return;
      if (form.use_knowledge && !form.course_id) {
        showToast("请先选择课程，或关闭资料问答", "error");
        return;
      }

      loading.value = true;
      message.value = "";
      errorMessage.value = "";

      const subject = form.subject.trim() || selectedCourse.value?.name || "通用";
      const payload = {
        question,
        subject,
        mode_key: modeState.selectedModeKey || "general",
        course_id: form.use_knowledge ? Number(form.course_id) : null,
        use_knowledge: Boolean(form.use_knowledge),
      };
      form.question = "";

      const tempId = `stream-${Date.now()}`;
      const pendingRecord = {
        id: tempId,
        question,
        answer: "",
        subject,
        mode_key: payload.mode_key,
        model: modelName.value || "DeepSeek",
        created_at: "生成中...",
        streaming: true,
        use_knowledge: payload.use_knowledge,
        course_id: payload.course_id,
        sources: [],
      };
      records.value.push(pendingRecord);
      await scrollBottom();

      const controller = new AbortController();
      abortController.value = controller;

      const markPendingFailed = (text) => {
        const index = records.value.findIndex((item) => item.id === tempId);
        if (index === -1) return;
        const current = records.value[index];
        records.value[index] = {
          ...current,
          answer: current.answer || text,
          created_at: "未保存",
          streaming: false,
          failed: true,
        };
      };

      try {
        const response = await fetch("/api/chat/stream", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...(authState.token ? { Authorization: `Bearer ${authState.token}` } : {}),
          },
          body: JSON.stringify(payload),
          signal: controller.signal,
        });

        if (response.status === 401) throw new Error("登录已失效，请重新登录");
        if (!response.ok) throw new Error(`请求失败：${response.status}`);

        const completed = await readEventStream(response, {
          onDelta: async (data) => {
            pendingRecord.answer += data.content || "";
            await scrollBottom();
          },
          onDone: async (data) => {
            const index = records.value.findIndex((item) => item.id === tempId);
            if (index !== -1) records.value[index] = { ...data, streaming: false };
            message.value = "回答已完成";
            await scrollBottom();
          },
          onError: (data) => {
            throw new Error(data.message || "发送失败");
          },
        });
        if (!completed) {
          throw new Error("服务连接已中断，请稍后重试");
        }
      } catch (error) {
        console.error("chat stream failed:", error);
        if (error.name === "AbortError") {
          const index = records.value.findIndex((item) => item.id === tempId);
          if (index !== -1) {
            records.value[index] = {
              ...records.value[index],
              created_at: "已停止",
              streaming: false,
            };
            message.value = "已停止生成";
          }
        } else {
          errorMessage.value = friendlyErrorMessage(error.message);
          markPendingFailed(errorMessage.value);
          showToast(errorMessage.value, "error");
        }
      } finally {
        loading.value = false;
        abortController.value = null;
      }
    };

    const stopGenerating = () => {
      if (abortController.value) abortController.value.abort();
    };

    const clearAll = async () => {
      if (!records.value.length) return;
      const r = await api("/chat/clear", { method: "DELETE" });
      if (r.code === 0) {
        records.value = [];
        message.value = "问答记录已清空";
        errorMessage.value = "";
      } else {
        message.value = r.message || "清空失败";
      }
    };

    const remove = async (id) => {
      if (String(id).startsWith("stream-")) {
        const item = records.value.find((record) => record.id === id);
        if (item?.streaming && abortController.value) abortController.value.abort();
        records.value = records.value.filter((record) => record.id !== id);
        message.value = "已删除这轮";
        return;
      }
      const r = await api(`/chat/${id}`, { method: "DELETE" });
      if (r.code === 0) {
        records.value = records.value.filter((item) => String(item.id) !== String(id));
      } else {
        showToast(r.message || "删除失败", "error");
      }
    };

    onMounted(async () => {
      await Promise.all([loadMeta(), loadCourses()]);
      await loadHistory();
    });

    return {
      records,
      courses,
      form,
      selectedCourse,
      send,
      stopGenerating,
      loadHistory,
      remove,
      clearAll,
      loading,
      message,
      errorMessage,
      chatBox,
      modelName,
      currentModeLabel,
      questionLength,
      readyToAsk,
      formatMessage,
    };
  },
  template: `
    <div class="page chat-page">
      <section class="page-hero chat-hero">
        <div class="hero-main">
          <p class="eyebrow">Knowledge QA</p>
          <h1>围绕你的课件提问，让答案有来源</h1>
          <p class="hero-copy">选择课程后，Qlearner 会先检索 PDF 资料，再把相关片段交给 DeepSeek 组织答案。</p>
        </div>
        <div class="hero-status-grid">
          <div class="status-card">
            <span>当前模型</span>
            <strong>{{ modelName || 'DeepSeek' }}</strong>
            <small>用于生成最终回答</small>
          </div>
          <div class="status-card">
            <span>学习模式</span>
            <strong>{{ currentModeLabel }}</strong>
            <small>{{ selectedCourse?.name || '未选择课程' }}</small>
          </div>
        </div>
        <div class="anime-assistant hero-assistant" aria-hidden="true">
          <div class="assistant-halo"></div>
          <div class="assistant-head">
            <span class="assistant-bang"></span>
            <span class="assistant-face"></span>
          </div>
          <div class="assistant-body"></div>
          <div class="assistant-bubble">我会标出引用来源</div>
        </div>
      </section>

      <section class="qa-workbench">
        <aside class="qa-sidebar">
          <div class="side-card">
            <p class="eyebrow">Knowledge Scope</p>
            <h3>问答范围</h3>
            <div class="form-grid compact">
              <label class="field">
                <span>课程</span>
                <select v-model="form.course_id">
                  <option value="">选择课程</option>
                  <option v-for="course in courses" :key="course.id" :value="String(course.id)">{{ course.name }}</option>
                </select>
              </label>
              <label class="field">
                <span>学科</span>
                <input v-model="form.subject" placeholder="例如 操作系统" />
              </label>
              <label class="switch-card">
                <input type="checkbox" v-model="form.use_knowledge" />
                <span>
                  <strong>基于课程资料回答</strong>
                  <small>关闭后按普通 AI 问答处理</small>
                </span>
              </label>
            </div>
          </div>

          <div class="side-card">
            <p class="eyebrow">Actions</p>
            <div class="sidebar-actions">
              <RouterLink class="btn btn-secondary btn-wide" to="/materials">管理资料</RouterLink>
              <button class="btn btn-secondary btn-wide" @click="loadHistory">刷新历史</button>
              <button class="btn btn-danger btn-wide" @click="clearAll">清空记录</button>
            </div>
          </div>
        </aside>

        <section class="chat-panel">
          <div class="chat-panel-head">
            <div>
              <p class="eyebrow">Conversation</p>
              <h2>资料问答工作台</h2>
            </div>
            <span class="state-pill" :class="{ active: form.use_knowledge }">
              {{ form.use_knowledge ? '资料增强已开启' : '普通问答' }}
            </span>
          </div>

          <div v-if="errorMessage" class="inline-alert">
            <strong>服务暂时异常</strong>
            <span>{{ errorMessage }}</span>
          </div>

          <div class="chat-list rich-chat" ref="chatBox">
            <div v-if="!records.length" class="empty-state rich-empty">
              <div class="mini-assistant" aria-hidden="true"></div>
              <strong>上传课件后，从一个复习问题开始</strong>
              <span>例如：这章进程调度的重点是什么？</span>
              <RouterLink class="btn btn-secondary" to="/materials">去上传课程 PDF</RouterLink>
            </div>

            <article v-for="item in records" :key="item.id" class="message-row" :class="{ user: false, ai: true }">
              <div class="message-group user-message">
                <div class="message-meta">
                  <span class="avatar user-avatar">你</span>
                  <span>{{ item.subject }}</span>
                  <span>{{ item.created_at }}</span>
                </div>
                <div class="message-bubble user-bubble">
                  <div v-html="formatMessage(item.question)"></div>
                </div>
              </div>

              <div class="message-group ai-message">
                <div class="message-meta">
                  <span class="avatar ai-avatar">Q</span>
                  <span>DeepSeek</span>
                  <span v-if="item.use_knowledge">资料问答</span>
                </div>
                <div class="message-bubble ai-bubble streaming-answer" :class="{ typing: item.streaming }">
                  <div v-if="item.answer" v-html="formatMessage(item.answer)"></div>
                  <p v-else>{{ item.streaming ? "正在生成..." : "暂无内容" }}</p>
                </div>
                <div v-if="(item.sources || []).length" class="source-list">
                  <strong>引用来源</strong>
                  <div v-for="source in item.sources" :key="source.chunk_id" class="source-item">
                    <span>{{ source.filename }} · 第 {{ source.page_number }} 页</span>
                    <p>{{ source.excerpt }}</p>
                  </div>
                </div>
                <button class="btn btn-ghost btn-sm danger-text" @click="remove(item.id)">删除这轮</button>
              </div>
            </article>
          </div>

          <div class="composer-card">
            <textarea
              rows="4"
              v-model="form.question"
              @keydown.enter.exact.prevent="send"
              placeholder="输入你想复习的问题"
            ></textarea>
            <div class="composer-footer">
              <div class="composer-hints">
                <span>{{ questionLength }} 字</span>
                <span>Enter 发送</span>
                <span>Shift + Enter 换行</span>
                <span class="muted">{{ message }}</span>
              </div>
              <div class="actions">
                <button class="btn btn-primary" @click="send" :disabled="loading || !readyToAsk">
                  <span v-if="loading" class="spinner"></span>
                  {{ loading ? "生成中" : "发送问题" }}
                </button>
                <button v-if="loading" class="btn btn-danger" @click="stopGenerating">停止</button>
              </div>
            </div>
          </div>
        </section>
      </section>
    </div>
  `,
};
