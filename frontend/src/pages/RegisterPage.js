import { reactive, ref } from "vue";
import { useRouter, RouterLink } from "vue-router";
import { api } from "../api.js";

export default {
  name: "RegisterPage",
  components: { RouterLink },
  setup() {
    const router = useRouter();
    const form = reactive({ username: "", email: "", password: "" });
    const msg = ref("");
    const loading = ref(false);

    const submit = async () => {
      if (loading.value) return;
      loading.value = true;
      msg.value = "";
      try {
        const r = await api("/auth/register", { method: "POST", body: JSON.stringify(form) });
        msg.value = r.message || "";
        if (r.code === 0) setTimeout(() => router.push("/login"), 600);
      } catch (error) {
        console.error("register failed:", error);
        msg.value = error.message || "服务暂时异常，请稍后重试";
      } finally {
        loading.value = false;
      }
    };

    return { form, msg, submit, loading };
  },
  template: `
    <div class="auth-page">
      <div class="auth-bg-grid"></div>
      <section class="auth-panel product-auth-panel">
        <div class="auth-intro">
          <div class="brand-lockup">
            <div class="brand-mark large">Q</div>
            <div>
              <p class="eyebrow">Start with Qlearner</p>
              <h1>创建你的课程知识库</h1>
            </div>
          </div>
          <p class="hero-copy">
            注册后即可上传课件、构建知识库，并用 DeepSeek 围绕课程资料进行复习问答。
          </p>
          <div class="feature-list">
            <div class="feature-item"><span>PDF</span><strong>课件入库</strong><small>自动抽取文本与向量检索</small></div>
            <div class="feature-item"><span>AI</span><strong>资料问答</strong><small>答案附带引用来源</small></div>
            <div class="feature-item"><span>Log</span><strong>学习记录</strong><small>持续追踪复习轨迹</small></div>
          </div>
          <div class="anime-assistant auth-assistant compact" aria-hidden="true">
            <div class="assistant-halo"></div>
            <div class="assistant-head">
              <span class="assistant-bang"></span>
              <span class="assistant-face"></span>
            </div>
            <div class="assistant-body"></div>
            <div class="assistant-bubble">一起建立复习节奏</div>
          </div>
        </div>

        <div class="auth-form-card">
          <div class="form-title">
            <p class="eyebrow">Create account</p>
            <h2>注册账号</h2>
            <p class="muted">用一个账号保存课程资料、问答和复习记录。</p>
          </div>
          <div class="auth-form">
            <label class="field">
              <span>用户名</span>
              <input v-model="form.username" placeholder="设置用户名" autocomplete="username" />
            </label>
            <label class="field">
              <span>邮箱</span>
              <input v-model="form.email" placeholder="输入邮箱" autocomplete="email" />
            </label>
            <label class="field">
              <span>密码</span>
              <input v-model="form.password" type="password" placeholder="设置密码" autocomplete="new-password" @keydown.enter="submit" />
            </label>
            <p v-if="msg" class="form-error" :class="{ success: msg.includes('成功') }">{{ msg }}</p>
            <button class="btn btn-primary btn-wide" @click="submit" :disabled="loading">
              <span v-if="loading" class="spinner"></span>
              {{ loading ? '注册中...' : '创建账号' }}
            </button>
            <RouterLink class="auth-secondary-action" to="/login">已有账号？返回登录</RouterLink>
          </div>
        </div>
      </section>
    </div>
  `,
};
