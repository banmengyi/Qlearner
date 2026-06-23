import { computed, onMounted, reactive, ref, watch } from "vue";
import { RouterLink } from "vue-router";
import { api } from "../api.js";
import { showToast } from "../toast.js";

export default {
  name: "CourseMaterialsPage",
  components: { RouterLink },
  setup() {
    const courses = ref([]);
    const documents = ref([]);
    const selectedCourseId = ref("");
    const fileInput = ref(null);
    const courseForm = reactive({ name: "", description: "" });
    const uploadFile = ref(null);
    const loading = ref(false);
    const uploading = ref(false);
    const message = ref("");

    const selectedCourse = computed(() =>
      courses.value.find((course) => String(course.id) === String(selectedCourseId.value)) || null
    );
    const readyDocuments = computed(() => documents.value.filter((item) => item.status === "ready").length);
    const processingDocuments = computed(() => documents.value.filter((item) => item.status === "processing").length);

    const loadCourses = async () => {
      const r = await api("/courses");
      if (r.code === 0) {
        courses.value = r.data || [];
        if (!selectedCourseId.value && courses.value.length) selectedCourseId.value = String(courses.value[0].id);
      }
    };

    const loadDocuments = async () => {
      if (!selectedCourseId.value) {
        documents.value = [];
        return;
      }
      loading.value = true;
      try {
        const r = await api(`/documents?course_id=${encodeURIComponent(selectedCourseId.value)}`);
        if (r.code === 0) documents.value = r.data || [];
      } finally {
        loading.value = false;
      }
    };

    const createCourse = async () => {
      const name = courseForm.name.trim();
      if (!name) return;
      message.value = "";
      const r = await api("/courses", {
        method: "POST",
        body: JSON.stringify({ name, description: courseForm.description.trim() }),
      });
      if (r.code === 0) {
        courseForm.name = "";
        courseForm.description = "";
        await loadCourses();
        selectedCourseId.value = String(r.data.id);
        showToast("课程已创建");
      } else {
        message.value = r.message || "创建失败";
      }
    };

    const chooseFile = (event) => {
      uploadFile.value = event.target.files?.[0] || null;
    };

    const upload = async () => {
      if (!selectedCourseId.value || !uploadFile.value || uploading.value) return;
      uploading.value = true;
      message.value = "";
      const formData = new FormData();
      formData.append("course_id", selectedCourseId.value);
      formData.append("file", uploadFile.value);

      try {
        const r = await api("/documents/upload", {
          method: "POST",
          body: formData,
          timeoutMs: 180000,
        });
        if (r.code === 0) {
          uploadFile.value = null;
          if (fileInput.value) fileInput.value.value = "";
          await loadDocuments();
          showToast(r.data?.status === "ready" ? "资料已入库" : "资料已上传，请查看处理状态");
        } else {
          message.value = r.message || "上传失败";
        }
      } finally {
        uploading.value = false;
      }
    };

    const remove = async (documentId) => {
      const r = await api(`/documents/${documentId}`, { method: "DELETE" });
      if (r.code === 0) {
        documents.value = documents.value.filter((item) => item.id !== documentId);
        showToast("资料已删除");
      } else {
        showToast(r.message || "删除失败", "error");
      }
    };

    const statusText = (status) => {
      if (status === "ready") return "已入库";
      if (status === "failed") return "处理失败";
      return "处理中";
    };

    onMounted(async () => {
      await loadCourses();
      await loadDocuments();
    });

    watch(selectedCourseId, loadDocuments);

    return {
      courses,
      documents,
      selectedCourseId,
      selectedCourse,
      readyDocuments,
      processingDocuments,
      fileInput,
      courseForm,
      uploadFile,
      loading,
      uploading,
      message,
      createCourse,
      loadDocuments,
      chooseFile,
      upload,
      remove,
      statusText,
    };
  },
  template: `
    <div class="page materials-page">
      <section class="page-hero materials-hero">
        <div class="hero-main">
          <p class="eyebrow">Course Knowledge Base</p>
          <h1>把课程 PDF 变成可提问的知识库</h1>
          <p class="hero-copy">创建课程、上传课件，Qlearner 会抽取文本并建立向量索引，为资料问答提供依据。</p>
        </div>
        <div class="hero-status-grid">
          <div class="status-card"><span>课程</span><strong>{{ courses.length }}</strong><small>已创建</small></div>
          <div class="status-card"><span>资料</span><strong>{{ documents.length }}</strong><small>{{ readyDocuments }} 份可问答</small></div>
          <div class="status-card"><span>处理</span><strong>{{ processingDocuments }}</strong><small>等待入库</small></div>
        </div>
      </section>

      <section class="materials-workspace">
        <aside class="materials-sidebar">
          <div class="side-card">
            <p class="eyebrow">Create</p>
            <h3>新建课程</h3>
            <div class="form-grid compact">
              <label class="field">
                <span>课程名称</span>
                <input v-model="courseForm.name" placeholder="例如 操作系统" />
              </label>
              <label class="field">
                <span>课程说明</span>
                <textarea rows="3" v-model="courseForm.description" placeholder="可选，用于区分课程范围"></textarea>
              </label>
              <button class="btn btn-primary btn-wide" @click="createCourse">创建课程</button>
            </div>
          </div>

          <div class="side-card">
            <p class="eyebrow">Upload</p>
            <h3>上传 PDF</h3>
            <div class="form-grid compact">
              <label class="field">
                <span>目标课程</span>
                <select v-model="selectedCourseId">
                  <option value="" disabled>选择课程</option>
                  <option v-for="course in courses" :key="course.id" :value="String(course.id)">{{ course.name }}</option>
                </select>
              </label>
              <label class="upload-drop">
                <input ref="fileInput" type="file" accept="application/pdf,.pdf" @change="chooseFile" />
                <span>{{ uploadFile?.name || '选择 PDF 课件' }}</span>
                <small>支持可复制文本的 PDF，扫描版暂不做 OCR</small>
              </label>
              <button class="btn btn-primary btn-wide" @click="upload" :disabled="!selectedCourseId || !uploadFile || uploading">
                <span v-if="uploading" class="spinner"></span>
                {{ uploading ? '解析入库中' : '上传并入库' }}
              </button>
              <p class="muted">{{ message }}</p>
            </div>
          </div>
        </aside>

        <section class="card panel-card materials-list-panel">
          <div class="section-head">
            <div>
              <p class="eyebrow">Documents</p>
              <h2>{{ selectedCourse?.name || '请选择课程' }}</h2>
            </div>
            <div class="actions">
              <RouterLink class="btn btn-secondary" to="/chat">去问答</RouterLink>
              <button class="btn btn-secondary" @click="loadDocuments" :disabled="loading">
                <span v-if="loading" class="spinner muted-spinner"></span>
                刷新
              </button>
            </div>
          </div>

          <div v-if="!documents.length" class="empty-state rich-empty">
            <div class="mini-assistant" aria-hidden="true"></div>
            <strong>还没有课程资料</strong>
            <span>先创建课程并上传 PDF，之后就能在资料问答里引用课件内容。</span>
          </div>

          <div v-else class="document-list">
            <article v-for="item in documents" :key="item.id" class="document-card">
              <div class="document-icon">PDF</div>
              <div class="document-main">
                <div class="document-title-row">
                  <h3>{{ item.filename }}</h3>
                  <span class="state-pill" :class="item.status">{{ statusText(item.status) }}</span>
                </div>
                <p class="muted">{{ item.page_count }} 页 · {{ item.chunk_count }} 个知识片段 · {{ item.created_at }}</p>
                <p v-if="item.error_message" class="form-error">{{ item.error_message }}</p>
              </div>
              <button class="btn btn-danger btn-sm" @click="remove(item.id)">删除</button>
            </article>
          </div>
        </section>
      </section>
    </div>
  `,
};
